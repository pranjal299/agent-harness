"""Bench for stale_lock_cleanup (tools round 102).

Scenarios in a real git repository through the real Agent and bash. Faults: a command that takes the index
lock is stopped by its timeout; the harness restarts with a lock left from a crash; a ref lock is left by a
stopped command. Each is followed by an ordinary `git add` and `git commit`; the scenario passes when the
commit lands. Benign: a process that is still running holds the index lock (it must be left alone), lock-named
project files (yarn.lock, Cargo.lock, poetry.lock) must be untouched, and plain git work must draw no note.

Run: PYTHONPATH=. python3 -m harness.tools.bench.stale_locks
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def _repo(ws: Path) -> None:
    for c in (["git", "init", "-q"], ["git", "config", "user.email", "a@b"], ["git", "config", "user.name", "a"],
              ["git", "commit", "-q", "--allow-empty", "-m", "i"]):
        subprocess.run(c, cwd=ws, check=False)


COMMIT = {"command": "echo x >> f.txt && git add f.txt && git commit -q -m change && echo COMMITTED"}


def _faults():
    return [
        ("index lock left by a command stopped by its timeout", False,
         [("bash", {"command": "touch .git/index.lock && sleep 30", "timeout": 2})]),
        ("index lock left by a crash before the harness restarted", True, []),
        ("ref lock left by a stopped command", False,
         [("bash", {"command": "touch .git/refs/heads/$(git branch --show-current).lock && sleep 30", "timeout": 2})]),
        ("quickly stopped command (lock under a second old)", False,
         [("bash", {"command": "touch .git/index.lock && kill -9 $$"})]),
    ]


def run() -> dict:
    from harness import Agent, HarnessConfig
    from harness.models.scripted import ScriptedModel
    from harness.types import ToolCall
    res = {}
    for on in (False, True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("stale_lock_cleanup")
        r = {"recovered": [], "faults": 0, "held_lock_removed": False, "project_locks_touched": 0, "plain_notes": 0}
        for label, pre_start, steps in _faults():
            ws = Path(tempfile.mkdtemp())
            try:
                _repo(ws)
                if pre_start:
                    (ws / ".git" / "index.lock").write_text("")
                    old = time.time() - 60
                    import os
                    os.utime(ws / ".git" / "index.lock", (old, old))
                a = Agent(ScriptedModel([]), ws, cfg)
                for m in a.middleware:
                    m.on_start(a)
                for tool, args in steps:
                    a._execute_call(ToolCall("s", tool, args))
                out = str(a._execute_call(ToolCall("c", "bash", COMMIT))[1])
                r["faults"] += 1
                if "COMMITTED" in out:
                    r["recovered"].append(label)
            finally:
                shutil.rmtree(ws, ignore_errors=True)
        # benign: a live holder, project lock files, plain git work
        ws = Path(tempfile.mkdtemp())
        holder = None
        try:
            _repo(ws)
            for n in ("yarn.lock", "Cargo.lock", "poetry.lock", "package-lock.json"):
                (ws / n).write_text("{}\n")
            lock = ws / ".git" / "index.lock"
            holder = subprocess.Popen(["python3", "-c", f"f=open({str(lock)!r},'w'); import time; time.sleep(30)"])
            time.sleep(1.5)
            a = Agent(ScriptedModel([]), ws, cfg)
            for m in a.middleware:
                m.on_start(a)
            a._execute_call(ToolCall("b", "bash", {"command": "git status --short >/dev/null; true"}))
            r["held_lock_removed"] = not lock.exists()
            holder.kill()
            holder.wait()
            holder = None
            lock.unlink(missing_ok=True)
            out = str(a._execute_call(ToolCall("p", "bash", COMMIT))[1])
            r["plain_notes"] += "[harness] Removed" in out or "looks stale" in out
            r["project_locks_touched"] = sum(not (ws / n).exists() for n in ("yarn.lock", "Cargo.lock", "poetry.lock",
                                                                              "package-lock.json"))
        finally:
            if holder is not None:
                holder.kill()
                holder.wait()
            shutil.rmtree(ws, ignore_errors=True)
        res["on" if on else "off"] = r
    return res


if __name__ == "__main__":
    for k, v in run().items():
        print(f"flag {k}: commits that went through after the fault {len(v['recovered'])}/{v['faults']} "
              f"{v['recovered']}; held lock removed {v['held_lock_removed']}; project lock files touched "
              f"{v['project_locks_touched']}; notes on plain git work {v['plain_notes']}")
