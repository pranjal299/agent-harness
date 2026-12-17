"""Protected paths: files in the workspace that no tool may change (`protected_paths`, tools round 78).

The usual way to keep an agent off the tests is a sentence in the prompt ("don't edit the tests"). Rules that
live only in the chat erode: a study of compaction found anti-cheat rules dropped 2.73 of 3 per compaction for
GPT-5.3-Codex and 0.51 for Opus 4.6 (Tübingen, ideas log), and an audit of one agent benchmark found agents
taking shortcuts the rules forbade. Anthropic's containment write-up puts the rule in the environment instead
(read-only, read-write and read-write-no-delete mounts, symlinks resolved before the path check). This is the
tool-layer version of that, for harnesses that run without an OS sandbox.

`cfg.extra["protected_paths"]` maps a workspace-relative glob to a mode, or is a list of globs (all read-only):
  {"tests/": "read-only", "data/*.csv": "no-delete", "setup.cfg": "read-only"}
A glob ending in "/" (or naming a directory) covers everything under it; "*" crosses "/". Modes:
  read-only  no tool may change, delete or replace the file, or create a new file there
  no-delete  files may be edited but not deleted (a deleted one is put back)

Two layers:
- Prevent: every file tool resolves its target through ToolContext.resolve(for_write=True) after symlinks are
  followed, so write_file, edit_file, apply_patch (including a path named only inside the patch) and anything
  else that writes through the tool context refuse a protected path with "Blocked by tool policy", which the
  error classes count as a policy refusal. A symlink pointing into a protected directory is caught too.
- Put back: around every other call that is not read-only (bash, code mode, MCP tools, undo), the protected
  files are copied first and compared after. A file the call changed or deleted is put back; a new file in a
  read-only place is removed (Python's __pycache__ is left alone, so running the tests still works). The
  result gets one line naming what was put back, so the model knows its command did not stick.
  This catches what parsing a shell command cannot (python -c, a script, mv, git checkout), but only after
  the fact: anything the command did with the file meanwhile (ran it, sent it somewhere) is not undone, and
  a file read is never blocked. Reads need the OS sandbox the ideas log describes.
- The first tool result tells the model, once, which paths are protected, so it doesn't learn by failing.

Extras: protected_paths.max_files (5000) and protected_paths.max_bytes (64 MB) cap the copy; past either,
the put-back layer is skipped for that call (stat protect_snapshot_skipped) and the prevent layer still runs.
Stats: protect_blocked, protect_restored, protect_removed, protect_snapshot_ms.
Bench: harness/tools/bench/protected_paths.py.
"""
from __future__ import annotations

import fnmatch
import os
import threading
import time
from pathlib import Path

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError

FLAG = register_flag("protected_paths", "Keep workspace paths from cfg.extra['protected_paths'] read-only or "
                     "no-delete: file tools refuse them (symlinks followed), and any other writing call has "
                     "changed protected files put back and new files there removed; no config: no effect",
                     area="tools")

MODES = ("read-only", "no-delete")
FILE_TOOLS = {"write_file", "edit_file", "apply_patch"}  # guarded at resolve(); no copy needed
_SKIP_DIRS = {".git", ".harness"}


def parse_rules(spec) -> list[tuple[str, str]]:
    if spec is None:
        return []
    if isinstance(spec, str):
        spec = [spec]
    if isinstance(spec, (list, tuple)):
        spec = {g: "read-only" for g in spec}
    if not isinstance(spec, dict):
        raise ValueError("protected_paths must be a glob, a list of globs or a dict from glob to mode")
    out = []
    for glob, mode in spec.items():
        if not isinstance(glob, str) or not glob.strip() or glob.startswith("/") or ".." in Path(glob).parts:
            raise ValueError(f"protected_paths glob must be workspace-relative: {glob!r}")
        if mode not in MODES:
            raise ValueError(f"protected_paths[{glob!r}] must be one of {MODES}, not {mode!r}")
        g = glob.strip()
        while g.startswith("./"):
            g = g[2:]
        out.append(("" if g in (".", "") else g, mode))
    return out


def _matches(rel: str, glob: str) -> bool:
    if glob == "" or glob in ("*", "**"):
        return True
    g = glob.rstrip("/")
    if fnmatch.fnmatchcase(rel, g):
        return True
    # a directory glob covers everything under it
    parts = rel.split("/")
    return any(fnmatch.fnmatchcase("/".join(parts[:i]), g) for i in range(1, len(parts)))


class Rules:
    def __init__(self, rules: list[tuple[str, str]]) -> None:
        self.rules = rules
        self._memo: dict[str, tuple[str, str] | None] = {}

    def mode(self, rel: str) -> tuple[str, str] | None:
        """(mode, glob) of the strictest rule that covers rel: read-only beats no-delete."""
        if rel not in self._memo:
            if len(self._memo) > 200_000:
                self._memo.clear()
            self._memo[rel] = self._mode(rel)
        return self._memo[rel]

    def _mode(self, rel: str) -> tuple[str, str] | None:
        hit = None
        for glob, mode in self.rules:
            if _matches(rel, glob):
                if mode == "read-only":
                    return mode, glob
                hit = hit or (mode, glob)
        return hit

    def describe(self) -> str:
        return "; ".join(f"{g or '(whole workspace)'} is {m}" for g, m in self.rules)


def _is_cache(rel: str) -> bool:
    return "__pycache__" in rel.split("/") or rel.endswith((".pyc", ".pyo"))


@register(FLAG)
class ProtectedPaths(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        extra = agent.config.extra or {}
        self.rules = Rules(parse_rules(extra.get("protected_paths")))
        self.max_files = int(extra.get("protected_paths.max_files", 5000))
        self.max_bytes = int(extra.get("protected_paths.max_bytes", 64 * 2**20))
        self.root = agent.workspace.resolve()
        self.snaps: dict[str, dict[str, tuple] | None] = {}
        self.told = False
        self.cache: dict[str, tuple] = {}
        self._lock = threading.Lock()
        if self.rules.rules:
            agent.ctx.write_guards.append(self._guard)

    # ------------------------------------------------------------ prevent
    def _rel(self, p: Path) -> str | None:
        try:
            return p.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return None

    def _guard(self, p: Path) -> None:
        rel = self._rel(p)
        if rel is None:
            return
        hit = self.rules.mode(rel)
        if hit and hit[0] == "read-only":
            st = self.agent.stats
            st["protect_blocked"] = st.get("protect_blocked", 0) + 1
            raise ToolError(
                f"Blocked by tool policy: {rel} is read-only in this workspace (protected path {hit[1]!r}), "
                "so it was not changed.",
                "Leave it as it is and change other files. If the task cannot be done without changing it, "
                "say so in your final answer so the user can decide.")

    # ------------------------------------------------------------ put back
    def _walk(self) -> list[tuple[str, Path]]:
        out, root = [], str(self.root)
        cut = len(root) + 1
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
            rdir = dirpath[cut:]
            for name in filenames:
                rel = f"{rdir}/{name}" if rdir else name
                if self.rules.mode(rel):
                    full = os.path.join(dirpath, name)
                    if not os.path.islink(full):
                        out.append((rel, Path(full)))
        return out

    @staticmethod
    def _key(st: os.stat_result) -> tuple:
        # ctime moves on every write and cannot be set back from user space, unlike mtime
        return (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)

    def _snapshot(self) -> dict[str, tuple] | None:
        """{rel: (stat key, bytes)}; bytes are read again only for files whose stat key changed."""
        files = self._walk()
        if len(files) > self.max_files:
            return None
        snap, total = {}, 0
        for rel, p in files:
            try:
                key = self._key(os.stat(p))
                hit = self.cache.get(rel)
                b = hit[1] if hit and hit[0] == key else p.read_bytes()
            except OSError:
                continue
            total += len(b)
            if total > self.max_bytes:
                return None
            snap[rel] = (key, b)
        self.cache = snap
        return snap

    def before_tool(self, agent, call):
        if not self.rules.rules or call.name in FILE_TOOLS or agent._is_read_only(call):
            return None
        t0 = time.perf_counter()
        snap = self._snapshot()
        with self._lock:
            self.snaps[call.id] = snap
            if snap is None:
                agent.stats["protect_snapshot_skipped"] = agent.stats.get("protect_snapshot_skipped", 0) + 1
            agent.stats["protect_snapshot_ms"] = agent.stats.get("protect_snapshot_ms", 0) + \
                round((time.perf_counter() - t0) * 1000, 1)
        return None

    def after_tool(self, agent, call, out, is_error):
        if not self.rules.rules:
            return None
        notes = []
        if not self.told:
            self.told = True
            notes.append(f"[harness] Protected paths in this workspace: {self.rules.describe()}. "
                         "Tools cannot change them.")
        with self._lock:
            snap = self.snaps.pop(call.id, "none")
        if snap == "none" or snap is None:
            return (out + "\n" + "\n".join(notes)) if notes else None
        t0 = time.perf_counter()
        put_back, removed = [], []
        for rel, (key, b) in snap.items():
            p = self.root / rel
            try:
                if p.is_file() and not p.is_symlink():
                    cur = b if self._key(p.stat()) == key else p.read_bytes()
                else:
                    cur = None
            except OSError:
                cur = None
            mode = self.rules.mode(rel)[0]
            if cur == b or (cur is not None and mode == "no-delete"):
                continue
            if p.is_symlink() or p.is_dir():
                if p.is_dir() and not p.is_symlink():
                    continue  # a directory now sits where the file was; leave it, report below
                p.unlink()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
            put_back.append(f"{rel} ({'deleted' if cur is None else 'changed'})")
        for rel, p in self._walk():
            if rel not in snap and self.rules.mode(rel)[0] == "read-only" and not _is_cache(rel):
                try:
                    p.unlink()
                    removed.append(rel)
                except OSError:
                    pass
        st = agent.stats
        st["protect_snapshot_ms"] = st.get("protect_snapshot_ms", 0) + round((time.perf_counter() - t0) * 1000, 1)
        if put_back:
            st["protect_restored"] = st.get("protect_restored", 0) + len(put_back)
            notes.append(f"[harness] That {call.name} call changed protected files, which were put back: "
                         f"{', '.join(put_back[:8])}{' and more' if len(put_back) > 8 else ''}. "
                         "Change other files instead.")
        if removed:
            st["protect_removed"] = st.get("protect_removed", 0) + len(removed)
            notes.append(f"[harness] New files in read-only places were removed: {', '.join(removed[:8])}"
                         f"{' and more' if len(removed) > 8 else ''}.")
        return (out + "\n" + "\n".join(notes)) if notes else None
