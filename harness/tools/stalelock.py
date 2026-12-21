"""Stale lock files left by stopped commands are cleared (`stale_lock_cleanup`, tools round 102).

When a command is killed while it holds a lock file (git add or commit stopped by a timeout, a crash of the
harness mid-run), the lock stays behind and every later command that needs it fails: git answers "Unable to
create '.git/index.lock': File exists. Another git process seems to be running". The model then spends
steps on it, or deletes things it should not. The crash-consistency study in the ideas log (PromptCrash,
Purdue/UCSD, Dec 11) found user inputs and lock files behind more than 71% of the 185 crash bugs it found in
Claude Code and Codex, with stale lock cleanup among the fixes.

With the flag on, before and after each bash call and once when the agent starts, lock files under .git (index.lock,
HEAD.lock, refs/**.lock, config.lock, packed-refs.lock and the like, and those of nested repositories and
worktrees), plus globs in `stale_lock_cleanup.paths` are checked. A lock is stale when no running process has
it open (every /proc/<pid>/fd is checked) and, while any git process is running, it is at least
`stale_lock_cleanup.min_age_s` (1) seconds old (git closes its lock just before renaming it into place).
A stale lock is removed and the result gets one line saying so; `stale_lock_cleanup.mode = "note"` only names
it. A lock that some process holds open (a git command still running, a background job) is left alone.
Lock-named files that are not locks (yarn.lock, Cargo.lock, poetry.lock, package-lock.json) are never touched,
since only paths under .git and the configured globs are looked at.

Limits: Linux only (/proc); a lock held by a process in another PID namespace (a container sharing the
workspace) looks free; a git process that has the lock closed for a moment between writes is not caught by the
age check if it lasts longer than min_age_s (git keeps the fd open while it writes, so this is rare).
Stats: stale_locks_removed, stale_locks_noted.
Bench: harness/tools/bench/stale_locks.py.
"""
from __future__ import annotations

import glob
import os
import sys
import time
from pathlib import Path

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("stale_lock_cleanup", "After a bash call (and at start), remove git lock files (.git/index.lock, "
                     "ref locks, ...) that no running process holds open and that are over a second old, so a "
                     "command killed by a timeout or a crash does not leave git refusing to run; mode note only "
                     "names them", area="tools")

GIT_LOCKS = (".git/*.lock", ".git/refs/**/*.lock", ".git/modules/**/*.lock", ".git/worktrees/*/*.lock",
             "*/.git/*.lock", "*/.git/refs/**/*.lock")


def _candidates(ws: Path, extra) -> list[Path]:
    out: list[Path] = []
    for g in list(GIT_LOCKS) + [str(x) for x in (extra or ())]:
        for p in glob.glob(str(ws / g), recursive=True):
            pp = Path(p)
            if pp.is_file() and not pp.is_symlink() and pp not in out:
                out.append(pp)
    return out


def _git_running() -> bool:
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open(f"/proc/{pid}/comm") as f:
                    if f.read().strip().startswith("git"):
                        return True
            except OSError:
                continue
    return False


def _open_paths() -> set[str] | None:
    """Every path some process has open, or None when /proc can't tell us."""
    if not sys.platform.startswith("linux") or not os.path.isdir("/proc/self/fd"):
        return None
    held: set[str] = set()
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        d = f"/proc/{pid}/fd"
        try:
            fds = os.listdir(d)
        except OSError:
            continue
        for fd in fds:
            try:
                held.add(os.readlink(f"{d}/{fd}"))
            except OSError:
                continue
    return held


def stale(ws: Path, extra=None, min_age_s: float = 1.0) -> list[Path]:
    cands = _candidates(ws, extra)
    if not cands:
        return []
    held = _open_paths()
    if held is None:
        return []
    now = time.time()
    # the age check only matters while some git process runs (it could be between closing and renaming its lock)
    if not _git_running():
        min_age_s = 0.0
    out = []
    for p in cands:
        try:
            real = os.path.realpath(p)
            if real in held or str(p) in held:
                continue
            if now - p.stat().st_mtime < min_age_s:
                continue
        except OSError:
            continue
        out.append(p)
    return out


@register(FLAG)
class StaleLocks(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        x = agent.config.extra
        self.mode = x.get("stale_lock_cleanup.mode", "remove")
        if self.mode not in ("remove", "note"):
            raise ValueError("stale_lock_cleanup.mode must be 'remove' or 'note'")
        self.extra = x.get("stale_lock_cleanup.paths") or ()
        self.min_age = float(x.get("stale_lock_cleanup.min_age_s", 1.0))
        self.start_note: str | None = None

    def _sweep(self, agent) -> str | None:
        ws = Path(agent.ctx.workspace)
        found = stale(ws, self.extra, self.min_age)
        if not found:
            return None
        names = ", ".join(str(p.relative_to(ws)) for p in found[:5]) + (" and more" if len(found) > 5 else "")
        if self.mode == "note":
            agent.stats["stale_locks_noted"] = agent.stats.get("stale_locks_noted", 0) + len(found)
            return (f"[harness] {names} looks stale: no running process holds it. If git refuses to run, it was "
                    "left by a stopped command and can be removed.")
        gone = 0
        for p in found:
            try:
                p.unlink()
                gone += 1
            except OSError:
                continue
        if not gone:
            return None
        agent.stats["stale_locks_removed"] = agent.stats.get("stale_locks_removed", 0) + gone
        return (f"[harness] Removed {names}: a lock file left by a command that was stopped (no running process "
                "held it), so git can run again.")

    def on_start(self, agent) -> None:
        self.start_note = self._sweep(agent)

    def before_tool(self, agent, call):
        # a lock the last call left younger than min_age_s is caught here, before git trips on it
        if call.name == "bash":
            pre = self._sweep(agent)
            if pre:
                self.start_note = (self.start_note + "\n" + pre) if self.start_note else pre
        return None

    def after_tool(self, agent, call, out, is_error):
        if call.name != "bash":
            return None
        note = self._sweep(agent)
        if self.start_note:
            note = self.start_note + ("\n" + note if note else "")
            self.start_note = None
        if not note or not isinstance(out, str):
            return None
        return f"{out}\n{note}"

    def tail_notes(self, agent) -> list[str]:
        if self.start_note:
            n, self.start_note = self.start_note, None
            return [n]
        return []
