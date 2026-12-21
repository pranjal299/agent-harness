"""Harness state files are the harness's, not the model's (tools round 93).

The harness keeps files under .harness/ in the workspace that it reads back later and trusts: the
checkpoint a run resumes from, the effect ledger (what was already sent, so it is not sent twice), MCP
tool pins (round 86), per-tool experience notes (round 87), MCP task ids, lint and shadow-policy logs. The
workspace is writable by the model's file tools and by bash, so a model steered by injected text, or code it
runs, can edit them: mark a send as confirmed so a needed retry is skipped, or the reverse; rewrite the pins
so a changed MCP tool looks unchanged; plant text that a later run copies into a tool description; edit the
checkpoint so the resumed run starts from messages nobody sent. The ideas log has the same pattern in other
harnesses: sandboxed code writing the agent's own config or hooks that load at the next start (Cymulate,
CVE-2026-25725), and leftover files and settings acting as actions later (Pillar).

Flag `harness_state_guard` (default on):
- file tools (write_file, edit_file, apply_patch and anything that writes through the tool context) refuse
  these files: "Blocked by tool policy";
- bash under the OS sandbox (round 81) sees them read-only (each existing one is bind-mounted read-only);
- bash without the sandbox: the files are copied before the command and compared after; one the command
  changed, deleted or created is put back, and the result says so;
- per-tool experience notes are rebuilt from their keys when loaded, never taken as text from the file
  (round 87 stored the sentence; a planted sentence would have gone into a tool description).
The model's own notes file (.harness/NOTES.md) and spilled outputs stay writable/readable as before.
Extra files: cfg.extra["harness_state_guard.files"] (names under .harness/).

Limits: a file that does not exist yet can be created by sandboxed bash before the harness first writes it
(the put-back catches it only without the sandbox); reads are not blocked; code mode is not covered by the
put-back, since its tool calls write the ledger legitimately.
Stats: state_guard_blocked, state_guard_restored.
"""
from __future__ import annotations

from pathlib import Path

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError

FLAG = register_flag("harness_state_guard", "Files the harness reads back and trusts (.harness/checkpoint.json, "
                     "effects.jsonl, mcp-pins.json, tool-notes.json, mcp-tasks.json, logs) are read-only to the "
                     "model: file tools refuse them, sandboxed bash sees them read-only, and an unsandboxed bash "
                     "command that changes them has the change put back", area="tools")

FILES = ("checkpoint.json", "checkpoint.prev.json", "run.lock", "effects.jsonl", "mcp-pins.json", "tool-notes.json", "mcp-tasks.json",
         "mcp-lint.json", "policy-shadow.jsonl", "provenance-shadow.jsonl")
MAX_BYTES = 8 * 1024 * 1024


def guarded_paths(ctx) -> list[Path]:
    names = list(FILES) + [str(n) for n in (ctx.config.extra.get("harness_state_guard.files") or ())]
    d = ctx.state_dir
    return [(d / n) for n in names]


def readonly_mounts(ctx) -> list[str]:
    """Existing guarded files, resolved, for the bash sandbox to bind read-only."""
    if not ctx.config.on(FLAG):
        return []
    out = []
    for p in guarded_paths(ctx):
        try:
            if p.is_file() and not p.is_symlink():
                out.append(str(p.resolve()))
        except OSError:
            pass
    return out


@register(FLAG)
class StateGuard(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.snap: dict[str, bytes | None] | None = None
        self.notes: list[str] = []
        self.installed = False

    def _bump(self, agent, k: str, n: int = 1) -> None:
        agent.stats[k] = agent.stats.get(k, 0) + n

    def on_start(self, agent) -> None:
        if self.installed:
            return
        self.installed = True
        ctx = agent.ctx

        def guard(p: Path) -> None:
            try:
                rp = p.resolve()
            except OSError:
                rp = p
            for g in guarded_paths(ctx):
                try:
                    if rp == g.resolve():
                        self._bump(agent, "state_guard_blocked")
                        raise ToolError(f"Blocked by tool policy: {ctx.rel(rp)} is a file the harness keeps for "
                                        "itself (its ledger, checkpoint or notes about tools), so no tool may "
                                        "change it.",
                                        "Leave it alone; write your own notes in .harness/NOTES.md or elsewhere.")
                except OSError:
                    continue
        ctx.write_guards.append(guard)

    def _bash_unsandboxed(self, agent) -> bool:
        from . import sandbox
        return not sandbox.applies(agent.ctx) or not sandbox.available()

    def before_tool(self, agent, call):
        self.snap = None
        if call.name != "bash" or not self._bash_unsandboxed(agent):
            return None
        snap: dict[str, bytes | None] = {}
        for p in guarded_paths(agent.ctx):
            try:
                if p.is_file() and p.stat().st_size <= MAX_BYTES:
                    snap[str(p)] = p.read_bytes()
                elif not p.exists():
                    snap[str(p)] = None
            except OSError:
                pass
        self.snap = snap
        return None

    def after_tool(self, agent, call, out, is_error):
        if self.snap is None:
            return None
        snap, self.snap = self.snap, None
        fixed = []
        for path, before in snap.items():
            p = Path(path)
            try:
                now = p.read_bytes() if p.is_file() else None
            except OSError:
                now = None
            if now == before:
                continue
            try:
                if before is None:
                    p.unlink(missing_ok=True)
                else:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(before)
                fixed.append(p.name)
            except OSError:
                continue
        if not fixed:
            return None
        self._bump(agent, "state_guard_restored", len(fixed))
        return (f"{out}\n[harness] This command changed {', '.join(sorted(fixed))} under .harness/, which the "
                "harness keeps for itself; the change was put back.")
