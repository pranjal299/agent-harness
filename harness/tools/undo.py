"""undo_edit: put a file back as it was before the harness's last edit to it (tools round 68).

A model that makes a wrong edit has three ways back today, all weak: retype the old text (costs output tokens
the size of the change, and the old text may be gone from context after compaction), send the inverse
edit_file (impossible for a pure deletion or an insertion whose text is not unique, and wrong when the file
changed since), or `git checkout` the file (throws away every earlier edit too, and needs a repository).
Gemini CLI keeps shadow checkpoints of files before each change for its /restore command (ideas log, no
numbers); this round gives the model the same thing as a tool, and measures how often the cheap ways fail.

Flag `edit_undo` (default on). Before write_file, edit_file or apply_patch the middleware keeps the file's
previous text (or "did not exist"); after a successful change it pushes that onto a per-file stack. The tool
`undo_edit(path, steps=1)` restores the text from before the last `steps` edits (deleting a file the harness
created), and refuses when the file changed since the harness last wrote it (bash, a formatter, the user),
unless the model passes force=true. Its result says what changed back and how many versions are left.
The tool is listed from the start: revealing it at the first edit changed the tool list mid-run, which breaks
the prompt cache (+21% cost on the longread family in the context budget test). An edit whose result carries a [diagnostics] or [cross-file] problem note gets one line saying how to undo it.

Params (HarnessConfig.extra):
    edit_undo.depth      default 20      versions kept per file
    edit_undo.max_bytes  default 4000000 total bytes kept; the oldest versions go first
Changes made by bash are not tracked (say so in the docs and the tool description).
"""
from __future__ import annotations

import difflib

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

FLAG = register_flag("edit_undo", "Keep each file's text before every harness edit and give the model an "
                     "undo_edit(path, steps) tool to restore it", area="tools")
WRITE_TOOLS = ("write_file", "edit_file", "apply_patch")
PROBLEM_MARKS = ("[diagnostics]", "[cross-file]")
MARK = "[harness]"


def _target(ctx: ToolContext, call):
    args = call.args if isinstance(call.args, dict) else {}
    path = args.get("path")
    if call.name == "apply_patch" and not path:
        from .patch import parse_hunks
        path, _ = parse_hunks(str(args.get("patch", "")))
    if not path:
        return None
    try:
        return ctx.resolve(str(path))
    except Exception:  # noqa: BLE001  the tool reports a bad path itself
        return None


def _read(p) -> str | None:
    try:
        return p.read_text() if p is not None and p.is_file() else None
    except (OSError, UnicodeDecodeError):
        return None


def _change(old: str | None, new: str | None) -> str:
    if old is None:
        return "deleted it (the harness had created it)"
    if new is None:
        return "recreated it"
    a, b = new.splitlines(), old.splitlines()
    plus = minus = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            minus += i2 - i1
            plus += j2 - j1
    return f"-{minus} +{plus} lines"


class History:
    """Per-file stacks of (text before the edit or None, text the edit wrote, tool name, step)."""

    def __init__(self, depth: int = 20, max_bytes: int = 4_000_000) -> None:
        self.depth, self.max_bytes = depth, max_bytes
        self.stacks: dict[str, list[tuple[str | None, str | None, str, int]]] = {}
        self.order: list[str] = []  # keys in push order, for byte trimming

    def push(self, key: str, before: str | None, after: str | None, tool: str, step: int) -> None:
        st = self.stacks.setdefault(key, [])
        st.append((before, after, tool, step))
        del st[:-self.depth]
        self.order.append(key)
        self._trim()

    def _size(self) -> int:
        return sum(len(b or "") + len(a or "") for st in self.stacks.values() for b, a, _, _ in st)

    def _trim(self) -> None:
        while self._size() > self.max_bytes and self.order:
            key = self.order.pop(0)
            st = self.stacks.get(key)
            if st:
                st.pop(0)
                if not st:
                    del self.stacks[key]

    def undo(self, key: str, steps: int):
        st = self.stacks.get(key) or []
        if steps > len(st):
            return None
        taken = st[-steps:]
        del st[-steps:]
        if not st:
            self.stacks.pop(key, None)
        return taken


def make_tool(mw: "EditUndo") -> Tool:
    def fn(ctx: ToolContext, args: dict) -> str:
        p = ctx.resolve(str(args["path"]), for_write=True)
        key = str(p)
        rel = ctx.rel(p)
        steps = int(args.get("steps", 1) or 1)
        st = mw.history.stacks.get(key) or []
        if not st:
            raise ToolError(f"No harness edit of {rel} to undo.",
                            "Only edits made with write_file, edit_file or apply_patch in this session can be undone; "
                            "changes made with bash cannot.")
        if steps < 1 or steps > len(st):
            raise ToolError(f"{rel} has {len(st)} edit{'s' if len(st) != 1 else ''} to undo, not {steps}.",
                            f"Call undo_edit with steps between 1 and {len(st)}.")
        now = _read(p)
        last_written = st[-1][1]
        if now != last_written and not args.get("force"):
            raise ToolError(f"{rel} changed since the harness last wrote it (by bash, a formatter or someone else), "
                            "so undoing would throw that change away.",
                            f"Read it first. To restore anyway, call undo_edit(path={rel!r}, steps={steps}, force=true).")
        taken = mw.history.undo(key, steps)
        before = taken[0][0]
        if before is None:
            if p.exists():
                p.unlink()
            ctx.read_state.pop(key, None)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(before)
            if p.suffix == ".py":
                for pyc in (p.parent / "__pycache__").glob(p.stem + ".*.pyc"):
                    try:
                        pyc.unlink()
                    except OSError:
                        pass
            ctx.read_state[key] = ctx.digest(p)
        mw.agent.stats["edit_undos"] = mw.agent.stats.get("edit_undos", 0) + 1
        what = ", ".join(t for _, _, t, _ in taken)
        left = len(mw.history.stacks.get(key) or [])
        return (f"Restored {rel} to its text before {what} (step {taken[0][3]}): {_change(before, now)}. "
                f"{left} earlier edit{'s' if left != 1 else ''} can still be undone.")

    tool = Tool(ToolSchema(
        "undo_edit",
        "Restore a file to its text before your last write_file/edit_file/apply_patch (steps=2: last two). "
        "Not for bash changes.",
        {"type": "object", "properties": {"path": {"type": "string"},
                                          "steps": {"type": "integer", "minimum": 1},
                                          "force": {"type": "boolean"}},
         "required": ["path"]}), fn)
    # Calling it twice undoes two edits, so the effect ledger must not dedupe it; a repeat after a crash is
    # still safe because it refuses when the file no longer holds what the harness last wrote.
    tool.workspace_only = True  # type: ignore[attr-defined]
    return tool


@register(FLAG)
class EditUndo(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        ex = agent.config.extra
        self.history = History(int(ex.get("edit_undo.depth", 20)), int(ex.get("edit_undo.max_bytes", 4_000_000)))
        self.pending: dict[str, tuple[str, str | None]] = {}
        self.tool = make_tool(self)

    def tools(self, agent) -> list:
        return [self.tool]

    def before_tool(self, agent, call):
        if call.name in WRITE_TOOLS:
            p = _target(agent.ctx, call)
            if p is not None:
                self.pending[call.id] = (str(p), _read(p))
        return None

    def after_tool(self, agent, call, out, is_error):
        snap = self.pending.pop(call.id, None)
        if snap is None or is_error:
            return None
        key, before = snap
        p = _target(agent.ctx, call)
        key = str(p) if p is not None else key
        from pathlib import Path
        after = _read(Path(key))
        if after == before:
            return None
        self.history.push(key, before, after, call.name, agent.step)
        if isinstance(out, str) and any(m in out for m in PROBLEM_MARKS):
            agent.stats["edit_undo_offers"] = agent.stats.get("edit_undo_offers", 0) + 1
            return f"{out}\n{MARK} undo_edit(path={agent.ctx.rel(Path(key))!r}) puts the file back as it was before this edit."
        return None

    def state(self):
        return {"stacks": {k: [list(e) for e in v] for k, v in self.history.stacks.items()}}

    def load_state(self, data):
        self.history.stacks = {k: [tuple(e) for e in v] for k, v in (data.get("stacks") or {}).items()}
        self.history.order = [k for k, v in self.history.stacks.items() for _ in v]
