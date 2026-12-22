"""Bench for tool_subset (tools round 107): a usage-based tool subset arm.

Steps, after Specialization by Subtraction (arXiv 2612.08852):
  1. development runs (seeds 0-2, every suite family, weak/mid/strong) with the full tool list, counting calls;
  2. pick a subset: tools called at least once plus their dependencies; once for the whole suite ("global")
     and once per family ("per family", a deployment that only does that kind of task);
  3. run development again with each subset and apply the adoption rule (cheaper, no task full solved lost);
  4. held-out seeds (100-102), never used to pick: full vs each subset, paired in the same workspace path.

    PYTHONPATH=. python3 -m harness.tools.bench.tool_subset
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import shutil
from collections import Counter, defaultdict

from harness.config import HarnessConfig

DEV, HELD = range(0, 3), range(100, 103)
PROFILES = ("weak", "mid", "strong")


def _cfg(keep):
    base = HarnessConfig.full()
    if keep is None:
        return base
    from dataclasses import replace
    return replace(base, extra={**base.extra, "tool_subset.keep": list(keep)})


def _job(job):
    import evals.runner as R
    import harness.agent as A
    from evals.suite import FAMILIES
    fam, seed, profile, arms = job
    path = f"/tmp/evd-subset/{fam}-{seed}-{profile}"

    real_mkdtemp = getattr(R.tempfile.mkdtemp, "real", R.tempfile.mkdtemp)

    def fixed_mkdtemp(suffix=None, prefix=None, dir=None):
        # Only the episode workspace (prefix "ev-") gets the fixed path; other temp dirs (autorun's hook
        # pin since tools round 96, sandbox homes) keep the real mkdtemp.
        if not (prefix or "").startswith("ev-") or dir is not None:
            return real_mkdtemp(suffix, prefix, dir)
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(path)
        return path

    fixed_mkdtemp.real = real_mkdtemp
    R.tempfile.mkdtemp = fixed_mkdtemp
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    calls: Counter = Counter()
    orig = A.Agent._execute_call

    def counting(self, call):
        calls[call.name] += 1
        return orig(self, call)

    A.Agent._execute_call = counting
    out = []
    try:
        for label, keep in arms:
            calls.clear()
            r = R.run_episode(FAMILIES[fam], seed, _cfg(keep), profile)
            out.append({"fam": fam, "seed": seed, "profile": profile, "arm": label, "success": r["success"],
                        "cost": r["cost"], "steps": r["steps"], "input_tokens": r["input_tokens"],
                        "left_out_calls": r["stats"].get("left_out_tool_calls", 0), "calls": dict(calls),
                        "bug": (r["error"] or "").startswith("HARNESS BUG"),
                        "task": f"{fam}/{profile}/{seed}"})
    finally:
        A.Agent._execute_call = orig
        R.tempfile.mkdtemp = real_mkdtemp
    return out


def _run(fams, seeds, arms_for, procs=4):
    jobs = [(f, s, p, arms_for(f)) for f in fams for p in PROFILES for s in seeds]
    with mp.Pool(procs) as pool:
        return [r for grp in pool.map(_job, jobs) for r in grp]


def offered_tokens(keep) -> int:
    """Tokens of the tool schemas offered on the first request of a plain run."""
    import tempfile
    from harness import Agent, tokens
    from harness.models.scripted import ScriptedModel
    ws = tempfile.mkdtemp()
    try:
        a = Agent(ScriptedModel([]), ws, _cfg(keep))
        for m in a.middleware:
            if hasattr(m, "on_start") and type(m).__name__ == "ToolSubset":
                m.on_start(a)
        return sum(tokens.count(json.dumps(t.schema.render() if hasattr(t.schema, "render") else
                                           t.schema.__dict__, default=str)) for t in a.registry.visible())
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def summarize(rows, arms):
    out = {}
    for arm in arms:
        rs = [r for r in rows if r["arm"] == arm]
        out[arm] = {"solved": sum(r["success"] for r in rs), "n": len(rs), "cost": round(sum(r["cost"] for r in rs), 3),
                    "steps": sum(r["steps"] for r in rs), "input_tokens": sum(r["input_tokens"] for r in rs),
                    "left_out_calls": sum(r["left_out_calls"] for r in rs), "bugs": sum(r["bug"] for r in rs)}
    base = {(r["task"]): r for r in rows if r["arm"] == arms[0]}
    for arm in arms[1:]:
        rs = [r for r in rows if r["arm"] == arm]
        out[arm]["wins"] = sum(r["success"] and not base[r["task"]]["success"] for r in rs)
        out[arm]["losses"] = sum(base[r["task"]]["success"] and not r["success"] for r in rs)
    return out


def main(procs=4) -> dict:
    from evals.suite import FAMILIES
    from harness.tools import subset
    fams = sorted(FAMILIES)
    dev_full = _run(fams, DEV, lambda f: [("full", None)], procs)
    glob = subset.pick(subset.calls_from(dev_full))
    per = {f: subset.pick(subset.calls_from(r for r in dev_full if r["fam"] == f)) for f in fams}
    arms = lambda f: [("global", glob), ("per family", per[f])]  # noqa: E731
    dev_sub = _run(fams, DEV, arms, procs)
    key = lambda r: r["task"]  # noqa: E731
    full_sorted = sorted(dev_full, key=key)
    decision = {}
    for arm in ("global", "per family"):
        sub = sorted((r for r in dev_sub if r["arm"] == arm), key=key)
        decision[arm] = subset.adopt(full_sorted, sub)
    held = _run(fams, HELD, lambda f: [("full", None), ("global", glob), ("per family", per[f])], procs)
    return {"global_keep": glob, "per_family_keep": per,
            "offered_tokens": {"full": offered_tokens(None), "global": offered_tokens(glob),
                               "per family (mean)": round(sum(offered_tokens(k) for k in per.values()) / len(per))},
            "dev": summarize(dev_full + dev_sub, ["full", "global", "per family"]), "adopt": decision,
            "held": summarize(held, ["full", "global", "per family"])}


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
