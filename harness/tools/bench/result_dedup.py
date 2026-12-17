"""Bench for result_dedup (tools round 75): what folding exact repeats saves in the repeat patterns agents show.

The eval suite's simulated models rarely repeat a call, so the ablation there shows a small effect. This bench
scripts the four repeat patterns the ideas log and the trajectory papers describe, on real files (a Python
standard-library module, a real unittest run) and counts the tokens each run sends to the model, with the flag
on and off. Nothing here uses a model's judgement: it measures the context, not whether a model copes with the
pointer line (that needs a real model).

  reread     read a 300+ line module, do three other things, read it again, twice more later
  test_rerun run a failing unittest, make an edit that does not fix it (a comment), run it again, three times
  poll       cat a status file six times while it does not change, then once after it changes
  edit_loop  read a file, edit one line, read it again (must NOT fold: the text changed)

    PYTHONPATH=. python3 -m harness.tools.bench.result_dedup
"""
from __future__ import annotations

import inspect
import json
import shutil
import sys
import tempfile
import textwrap
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall


def _calls(steps):
    out, n = [], 0
    for name, args in steps:
        n += 1
        out.append([ToolCall(f"b{n}", name, args)])
    out.append([ToolCall("fin", "finish", {"summary": "done"})])
    return out


def scenario(name: str, ws: Path):
    import json as stdlib_json
    src = Path(inspect.getsourcefile(stdlib_json.decoder)).read_text()
    (ws / "mod.py").write_text(src)
    (ws / "notes.txt").write_text("a\nb\n")
    if name == "reread":
        return _calls([("read_file", {"path": "mod.py"}), ("bash", {"command": "ls"}), ("grep", {"pattern": "def ", "path": "."}),
                       ("read_file", {"path": "notes.txt"}), ("read_file", {"path": "mod.py"}), ("bash", {"command": "wc -l mod.py"}),
                       ("read_file", {"path": "mod.py"})]), None
    if name == "test_rerun":
        (ws / "test_x.py").write_text(textwrap.dedent('''
            import unittest
            def add(a, b):
                return a - b  # the bug
            class T(unittest.TestCase):
                def test_add(self):
                    for a in range(20):
                        self.assertEqual(add(a, 2), a + 2, f"add({a}, 2)")
                def test_more(self):
                    self.assertEqual(add(1, 1), 2)
            '''))
        steps = []
        for i in range(3):
            steps.append(("bash", {"command": "python3 -m unittest test_x -v 2>&1"}))
            steps.append(("edit_file", {"path": "test_x.py", "old_string": "# the bug" if i == 0 else f"# the bug {i}",
                                        "new_string": f"# the bug {i + 1}"}))
        steps.insert(0, ("read_file", {"path": "test_x.py"}))
        steps.append(("bash", {"command": "python3 -m unittest test_x -v 2>&1"}))
        return _calls(steps), None
    if name == "poll":
        status = "\n".join(f"job {i}: running, step {i % 7} of 7, worker w{i % 4}" for i in range(40)) + "\n"
        (ws / "status.txt").write_text(status)
        steps = [("bash", {"command": "cat status.txt"}) for _ in range(6)]
        steps += [("bash", {"command": "echo change-now"}), ("bash", {"command": "cat status.txt"})]
        return _calls(steps), lambda: (ws / "status.txt").write_text(status.replace("running", "done"))
    if name == "edit_loop":
        return _calls([("read_file", {"path": "mod.py"}),
                       ("edit_file", {"path": "mod.py", "old_string": "class JSONDecodeError(ValueError):",
                                      "new_string": "class JSONDecodeError(ValueError):  # edited"}),
                       ("read_file", {"path": "mod.py"})]), None
    raise ValueError(name)


def run(name: str, on: bool) -> dict:
    ws = Path(tempfile.mkdtemp())
    try:
        script, mutate = scenario(name, ws)
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("result_dedup")
        agent = Agent(ScriptedModel(script), ws, cfg, clock=SimClock())
        if mutate:  # the polled file changes when the "echo change-now" call runs
            orig = agent._execute_call

            def wrapped(call, _orig=orig):
                if call.args.get("command") == "echo change-now":
                    mutate()
                return _orig(call)
            agent._execute_call = wrapped
        res = agent.run("task")
        u = res.stats["main_usage"]
        tool_msgs = [m for m in res.messages if m.role == "tool"]
        return {"input_tokens": u.input_tokens + u.cache_read_tokens + u.cache_write_tokens,
                "peak_context": res.stats["peak_context"], "dedup_hits": res.stats.get("dedup_hits", 0),
                "finished": res.finished, "outs": [m.content for m in tool_msgs]}
    finally:
        shutil.rmtree(ws, True)


def main() -> None:
    rows = []
    for name in ("reread", "test_rerun", "poll", "edit_loop"):
        off, on = run(name, False), run(name, True)
        save = 1 - on["input_tokens"] / off["input_tokens"]
        rows.append((name, off["input_tokens"], on["input_tokens"], save, off["peak_context"], on["peak_context"],
                     on["dedup_hits"], on["finished"] and off["finished"]))
    print(f"{'scenario':<11} {'input off':>10} {'input on':>10} {'saved':>7} {'peak off':>9} {'peak on':>8} {'folds':>6} done")
    for r in rows:
        print(f"{r[0]:<11} {r[1]:>10} {r[2]:>10} {r[3]:>6.1%} {r[4]:>9} {r[5]:>8} {r[6]:>6} {r[7]}")
    if "--json" in sys.argv:
        print(json.dumps(rows))


if __name__ == "__main__":
    main()
