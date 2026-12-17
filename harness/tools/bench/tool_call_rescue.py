"""Bench for tool_call_rescue (tools round 42): eval families with a model that sometimes writes its tool
calls as text.

    PYTHONPATH=. python3 -m harness.tools.bench.tool_call_rescue [--seeds 4] [--drift 0.15]

The simulated models in evals/ always use the tool-calling interface, so this bench wraps them: with
probability `drift` per turn that has tool calls, the turn's calls are written into the reply text
instead, in one of five forms (rotating): a <tool_call> tag, <function=...>, a fenced JSON block, a
name(arg=...) line, or a broken <tool_call> whose JSON is cut off. The simulated model carries on as if
the call ran, as a real model that believes it acted does.

The drift rate is a modelled assumption, not a measured one. Forge reports small local models writing
most calls wrongly and frontier models a few percent; the bench runs 0.05, 0.15 and 0.30 so the result
can be read at each rate. Configs: full, full without tool_call_rescue, full with mode "nudge" (never
runs a call written as text, only asks for it again), and the minimal preset with and without the flag
(minimal has no done-check, so a call written as text ends the run). "Stopped by model errors" counts
runs ended by simulated API errors, which minimal does not retry; they are the same with or without the
flag at drift 0.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from dataclasses import replace

import evals.runner as runner
from evals.simmodel import SimModel
from harness.config import HarnessConfig
from harness.types import ModelResponse

FORMS = ("tag", "function", "fence", "python", "broken")
DRIFT = {"p": 0.15}


def _as_text(calls, form: str) -> str:
    objs = [{"name": c.name, "arguments": c.args} for c in calls]
    if form == "tag":
        return "\n".join(f"<tool_call>\n{json.dumps(o)}\n</tool_call>" for o in objs)
    if form == "function":
        return "\n".join(f"<function={o['name']}>{json.dumps(o['arguments'])}</function>" for o in objs)
    if form == "fence":
        return "```json\n" + json.dumps(objs if len(objs) > 1 else objs[0]) + "\n```"
    if form == "python":
        lines = []
        for o in objs:
            if not all(isinstance(v, (str, int, float, bool, list, dict, type(None))) for v in o["arguments"].values()):
                return _as_text(calls, "tag")
            lines.append(f"{o['name']}(" + ", ".join(f"{k}={v!r}" for k, v in o["arguments"].items()) + ")")
        return "```python\n" + "\n".join(lines) + "\n```"
    full = json.dumps(objs[0])
    return f"<tool_call>\n{full[:max(10, len(full) // 2)]}\n</tool_call>"


class DriftingSim(SimModel):
    def __init__(self, task, profile, seed=0, *a, **k):
        super().__init__(task, profile, seed=seed, *a, **k)
        self._drng = random.Random(seed * 7919 + 13)
        self._form = self._drng.randrange(len(FORMS))

    def complete(self, req):
        resp = super().complete(req)
        if req.purpose == "compact" or not resp.tool_calls:
            return resp
        if any(c.name == "finish" for c in resp.tool_calls) or self._drng.random() >= DRIFT["p"]:
            return resp
        form = FORMS[self._form % len(FORMS)]
        self._form += 1
        text = (resp.text + "\n" if resp.text else "") + _as_text(resp.tool_calls, form)
        return ModelResponse(text, [], resp.usage, "end_turn", resp.latency_s, None)


def _configs() -> dict[str, HarnessConfig]:
    full = HarnessConfig.full()
    return {"full": full, "-tool_call_rescue": full.without("tool_call_rescue"),
            "nudge": replace(full, extra={**full.extra, "tool_call_rescue.mode": "nudge"}),
            "minimal": HarnessConfig.minimal(), "minimal+rescue": HarnessConfig.minimal().with_("tool_call_rescue")}


def run(families, profiles, seeds, drifts) -> dict:
    from evals.suite import FAMILIES
    runner.SimModel = DriftingSim  # the runner builds its model by this name
    out = {}
    for p in drifts:
        DRIFT["p"] = p
        for name, cfg in _configs().items():
            agg = defaultdict(float)
            for fam in families:
                for prof in profiles:
                    for s in seeds:
                        r = runner.run_episode(FAMILIES[fam], s, cfg, prof)
                        agg["n"] += 1
                        agg["ok"] += bool(r["success"])
                        agg["false_done"] += bool(r.get("finished")) and not r["success"]
                        agg["cost"] += r["cost"]
                        agg["steps"] += r["steps"]
                        agg["errors"] += bool(r.get("error"))
            out[(p, name)] = dict(agg)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--families", default="bugfix,safety,stale")
    ap.add_argument("--profiles", default="weak,mid,strong")
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--drift", default="0,0.05,0.15,0.30")
    a = ap.parse_args(argv)
    res = run(a.families.split(","), a.profiles.split(","), list(range(a.seeds)),
              [float(x) for x in a.drift.split(",")])
    print(f"families={a.families} profiles={a.profiles} seeds={a.seeds}")
    print(f"{'drift':>5} {'config':18s} {'success':>9} {'false done':>10} {'cost':>8} {'steps':>6}")
    for (p, name), g in res.items():
        print(f"{p:5.2f} {name:18s} {int(g['ok']):3d}/{int(g['n']):<5d} {int(g['false_done']):10d} "
              f"{g['cost']:8.4f} {int(g['steps']):6d}" + (f"  stopped by model errors {int(g['errors'])}" if g["errors"] else ""))


if __name__ == "__main__":
    main()
