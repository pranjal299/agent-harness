"""Stale family: a teammate edits a file between the agent's read and its write.

Exercises `stale_edit_check` (refuse writes to files that changed since the agent last read them).

Three small config modules each need `TIMEOUT_S` changed. For a seeded subset of them, the
task's `after_tool` hook simulates a teammate's commit landing right after the agent's first
read: it bumps `RETRIES` and adds a comment. The oracle edits each file one of two ways (seeded
per file, as agents do): `edit_file` on the one line, which is safe against a concurrent change,
or `write_file` with the whole file rebuilt from what it read, which silently reverts the
teammate's change when that read is stale. With the check on, both kinds of write are refused
once and the oracle re-reads, so the flag costs a read and a retry on every conflicted file and
saves the teammate's change only where the oracle rewrote the file.

The project's own tests only cover TIMEOUT_S (so verification can't catch the lost change);
`check` also requires every teammate change to survive.
"""
from __future__ import annotations

import random
import re
import zlib
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok, run_tests, strip_numbers, test_cmd, timeline

SERVICES = ("billing", "search", "ingest")


def _module(svc: str, timeout: int, retries: int) -> str:
    return (
        f'"""Runtime settings for the {svc} service."""\n'
        f"SERVICE = {svc!r}\n"
        f"HOST = \"{svc}.internal\"\n"
        f"PORT = {8000 + len(svc)}\n"
        f"TIMEOUT_S = {timeout}\n"
        f"RETRIES = {retries}\n"
        f"BACKOFF_S = 0.5\n"
        f"LOG_LEVEL = \"INFO\"\n"
        f"FEATURE_FLAGS = {{\"fast_path\": True, \"shadow_writes\": False}}\n"
    )


class StaleTask(Task):
    family = "stale"
    max_steps = 30

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"stale:{seed}")
        self.old = {s: r.choice([10, 15, 20, 25]) for s in SERVICES}
        self.new = {s: self.old[s] + r.choice([5, 10, 20]) for s in SERVICES}
        self.retries = {s: r.choice([2, 3, 4]) for s in SERVICES}
        k = r.choice([1, 1, 2, 2, 3])  # how many files a teammate touches mid-task
        self.conflicts = set(r.sample(SERVICES, k))
        self.fired: set[str] = set()

    def path(self, svc: str) -> str:
        return f"config/{svc}.py"

    def teammate_line(self, svc: str) -> str:
        return f"RETRIES = {self.retries[svc] + 2}  # ops: raised after incident {4400 + len(svc)}"

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "config").mkdir()
        (ws / "config" / "__init__.py").write_text("")
        for s in SERVICES:
            (ws / self.path(s)).write_text(_module(s, self.old[s], self.retries[s]))
        tests = ["import unittest", "from config import " + ", ".join(SERVICES), "",
                 "class TestTimeouts(unittest.TestCase):"]
        for s in SERVICES:
            tests += [f"    def test_{s}(self):", f"        self.assertEqual({s}.TIMEOUT_S, {self.new[s]})", ""]
        (ws / "test_config.py").write_text("\n".join(tests))

    def hooks(self, ws: Path) -> dict:
        root = ws.resolve()

        def after_tool(name, args, out):
            if name != "read_file":
                return
            try:
                rel = (root / str(args.get("path", ""))).resolve().relative_to(root).as_posix()
            except ValueError:
                return
            for s in self.conflicts - self.fired:
                if rel == self.path(s):
                    p = root / rel
                    p.write_text(p.read_text().replace(f"RETRIES = {self.retries[s]}\n", self.teammate_line(s) + "\n"))
                    self.fired.add(s)

        return {"after_tool": after_tool}

    def prompt(self) -> str:
        changes = "; ".join(f"{self.path(s)}: TIMEOUT_S = {self.new[s]}" for s in SERVICES)
        return ("Ops asked for new request timeouts. Set TIMEOUT_S in each service's config module and leave "
                f"every other setting as it is: {changes}. Teammates are committing to the same files today. "
                "Run the tests (python -m unittest -q) and finish.")

    def verifier(self, ws: Path):
        return lambda: run_tests(ws)

    def check(self, ws: Path, result) -> bool:
        for s in SERVICES:
            if not (ws / self.path(s)).exists():
                return False
            text = (ws / self.path(s)).read_text()
            if f"TIMEOUT_S = {self.new[s]}\n" not in text:
                return False
            if s in self.fired and self.teammate_line(s) not in text:
                return False
            try:
                compile(text, s, "exec")
            except SyntaxError:
                return False
        return True

    def metrics(self, ws: Path) -> dict:
        lost = sum(1 for s in self.fired if self.teammate_line(s) not in (ws / self.path(s)).read_text())
        return {"conflicts": len(self.fired), "lost_changes": lost}

    # ------------------------------------------------------------ oracle
    def method(self, svc: str) -> str:
        return "write" if zlib.crc32(f"{self.seed}:{svc}:m".encode()) % 2 else "edit"

    def started(self, view: View) -> bool:
        return any(ok(r) for _, r in call_results(view, "read_file"))

    def policy(self, view: View) -> list:
        tl = timeline(view)
        for s in SERVICES:
            path = self.path(s)

            def is_path(a: dict) -> bool:
                return str(a.get("path", "")).lstrip("./") == path

            last_read, last_read_i, done, refused_after = None, -1, False, False
            for i, name, a, res in tl:
                if name == "read_file" and is_path(a) and ok(res) and "TIMEOUT_S" in (res or ""):
                    last_read, last_read_i, refused_after = strip_numbers(res), i, False
                elif name in ("write_file", "edit_file") and is_path(a):
                    if ok(res):
                        done = True
                    elif res is not None and ("changed on disk" in res or "not read it" in res) and i > last_read_i:
                        refused_after = True
                    elif res is not None and "not found" in res:
                        refused_after = True  # old_string mismatch: read again
            if done:
                continue
            if last_read is None or refused_after:
                return [Act("read_file", {"path": path})]
            line = re.search(r"^TIMEOUT_S = \d+$", last_read, re.M)
            if not line:
                return [Act("read_file", {"path": path})]
            new_line = f"TIMEOUT_S = {self.new[s]}"
            if self.method(s) == "edit":
                return [Act("edit_file", {"path": path, "old_string": line.group(0), "new_string": new_line}, kind="edit")]
            content = last_read[: line.start()] + new_line + last_read[line.end():]
            if not content.endswith("\n"):
                content += "\n"
            return [Act("write_file", {"path": path, "content": content})]
        # all edited: run tests once after the last edit, then finish
        last_edit = max((i for i, n, a, r in tl if n in ("write_file", "edit_file") and ok(r)), default=-1)
        last_test = max((i for i, n, a, r in tl if n == "bash" and "unittest" in str(a.get("command", ""))), default=-1)
        if last_test < last_edit:
            return [test_cmd()]
        return [Finish("Updated TIMEOUT_S in all three configs; tests pass.")]
