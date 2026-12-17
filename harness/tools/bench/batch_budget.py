"""Bench for the per-turn tool result budget (tools round 48).

A model surveys a package: it reads all 12 modules in one turn (parallel read_file, ~1,350 tokens each,
~16,000 in all) to find the one module that defines `apply_discount`, whose position in its file varies by
trial. If the definition is not in what it was shown, it greps the saved full text (one more call).

Measured per arm, over 60 trials:
  tokens added by the survey turn     what goes into the history and is paid again every later turn
  found in the first view             the definition was in the text the model saw
  extra calls                         greps of the saved file when it was not
  input over the next 20 turns        the survey turn resent on each of the next 20 turns, plus one more resend
                                      for each extra call (an extra call is an extra model turn)

Run: PYTHONPATH=. python3 -m harness.tools.bench.batch_budget
"""
from __future__ import annotations

import dataclasses
import random
import shutil
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel, call

N_FILES, LINES, TRIALS, CARRY = 12, 90, 60, 20


def make_repo(ws: Path, rng: random.Random) -> tuple[str, int]:
    target = rng.randrange(N_FILES)
    line_no = rng.randrange(5, LINES - 5)
    for i in range(N_FILES):
        rows = [f"def helper_{i}_{j}(order):  # format order field {j} for the invoice report" for j in range(LINES)]
        if i == target:
            rows[line_no] = "def apply_discount(order, code):  # look up the code and lower the total"
        (ws / f"mod{i:02d}.py").write_text("\n".join(rows) + "\n")
    return f"mod{target:02d}.py", line_no


def trial(cfg: HarnessConfig, seed: int) -> dict:
    ws = Path(tempfile.mkdtemp())
    try:
        target, line_no = make_repo(ws, random.Random(seed))
        reads = [call("read_file", f"r{i}", path=f"mod{i:02d}.py") for i in range(N_FILES)]
        state: dict = {}

        def second(req):
            msgs = {m.tool_call_id: m for m in req.messages if m.role == "tool"}
            m = msgs[f"r{int(target[3:5])}"]
            state["survey"] = sum(tokens.count(x.content) for x in msgs.values())
            if "def apply_discount" in m.content:
                state["found"] = True
                return "done"
            state["found"] = False
            spill = m.content.split("Full text: ")[1].split(" ")[0] if "Full text: " in m.content else target
            return [call("grep", "g1", pattern="def apply_discount", path=spill)]

        model = ScriptedModel([reads, second, "done"])
        a = Agent(model, ws, cfg)
        a.run("Which module defines apply_discount?")
        extra = [m for m in a.messages if m.role == "tool" and m.tool_call_id == "g1"]
        return {"survey": state["survey"], "found": state["found"], "extra_calls": len(extra),
                "extra_tokens": sum(tokens.count(m.content) for m in extra)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    full = HarnessConfig.full()
    arms = [("no batch budget (before)", full.without("tool_batch_budget"))]
    for b in (10000, 6000, 4000):
        arms.append((f"budget {b}" + (" (default)" if b == 10000 else ""),
                     dataclasses.replace(full, extra={**full.extra, "tool_batch_budget.tokens": b})))
    print("| arm | tokens added by survey turn | found in first view | extra calls | "
          "input over the next 20 turns |")
    print("|---|---|---|---|---|")
    for label, cfg in arms:
        rows = [trial(cfg, s) for s in range(TRIALS)]
        survey = sum(r["survey"] for r in rows) / TRIALS
        extra_t = sum(r["extra_tokens"] for r in rows) / TRIALS
        found = sum(r["found"] for r in rows)
        calls = sum(r["extra_calls"] for r in rows) / TRIALS
        print(f"| {label} | {survey:.0f} | {found}/{TRIALS} | {calls:.2f} | {(survey + extra_t) * CARRY + calls * survey:.0f} |")


if __name__ == "__main__":
    main()
