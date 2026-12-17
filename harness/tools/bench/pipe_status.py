"""Bench for bash_pipe_status: does a failure hidden by a pipe reach the model?

Builds a small project with a failing unittest suite (summary at the end of a long output), a failing build
script that writes errors to stderr, a crashing script and a passing twin of each, then runs realistic agent
pipelines through the real bash tool with the flag on and off. Reported per group:

- masked: the last stage succeeds while an earlier one fails. "signal" = the result says so explicitly (an
  exit code or pipe note); "text" = the failure is at least readable in the output (FAIL/Error/Traceback ...).
- clean: everything passes; any note is a false alarm.
- benign: an earlier stage exits non-zero for a harmless reason (SIGPIPE, grep found nothing, diff found a
  difference); any note is a false alarm.
- heldout_benign: harmless pipelines written after the rules were fixed, never tuned on.
- chained: `a | b && c` and `a | grep x || true`, where the failing pipe is not the last statement.
"neither" = no exit signal and no failure text: the model cannot tell. Notes are stripped before the text check.

Usage: python -m harness.tools.bench.pipe_status [--reps 3]
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall

TEST_FAIL = '''import unittest
class T(unittest.TestCase):
''' + "".join(f"    def test_{i}(self):\n        self.assertTrue(True)\n" for i in range(40)) + '''    def test_bad(self):
        self.assertEqual(1, 2)
if __name__ == "__main__":
    unittest.main(verbosity=2)
'''
TEST_OK = TEST_FAIL.replace("self.assertEqual(1, 2)", "self.assertEqual(2, 2)")
BUILD_FAIL = '''import sys
for i in range(30):
    print(f"compiling module_{i}.c")
print("error: undefined reference to `frob'", file=sys.stderr)
sys.exit(2)
'''
BUILD_OK = BUILD_FAIL.replace("sys.exit(2)", "sys.exit(0)").replace('print("error', 'print("note')
CRASH = 'import json\nprint("loading")\njson.loads("{bad")\n'
OK = 'print("loading")\nprint("done")\n'
LINT_FAIL = 'import sys\nfor i in range(50):\n    print(f"src/m{i}.py:1:1: ok")\nprint("src/x.py:3:1: E999 SyntaxError", file=sys.stderr)\nsys.exit(1)\n'

FAILS = ["python3 -m unittest suite_a 2>&1", "python3 suite_a.py 2>&1", "python3 build_a.py",
         "python3 build_a.py 2>&1", "python3 load_a.py", "python3 load_a.py 2>&1", "python3 lint_a.py",
         "python3 -c 'import nosuchmodule'", "sh -c 'echo working; kill -9 $$'", "python3 nothere.py"]
OKS = ["python3 -m unittest suite_b 2>&1", "python3 suite_b.py 2>&1", "python3 build_b.py",
       "python3 build_b.py 2>&1", "python3 load_b.py", "python3 load_b.py 2>&1"]
TAILS = ["tail -3", "head -5", "grep -i -E 'error|fail' || true", "tee run.log", "cat", "wc -l", "sort | uniq -c",
         "grep -c ok", "tail -20 | head -3"]
BENIGN = ["yes | head -3", "seq 1 1000000 | head -2", "grep zzz notes.txt | wc -l", "diff a.txt b.txt | head -5",
          "cat notes.txt | grep zzz | wc -l", "git grep zzz 2>/dev/null | head", "rg zzz . 2>/dev/null | head || true",
          "find . -name '*.py' | xargs grep -l zzz | head", "python3 -c 'print(\"x\"*100000)' | head -c 20",
          "cmp a.txt b.txt | cat"]
# Written after the rules in pipes.py were fixed; not tuned on.
HELDOUT_BENIGN = ["ls | sort", "printf 'b\\na\\n' | sort | uniq", "cat a.txt | tr a-z A-Z", "ls -la | head -3",
                  "echo hello | sed 's/h/j/'", "python3 -c 'print(1)' | awk '{print $1+1}'",
                  "find . -name '*.txt' | sort | head -3", "env | grep -c PATH", "du -sh . | cut -f1",
                  "ps aux | grep -v grep | head -1", "cat notes.txt | grep -v zzz | head -2",
                  "seq 1 50 | paste -sd+ | bc 2>/dev/null || true", "yes abc | head -100 | sort -u",
                  "grep -r zzz . | head -1", "ls *.py | wc -l"]
CHAINED = ["python3 suite_a.py 2>&1 | tail -3 || echo tests-ran", "python3 build_a.py 2>&1 | grep -i error || true",
           "python3 lint_a.py | wc -l && echo counted", "python3 suite_a.py 2>&1 | tail -3 && echo ok", "python3 build_a.py | tail -2; echo done",
           "python3 load_a.py 2>&1 | tail -1 && python3 load_b.py"]

FAIL_TEXT = re.compile(r"FAIL|Error|error:|Traceback|Killed|No such file|E999", re.I)
SIGNAL = re.compile(r"\[pipe:|\[exit code -?[1-9]")


def setup() -> Path:
    ws = Path(tempfile.mkdtemp(prefix="pipebench-"))
    files = {"suite_a.py": TEST_FAIL, "suite_b.py": TEST_OK, "build_a.py": BUILD_FAIL, "build_b.py": BUILD_OK,
             "load_a.py": CRASH, "load_b.py": OK, "lint_a.py": LINT_FAIL, "notes.txt": "alpha\nbeta\n",
             "a.txt": "a\nb\n", "b.txt": "a\nc\n"}
    for name, text in files.items():
        (ws / name).write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=ws, capture_output=True)
    return ws


def run(agent: Agent, cmd: str) -> tuple[str, float]:
    t = time.perf_counter()
    _, out, _ = agent._execute_call(ToolCall(id="b", name="bash", args={"command": cmd, "timeout": 30}))
    return out, (time.perf_counter() - t) * 1000


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=1)
    a = ap.parse_args()
    ws = setup()
    groups = {"masked": [f"{f} | {t}" for f in FAILS for t in TAILS],
              "clean": [f"{o} | {t}" for o in OKS for t in TAILS],
              "benign": BENIGN, "heldout_benign": HELDOUT_BENIGN, "chained": CHAINED,
              "no_pipe": FAILS + OKS}
    try:
        for name, cfg in (("off", HarnessConfig.full().without("bash_pipe_status")), ("on", HarnessConfig.full())):
            agent = Agent(ScriptedModel([]), ws, cfg)
            print(f"== {name}")
            for g, cmds in groups.items():
                sig = txt = notes = invisible = 0
                ms: list[float] = []
                flagged = []
                for _ in range(a.reps):
                    for c in cmds:
                        out, t = run(agent, c)
                        ms.append(t)
                        s = bool(SIGNAL.search(out))
                        sig += s
                        body = "\n".join(l for l in out.splitlines() if not l.startswith("[pipe:"))
                        txt += bool(FAIL_TEXT.search(body))
                        invisible += not (s or FAIL_TEXT.search(body))
                        if "[pipe:" in out:
                            notes += 1
                            if g in ("clean", "benign", "heldout_benign"):
                                flagged.append(c)
                n = len(cmds) * a.reps
                ms.sort()
                print(f"  {g:15s} n={n:4d} signal {100 * sig / n:5.1f}%  text {100 * txt / n:5.1f}%  "
                      f"neither {100 * invisible / n:5.1f}%  pipe notes {notes:3d}  median {ms[len(ms) // 2]:.0f} ms")
                for c in sorted(set(flagged)):
                    print(f"      flagged: {c}")
    finally:
        shutil.rmtree(ws, ignore_errors=True)


if __name__ == "__main__":
    main()
