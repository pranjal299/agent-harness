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

Round 69, flag `edit_undo_shell` (default on, needs edit_undo): bash and run_code changes too. Before each such
call the middleware snapshots the workspace into a private git store in .harness/shadow (git's object store and
index stat cache, so a snapshot costs one `git add -A`; the workspace's own .git is never used), and again
after it. When the two differ, the command and the files it added, changed or deleted are recorded. undo_edit
with no path puts those files back as they were before the last command (steps=N: the last N commands),
and refuses when one of them changed since (unless force=true); files the command did not touch stay as they
are, and so do edits made with the file tools. A command that failed or deleted a file gets one line saying
how to undo it. The shadow store skips .harness/, __pycache__/, *.pyc, node_modules/, .venv/ and nested .git
directories. A background job that keeps writing after the call returns is recorded only as far as the call
saw it. If git is missing or the first snapshot takes longer than edit_undo.shell_timeout_s (default 10),
snapshots stop for the run and stats say why.

Params (HarnessConfig.extra), round 69:
    edit_undo.shell_depth      default 20   bash commands that can be undone
    edit_undo.shell_timeout_s  default 10   per git call
"""
from __future__ import annotations

import difflib
import os
import re
import secrets
import subprocess
import time
from pathlib import Path

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

FLAG = register_flag("edit_undo", "Keep each file's text before every harness edit and give the model an "
                     "undo_edit(path, steps) tool to restore it", area="tools")
SHELL = register_flag("edit_undo_shell", "Snapshot the workspace (private git store) around each bash/run_code call "
                      "so undo_edit with no path can put back the files the last command changed", area="tools")
WRITE_TOOLS = ("write_file", "edit_file", "apply_patch")
SHELL_TOOLS = ("bash", "run_code")
FAILED = re.compile(r"\[exit code (-?[1-9]\d*|-\d+)")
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


class Shadow:
    """Snapshots of the whole workspace in a private git store (.harness/shadow), for undoing bash changes.

    Uses git's object store and index stat cache, so a snapshot after the first costs one `git add -A` over
    changed files only (about 6 to 21 ms on the two repos measured). The workspace's own .git is never touched:
    GIT_DIR points at the shadow store and user and system git config are not read. Each middleware instance
    keeps its own index file, so parallel sub-agents in one workspace do not fight over the index lock.
    """

    EXCLUDE = "/.harness/\n__pycache__/\n*.pyc\nnode_modules/\n.venv/\n.git\n"

    def __init__(self, root: Path, store: Path, timeout_s: float = 10.0) -> None:
        self.root, self.store, self.timeout_s = root, store, timeout_s
        self.index = store / f"index-{secrets.token_hex(4)}"
        self.broken = ""
        self.ms = 0.0

    def _env(self) -> dict:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_DIR=str(self.store), GIT_WORK_TREE=str(self.root), GIT_INDEX_FILE=str(self.index),
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
        return env

    def git(self, *args: str, data: bytes | None = None) -> bytes:
        r = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.fsmonitor=false",
                            "-c", "core.hooksPath=" + os.devnull, "-c", "gc.auto=0", *args],
                           cwd=self.root, env=self._env(), input=data, capture_output=True, timeout=self.timeout_s)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace").strip()[:200] or f"git {args[0]} failed")
        return r.stdout

    def snapshot(self) -> str | None:
        """Tree id of the workspace now, or None when snapshots are off for this run."""
        if self.broken:
            return None
        t0 = time.perf_counter()
        try:
            if not (self.store / "HEAD").exists():
                self.store.mkdir(parents=True, exist_ok=True)
                self.git("init", "-q")
                (self.store / "info").mkdir(exist_ok=True)
                (self.store / "info" / "exclude").write_text(self.EXCLUDE)
            self.git("add", "-A", "--ignore-errors", ".")
            return self.git("write-tree").decode().strip()
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            self.broken = str(e) or type(e).__name__
            return None
        finally:
            self.ms += (time.perf_counter() - t0) * 1000

    def changed(self, a: str, b: str) -> list[tuple[str, str]]:
        """(status, path) for every file that differs between two trees: A added, D deleted, M changed."""
        raw = self.git("diff-tree", "-r", "--no-renames", "--name-status", "-z", a, b).decode(errors="surrogateescape")
        parts = [p for p in raw.split("\0") if p]
        return [(parts[i][0], parts[i + 1]) for i in range(0, len(parts) - 1, 2)]

    def entry(self, tree: str, path: str) -> tuple[str, bytes] | None:
        """(mode, content) of a path in a tree, or None when the tree does not have it."""
        out = self.git("ls-tree", "-z", tree, "--", path).decode(errors="surrogateescape")
        line = out.split("\0")[0]
        if not line:
            return None
        meta, _ = line.split("\t", 1)
        mode, _, sha = meta.split()
        return mode, self.git("cat-file", "blob", sha)

    def restore(self, tree: str, path: str) -> None:
        p = self.root / path
        got = self.entry(tree, path)
        if p.is_symlink() or p.is_file():
            p.unlink()
        if got is None:
            parent = p.parent
            while parent != self.root and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()  # a directory the command made only for this file
                parent = parent.parent
            return
        mode, data = got
        p.parent.mkdir(parents=True, exist_ok=True)
        if mode == "120000":
            os.symlink(data.decode(errors="surrogateescape"), p)
        else:
            p.write_bytes(data)
            if mode == "100755":
                p.chmod(p.stat().st_mode | 0o111)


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


def _fresh(ctx: ToolContext, p: Path) -> None:
    """After a restore: drop stale bytecode and record the file as read, so the next edit is not refused."""
    if p.suffix == ".py":
        for pyc in (p.parent / "__pycache__").glob(p.stem + ".*.pyc"):
            try:
                pyc.unlink()
            except OSError:
                pass
    if p.exists():
        ctx.read_state[str(p)] = ctx.digest(p)
    else:
        ctx.read_state.pop(str(p), None)


def _names(paths: list[str], n: int = 6) -> str:
    return ", ".join(paths[:n]) + (f" and {len(paths) - n} more" if len(paths) > n else "")


def make_tool(mw: "EditUndo") -> Tool:
    def fn(ctx: ToolContext, args: dict) -> str:
        if not args.get("path"):
            if not mw.shell_on:
                raise ToolError("undo_edit needs a path.", "Pass the file to restore.")
            return mw.undo_shell(ctx, int(args.get("steps", 1) or 1), bool(args.get("force")))
        p = ctx.resolve(str(args["path"]), for_write=True)
        key = str(p)
        rel = ctx.rel(p)
        steps = int(args.get("steps", 1) or 1)
        st = mw.history.stacks.get(key) or []
        if not st:
            raise ToolError(f"No harness edit of {rel} to undo.",
                            "Only edits made with write_file, edit_file or apply_patch in this session can be undone "
                            "by path; " + ("for changes made by your last bash command, call undo_edit with no path."
                                           if mw.shell_on else "changes made with bash cannot."))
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
            _fresh(ctx, p)
        mw.agent.stats["edit_undos"] = mw.agent.stats.get("edit_undos", 0) + 1
        what = ", ".join(t for _, _, t, _ in taken)
        left = len(mw.history.stacks.get(key) or [])
        return (f"Restored {rel} to its text before {what} (step {taken[0][3]}): {_change(before, now)}. "
                f"{left} earlier edit{'s' if left != 1 else ''} can still be undone.")

    desc = "Restore a file to its text before your last write_file/edit_file/apply_patch (steps=2: last two). "
    desc += ("Leave out path to undo the file changes of your last bash command." if mw.shell_on
             else "Not for bash changes.")
    tool = Tool(ToolSchema(
        "undo_edit", desc,
        {"type": "object", "properties": {"path": {"type": "string"},
                                          "steps": {"type": "integer", "minimum": 1},
                                          "force": {"type": "boolean"}},
         "required": [] if mw.shell_on else ["path"]}), fn)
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
        self.shell_on = agent.config.on(SHELL)
        self.shell_depth = int(ex.get("edit_undo.shell_depth", 20))
        self.shell_timeout = float(ex.get("edit_undo.shell_timeout_s", 10))
        self.shadow: Shadow | None = None
        self.runs: list[dict] = []  # {before, after, cmd, step, changed: [[status, path], ...]}
        self.shell_pending: dict[str, str] = {}
        self.tool = make_tool(self)

    # ---------- bash changes (round 69) ----------
    def _shadow(self, agent) -> Shadow:
        if self.shadow is None:
            ws = agent.ctx.workspace.resolve()
            self.shadow = Shadow(ws, agent.ctx.state_dir.resolve() / "shadow", self.shell_timeout)
        return self.shadow

    def _snap(self, agent) -> str | None:
        sh = self._shadow(agent)
        tree = sh.snapshot()
        st = agent.stats
        st["edit_undo_snapshots"] = st.get("edit_undo_snapshots", 0) + 1
        st["edit_undo_snapshot_ms"] = round(sh.ms, 1)
        if sh.broken and "edit_undo_shell_off" not in st:
            st["edit_undo_shell_off"] = sh.broken[:120]
        return tree

    def undo_shell(self, ctx: ToolContext, steps: int, force: bool) -> str:
        n = len(self.runs)
        if not n:
            raise ToolError("No bash command has changed files in this session, so there is nothing to undo "
                            "without a path.", "To undo a write_file/edit_file/apply_patch edit, pass its path.")
        if steps < 1 or steps > n:
            raise ToolError(f"{n} bash command{'s' if n != 1 else ''} can be undone, not {steps}.",
                            f"Call undo_edit with steps between 1 and {n}.")
        sh = self._shadow(self.agent)
        taken = self.runs[-steps:]
        target: dict[str, str] = {}   # path -> tree holding its text before the earliest command
        expect: dict[str, str] = {}   # path -> tree holding the text the latest command left
        for run in taken:
            for _, path in run["changed"]:
                target.setdefault(path, run["before"])
                expect[path] = run["after"]
        now = self._snap(self.agent)
        if now is None:
            raise ToolError("The workspace snapshot store is not working, so bash changes cannot be undone.",
                            sh.broken[:200])
        drift: list[str] = []
        for tree in set(expect.values()):
            moved = {path for _, path in sh.changed(tree, now)}
            drift += [path for path, t in expect.items() if t == tree and path in moved]
        if drift and not force:
            raise ToolError(f"{_names(sorted(drift))} changed after that command ran, so undoing would throw "
                            "those changes away.",
                            f"Read them first. To restore anyway, call undo_edit(steps={steps}, force=true).")
        restored, deleted = [], []
        for path in sorted(target):
            sh.restore(target[path], path)
            q = sh.root / path
            (restored if q.exists() or q.is_symlink() else deleted).append(path)
            _fresh(ctx, q)
        del self.runs[-steps:]
        st = self.agent.stats
        st["edit_undos_shell"] = st.get("edit_undos_shell", 0) + 1
        cmds = "; ".join(f"`{r['cmd']}`" for r in taken)
        parts = []
        if restored:
            parts.append(f"restored {_names(restored)}")
        if deleted:
            parts.append(f"deleted {_names(deleted)} (made by the command)")
        left = len(self.runs)
        return (f"Put back the files changed by {cmds} (step {taken[0]['step']}): {'; '.join(parts)}. "
                f"{left} earlier bash command{'s' if left != 1 else ''} can still be undone.")

    def tools(self, agent) -> list:
        return [self.tool]

    def before_tool(self, agent, call):
        if self.shell_on and call.name in SHELL_TOOLS and not self.shell_pending:
            tree = self._snap(agent)  # nested calls (bash inside run_code) are covered by the outer snapshot
            if tree:
                self.shell_pending[call.id] = tree
            return None
        if call.name in WRITE_TOOLS:
            p = _target(agent.ctx, call)
            if p is not None:
                self.pending[call.id] = (str(p), _read(p))
        return None

    def after_tool(self, agent, call, out, is_error):
        if call.id in self.shell_pending:
            return self._after_shell(agent, call, out, is_error)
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

    def _after_shell(self, agent, call, out, is_error):
        before = self.shell_pending.pop(call.id)
        after = self._snap(agent)
        if not after or after == before:
            return None
        try:
            changed = self._shadow(agent).changed(before, after)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            return None
        if not changed:
            return None
        args = call.args if isinstance(call.args, dict) else {}
        cmd = " ".join(str(args.get("command") or args.get("code") or call.name).split())
        cmd = cmd if len(cmd) <= 80 else cmd[:77] + "..."
        self.runs.append({"before": before, "after": after, "cmd": cmd, "step": agent.step,
                          "changed": [list(c) for c in changed]})
        del self.runs[:-self.shell_depth]
        failed = is_error or (isinstance(out, str) and FAILED.search(out[-300:]))
        gone = [path for status, path in changed if status == "D"]
        if not isinstance(out, str) or not (failed or gone):
            return None
        agent.stats["edit_undo_offers"] = agent.stats.get("edit_undo_offers", 0) + 1
        what = f"deleted {_names(gone, 3)}" if gone else f"changed {len(changed)} file{'s' if len(changed) != 1 else ''}"
        return f"{out}\n{MARK} This command {what}; undo_edit() with no path reverses its file changes."

    def state(self):
        return {"stacks": {k: [list(e) for e in v] for k, v in self.history.stacks.items()},
                "runs": self.runs}

    def load_state(self, data):
        self.runs = [dict(r) for r in (data.get("runs") or [])]
        self.history.stacks = {k: [tuple(e) for e in v] for k, v in (data.get("stacks") or {}).items()}
        self.history.order = [k for k, v in self.history.stacks.items() for _ in v]
