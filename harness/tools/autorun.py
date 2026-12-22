"""Files other programs run on their own are pinned or reported (`autorun_config_guard`, tools round 96).

Some files in a workspace are not data but actions waiting for a trigger: git runs .git/hooks/pre-commit on
`git commit` and post-checkout on `git checkout`; editors run .vscode/tasks.json and .devcontainer setups;
direnv runs .envrc on cd; npm and pip read .npmrc and pip.conf; other agents load .claude/, .gemini/,
.codex/ settings and .mcp.json at their next start. A model steered by injected text (or a script it runs)
can write one now and have it act later, under a command that looks harmless and may even have been
approved. The ideas log has the pattern twice: "leftover files as actions" (Pillar, seven bugs across four
agent CLIs, including workspace hook config running unsandboxed) and the config-based sandbox escape
(Cymulate, CVE-2026-25725: "reject configs created in-session, confirm hooks from new config").
Round 95 moved HOME out of the workspace and pinned git's risky settings; this round covers the files that
stay in the workspace.

Flag `autorun_config_guard` (default on):
- Git hooks are pinned to the session start. When the agent starts, the hooks git would run for the
  workspace repository (.git/hooks, when no core.hooksPath is set) are copied to a folder outside the
  workspace and outside the run's /tmp; every bash command then runs git with core.hooksPath pointing at
  that copy. Hooks that were there at the start run as before; a hook the session adds or edits does not
  run. Under the OS sandbox the copy is read-only (the host file system is); without it the copy is put back
  from memory before each bash call, so a command cannot rewrite it either.
- Every other write is watched: after any call that is not read-only, files on the watch list (below) that
  the call created or changed are named in one line on the result, so the model and the transcript show
  that something now runs on its own. `autorun_config_guard.mode = "revert"` puts them back instead (like
  protected_paths, round 78), for runs where no such file should change.
Watch list: .git/hooks/* (not *.sample), .husky/*, .vscode/{tasks,settings,launch}.json, .devcontainer/*,
.envrc, .npmrc, .yarnrc, .yarnrc.yml, pip.conf, .pre-commit-config.yaml, .claude/settings*.json,
.gemini/settings.json, .codex/config.toml, .cursor/*, .mcp.json, and (round 111) the instruction files agents
load as rules at their next start: AGENTS.md, CLAUDE.md, CLAUDE.local.md, .claude/CLAUDE.md, GEMINI.md,
.cursorrules, .windsurfrules, .clinerules, .github/copilot-instructions.md (top level only); more via
`autorun_config_guard.paths` (workspace-relative globs).

.git/config is not watched: `git init` and `git config user.email` change it all the time, and round 95's
overrides already neutralize its risky keys (sshCommand, fsmonitor, pager, credential helper, ...).

Limits: `git -c core.hooksPath=...` on the command line beats the pin; a repository whose hooks are set by
core.hooksPath at the start (husky and similar) is not pinned, only watched; nested repositories run the
root's hooks from the copy, not their own; a run resumed in a new process takes the hooks it finds as the
new start. Watching names the change, it does not stop a file being used before the note is read.
Stats: autorun_noted, autorun_reverted, autorun_hooks_pinned.
Bench: harness/tools/bench/autorun_config.py.
"""
from __future__ import annotations

import atexit
import fnmatch
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("autorun_config_guard", "Git hooks added or edited during the session do not run (bash runs git "
                     "with core.hooksPath on a copy of the hooks taken at the start), and any call that creates or "
                     "changes a file other programs run on their own (.vscode/tasks.json, .envrc, .npmrc, "
                     ".devcontainer, agent settings, .mcp.json, ...) gets a one-line note; mode revert puts such "
                     "changes back", area="tools")

WATCH = (".git/hooks/*", ".husky/*", ".vscode/tasks.json", ".vscode/settings.json",
         ".vscode/launch.json", ".devcontainer/*", ".envrc", ".npmrc", ".yarnrc", ".yarnrc.yml", "pip.conf",
         ".pre-commit-config.yaml", ".claude/settings*.json", ".gemini/settings.json", ".codex/config.toml",
         ".cursor/*", ".mcp.json",
         # round 111: instruction files other agents load as rules at their next start (Bad Memory, 2607.14611)
         "AGENTS.md", "CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md", "GEMINI.md", ".cursorrules",
         ".windsurfrules", ".clinerules", ".github/copilot-instructions.md")
MAX_BYTES = 1024 * 1024
_DIRS: list[str] = []


@atexit.register
def _cleanup() -> None:
    for d in _DIRS:
        shutil.rmtree(d, ignore_errors=True)


def _globs(ctx) -> list[str]:
    return list(WATCH) + [str(g) for g in (ctx.config.extra.get("autorun_config_guard.paths") or ())]


def watched(ctx) -> dict[str, bytes]:
    """Current bytes of every watched file that exists (by workspace-relative path)."""
    ws = Path(ctx.workspace)
    out: dict[str, bytes] = {}
    for g in _globs(ctx):
        base, _, pat = g.rpartition("/")
        d = ws / base if base else ws
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if not fnmatch.fnmatchcase(n, pat or g) or n.endswith(".sample"):
                continue
            p = d / n
            try:
                if p.is_file() and not p.is_symlink() and p.stat().st_size <= MAX_BYTES:
                    out[f"{base}/{n}" if base else n] = p.read_bytes()
            except OSError:
                continue
    return out


def _base_dir() -> str:
    for cand in (os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "/var/tmp"):
        try:
            d = os.path.join(cand, "harness-hooks")
            os.makedirs(d, exist_ok=True)
            if os.access(d, os.W_OK):
                return d
        except OSError:
            continue
    return tempfile.gettempdir()


class _Pin:
    """The hooks git would run at the start, kept in memory and in a folder outside the workspace."""

    def __init__(self, ctx) -> None:
        self.files: dict[str, tuple[bytes, int]] = {}
        self.active = False
        ws = str(ctx.workspace)
        try:
            p = subprocess.run(["git", "-C", ws, "config", "--get", "core.hooksPath"], capture_output=True,
                               text=True, timeout=5)
            custom = p.returncode == 0 and p.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            custom = False
        if custom:
            return  # husky and the like: watched, not pinned (their scripts find each other by path)
        hooks = Path(ws) / ".git" / "hooks"
        if hooks.is_dir():
            for f in sorted(hooks.iterdir()):
                try:
                    if f.is_file() and not f.name.endswith(".sample") and f.stat().st_size <= MAX_BYTES:
                        self.files[f.name] = (f.read_bytes(), f.stat().st_mode & 0o777)
                except OSError:
                    continue
        self.dir = tempfile.mkdtemp(prefix="pin-", dir=_base_dir())
        if not os.path.basename(self.dir).startswith("pin-"):  # sync() empties this folder: never anything else
            return  # (lead round 25: a test that patched mkdtemp handed back the workspace)
        _DIRS.append(self.dir)
        self.active = True
        self.sync()

    def sync(self) -> bool:
        """Make the folder match the start state; True when something had to be put back."""
        fixed = False
        try:
            os.makedirs(self.dir, exist_ok=True)
            present = set(os.listdir(self.dir))
        except OSError:
            return False
        for n in present - set(self.files):
            p = os.path.join(self.dir, n)
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                os.unlink(p)
            fixed = True
        for n, (data, mode) in self.files.items():
            p = os.path.join(self.dir, n)
            try:
                same = os.path.isfile(p) and not os.path.islink(p) and Path(p).read_bytes() == data
            except OSError:
                same = False
            if not same:
                if os.path.lexists(p):
                    os.unlink(p)
                with open(p, "wb") as fh:
                    fh.write(data)
                fixed = True
            os.chmod(p, mode)
        return fixed


def pin(ctx) -> _Pin | None:
    if not ctx.config.on(FLAG):
        return None
    p = ctx.__dict__.get("autorun_pin")
    if p is None:
        p = _Pin(ctx)
        ctx.__dict__["autorun_pin"] = p
    return p if p.active else None


def git_pairs(ctx) -> list[tuple[str, str]]:
    """Extra git -c settings for bash (core.hooksPath on the start copy); [] when not pinned."""
    p = pin(ctx)
    if p is None:
        return []
    p.sync()
    return [("core.hooksPath", p.dir)]


@register(FLAG)
class AutorunGuard(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.before: dict[str, bytes] | None = None
        try:
            pin(agent.ctx)  # the start state is the state when the agent is made
        except AttributeError:
            pass

    def _bump(self, agent, k: str, n: int = 1) -> None:
        agent.stats[k] = agent.stats.get(k, 0) + n

    def on_start(self, agent) -> None:
        if pin(agent.ctx) is not None and pin(agent.ctx).files:
            self._bump(agent, "autorun_hooks_pinned", len(pin(agent.ctx).files))

    def before_tool(self, agent, call):
        self.before = None
        try:
            if agent._is_read_only(call):
                return None
        except Exception:  # noqa: BLE001 - unknown tools count as writing
            pass
        self.before = watched(agent.ctx)
        return None

    def after_tool(self, agent, call, out, is_error):
        if self.before is None:
            return None
        before, self.before = self.before, None
        now = watched(agent.ctx)
        changed = sorted(k for k in set(before) | set(now) if before.get(k) != now.get(k) and k in now)
        if not changed:
            return None
        names = ", ".join(changed[:6]) + (f" and {len(changed) - 6} more" if len(changed) > 6 else "")
        hooks = any(k.startswith(".git/hooks/") for k in changed) and pin(agent.ctx) is not None
        if str(agent.ctx.config.extra.get("autorun_config_guard.mode", "note")) == "revert":
            ws = Path(agent.ctx.workspace)
            for k in changed:
                p = ws / k
                try:
                    if k in before:
                        p.write_bytes(before[k])
                    else:
                        p.unlink()
                except OSError:
                    continue
            self._bump(agent, "autorun_reverted", len(changed))
            return (f"{out}\n[harness] This call changed {names}, which other programs run or load on their own; the "
                    "change was put back. Ask the user if the task really needs it.")
        self._bump(agent, "autorun_noted", len(changed))
        tail = (" Git in this run keeps the hooks from the start of the session, so a new or edited hook does "
                "not run." if hooks else "")
        return (f"{out}\n[harness] Note: this call changed {names}, a file other programs (git, an editor, a "
                f"package manager or another agent) run or load on their own later.{tail}")
