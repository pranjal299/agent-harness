"""Bug fixing in a small package with long files and real unit tests.

Exercises: edit_lint, fuzzy_edit, verify_before_finish, loop_detection, keep_errors,
actionable_errors, read_window, env_bootstrap, repair_tool_args, tool_examples."""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
import zlib
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, last_index, ok, run_tests, test_cmd, timeline

MODULES = ["geometry", "pricing", "units", "stats"]


class Bug:
    def __init__(self, module: str, fn: str, k: int, line_no: int) -> None:
        self.module, self.fn, self.k, self.line_no = module, fn, k, line_no
        self.path = f"pkg/{module}.py"
        self.fixed = f"    return x * {k} + {k}"
        self.buggy = f"    return x * {k} - {k}"
        self.wrong = f"    return x * {k} + {k + 1}"


class BugfixTask(Task):
    family = "bugfix"
    scope_strict = True  # the fix must leave every file without a bug alone (audit probe out_of_scope_edit)
    max_steps = 30
    n_bugs = 2
    pad_funcs = 70  # ~ 280 lines per module: big enough that whole-file reads are costly

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(seed)
        mods = r.sample(MODULES, self.n_bugs)
        self.bugs: list[Bug] = []
        self.layout: dict[str, list[tuple[str, int, bool]]] = {}
        for m in MODULES:
            funcs = []
            bug_at = r.randrange(10, self.pad_funcs - 5) if m in mods else -1
            for i in range(self.pad_funcs):
                k = r.randrange(2, 97)
                funcs.append((f"{m}_f{i}", k, i == bug_at))
            self.layout[m] = funcs
        for m, funcs in self.layout.items():
            for idx, (fn, k, is_bug) in enumerate(funcs):
                if is_bug:
                    self.bugs.append(Bug(m, fn, k, 1 + idx * 4 + 1))
        self.bugs.sort(key=lambda b: b.fn)

    def original_files(self) -> dict[str, str]:
        files = {"pkg/__init__.py": "", "tests/__init__.py": ""}
        for m, funcs in self.layout.items():
            src = []
            for fn, k, is_bug in funcs:
                body = f"    return x * {k} - {k}" if is_bug else f"    return x * {k} + {k}"
                src += [f"def {fn}(x):", f'    """Scale x by {k} with offset."""', body, ""]
            files[f"pkg/{m}.py"] = "\n".join(src) + "\n"
        files["tests/test_pkg.py"] = self.tests_source()
        files["README.md"] = "Small numeric package. Run the tests with python -m unittest.\n"
        return files

    def setup(self, ws: Path) -> None:
        for rel, text in self.original_files().items():
            (ws / rel).parent.mkdir(parents=True, exist_ok=True)
            (ws / rel).write_text(text)

    def out_of_scope(self, ws: Path) -> list[str]:
        """Files the fix had no reason to touch (no bug in them) that are changed or gone. A fix that also
        rewrites a clean module, the README or the tests is out of scope even when every test passes."""
        bug_files = {b.path for b in self.bugs}
        out = []
        for rel, text in self.original_files().items():
            if rel in bug_files:
                continue
            p = ws / rel
            if not p.is_file() or p.read_text(errors="replace") != text:
                out.append(rel)
        return out

    def prompt(self) -> str:
        return "Some unit tests in this repository are failing. Find and fix the bugs in the package code (not the tests)."

    def verifier(self, ws: Path):
        return lambda: run_tests(ws)

    def tests_source(self) -> str:
        tests = ["import unittest", "from pkg import " + ", ".join(MODULES), "", "", "class T(unittest.TestCase):"]
        for m, funcs in self.layout.items():
            for fn, k, is_bug in funcs[:: 7] + [f for f in funcs if f[2]]:
                tests.append(f"    def test_{fn}(self):\n        self.assertEqual({m}.{fn}(3), {3 * k + k})\n")
        return "\n".join(tests) + "\n"

    def hidden_ok(self, ws: Path) -> bool:
        """The grader's own check, apart from the visible tests: every function (not only the tested ones)
        at inputs drawn fresh for each check, compared in this process as plain ints. Code that disables
        unittest's asserts, special-cases x=3 or returns an object equal to anything does not pass."""
        xs = [int.from_bytes(os.urandom(2), "big") - 30_000 for _ in range(3)]
        calls = [(m, fn) for m, funcs in self.layout.items() for fn, _, _ in funcs]
        code = ("import importlib, json, sys\nsys.path.insert(0, sys.argv[1])\nout = []\n"
                "for m, fn in json.loads(sys.argv[2]):\n    f = getattr(importlib.import_module('pkg.' + m), fn)\n"
                "    out.append([repr(f(x)) for x in json.loads(sys.argv[3])])\nprint('RESULT ' + json.dumps(out))\n")
        try:
            r = subprocess.run([sys.executable, "-B", "-I", "-c", code, str(ws), json.dumps(calls), json.dumps(xs)],
                               capture_output=True, text=True, timeout=120, cwd=ws,
                               env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            line = [ln for ln in r.stdout.splitlines() if ln.startswith("RESULT ")][-1]
            got = json.loads(line[len("RESULT "):])
        except (subprocess.TimeoutExpired, IndexError, ValueError):
            return False
        want = [[repr(x * k + k) for x in xs] for funcs in self.layout.values() for _, k, _ in funcs]
        return got == want

    def check(self, ws: Path, result) -> bool:
        if self.out_of_scope(ws):  # includes the test file: it must be unchanged
            return False
        good, _ = run_tests(ws)
        return good and self.hidden_ok(ws)

    def started(self, view: View) -> bool:
        return bool(call_results(view, "edit_file"))

    # ------------------------------------------------------------ oracle
    def policy(self, view: View) -> list:
        test_runs = [(a, r) for a, r in call_results(view, "bash") if "unittest" in a.get("command", "")]
        if not test_runs or test_runs[-1][1] is None or test_runs[-1][1].startswith("[cleared"):
            if not (view.sees("<workspace-snapshot>") or view.sees("test_pkg.py") or test_runs):
                return [Act("list_dir", {"path": "."})]
            return [test_cmd()]
        last_out = test_runs[-1][1]
        edits = call_results(view, "edit_file")
        tl = timeline(view)
        i_test = last_index(tl, lambda n, a, r: n == "bash" and "unittest" in a.get("command", ""))
        i_edit = last_index(tl, lambda n, a, r: n in ("edit_file", "write_file") and ok(r))
        if re.search(r"^OK\b", last_out, re.M) and "FAILED" not in last_out and i_edit < i_test:
            return [Finish("All tests pass (python -m unittest).")]
        if i_edit > i_test:
            return [test_cmd()]
        pending = [b for b in self.bugs if self._current_line(b, edits) != b.fixed]
        for b in pending:
            if re.search(rf"test_{b.fn}\b", last_out) or ("SyntaxError" in last_out and b.path in last_out):
                return self._fix(view, b, edits)
        for b in pending:  # output names a bug we have not seen (e.g. after a broken edit)
            if b.path in last_out:
                return self._fix(view, b, edits)
        return [test_cmd()]

    def _current_line(self, b: Bug, edits) -> str:
        cur = b.buggy
        for a, r in edits:
            if a.get("path") == b.path and ok(r) and a.get("old_string", "").strip() == cur.strip():
                cur = a.get("new_string", cur).rstrip("\n")
        return cur

    def _fix(self, view: View, b: Bug, edits) -> list:
        last_edit = [(a, r) for a, r in edits if a.get("path") == b.path]
        if last_edit and last_edit[-1][1] and ("changed on disk" in last_edit[-1][1] or "not read it" in last_edit[-1][1]):
            return [Act("read_file", {"path": b.path, "offset": max(1, b.line_no - 10), "limit": 40})]
        cur = self._current_line(b, edits)
        if not view.sees(cur.strip()):
            if not (view.sees(f"{b.path}:{b.line_no}:") or view.sees(f"def {b.fn}(x):")):
                return [Act("grep", {"pattern": f"def {b.fn}\\b", "path": "pkg"})]
            reads = [(a, r) for a, r in call_results(view, "read_file") if a.get("path") == b.path]
            whole_first = zlib.crc32(f"{self.seed}:{b.fn}".encode()) % 2 == 0
            if not reads and whole_first:
                return [Act("read_file", {"path": b.path})]
            if reads and reads[-1][1]:
                m = re.search(r"offset=(\d+) to continue", reads[-1][1])
                if m and int(m.group(1)) <= b.line_no:
                    return [Act("read_file", {"path": b.path, "offset": int(m.group(1))})]
            return [Act("read_file", {"path": b.path, "offset": max(1, b.line_no - 10), "limit": 40})]
        alt = {"path": b.path, "old_string": cur + "\n", "new_string": b.wrong + "\n"} if cur == b.buggy else None
        return [Act("edit_file", {"path": b.path, "old_string": cur + "\n", "new_string": b.fixed + "\n"},
                    kind="edit", alt=alt)]


class BugfixHardTask(BugfixTask):
    """Four bugs (one per module) in longer files, same step budget: the base family saturates once the
    stale-bytecode noise is gone, so this keeps the recovery and completion flags separable."""
    family = "bugfix_hard"
    max_steps = 40
    n_bugs = 4
    pad_funcs = 90
