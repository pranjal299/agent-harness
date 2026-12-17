"""Run the planning workstream's ablations and write docs/results/planning.md.

    python -m harness.planning.bench.run [--seeds 60] [--out docs/results]

Every comparison is paired: the same seeds run under each config, and SimModel's draws are
deterministic per (seed, tag), so configs differ only where the feature changes what happens.
Success: rate with a 95% Wilson interval; difference vs the reference with an exact two-sided
sign test on the discordant seeds (McNemar). Cost and time: mean, and paired mean difference.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from evals import runner
from harness.config import HarnessConfig

from . import tasks as T

PROFILES = ("weak", "mid", "strong")


def cfg(*mods: str, **extra) -> HarnessConfig:
    c = HarnessConfig.full()
    for m in mods:
        c = c.without(m[1:]) if m[0] == "-" else c.with_(m[1:])
    if extra:
        c = replace(c, extra={**c.extra, **{k.replace("__", "."): v for k, v in extra.items()}})
    return c


def maze_with_anchor(a: float):
    return type(f"PlanMazeAnchor{int(a * 100)}", (T.PlanMazeTask,), {"anchor": a, "family": "planmaze"})


# experiment -> (task class, reference variant name, [(variant name, config)])
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

EXPERIMENTS = {
    "checklist": (T.PlanChecklistTask, "full", [
        ("full", cfg()),
        ("full (A/A)", cfg()),
        ("-todo_gate", cfg("-todo_gate")),
        ("-todo_recitation", cfg("-todo_recitation")),
        ("+completion_checklist", cfg("+completion_checklist")),
        ("-todo_gate +completion_checklist", cfg("-todo_gate", "+completion_checklist")),
        ("+critic_review", cfg("+critic_review")),
        ("todo_gate.max_refusals=2", cfg(todo_gate__max_refusals=2)),
        ("todo_gate.reset_on_progress=False", cfg(todo_gate__reset_on_progress=False)),
        ("-todo_recitation +completion_checklist", cfg("-todo_recitation", "+completion_checklist")),
        ("-todo_recitation +critic_review", cfg("-todo_recitation", "+critic_review")),
        ("minimal", HarnessConfig.minimal()),
    ]),
    "fanout": (T.PlanFanoutTask, "full", [
        ("full", cfg()),
        ("full (A/A)", cfg()),
        ("-parallel_subagents", cfg("-parallel_subagents")),
        ("-subagents", cfg("-subagents")),
    ]),
}
for _a in (0.0, 0.05, 0.10, 0.20):
    EXPERIMENTS[f"backtrack anchor={_a:.2f}"] = (maze_with_anchor(_a), "full", [
        ("full", cfg()),
        ("full (A/A)", cfg()),
        ("-backtrack", cfg("-backtrack")),
        ("backtrack.require_repeat=False", cfg(backtrack__require_repeat=False)),
        ("-keep_errors", cfg("-keep_errors")),
        ("-backtrack -keep_errors", cfg("-backtrack", "-keep_errors")),
        ("-loop_detection", cfg("-loop_detection")),
        ("-backtrack -loop_detection", cfg("-backtrack", "-loop_detection")),
    ])

_STOP = [("full", cfg()), ("full (A/A)", cfg())] + [
    (f"+stop_when_stuck patience={k}", cfg("+stop_when_stuck", stop_when_stuck__patience=k)) for k in (4, 6, 8, 12)]
EXPERIMENTS["stop: checklist"] = (T.PlanChecklistTask, "full", _STOP)
EXPERIMENTS["stop: fanout"] = (T.PlanFanoutTask, "full", _STOP)
EXPERIMENTS["stop: maze anchor=0.20"] = (maze_with_anchor(0.20), "full", _STOP)

from harness.config import recommended as _recommended


def rcfg(*mods: str, base=None, **extra) -> HarnessConfig:
    c = base or _recommended()
    for m in mods:
        c = c.without(m[1:]) if m[0] == "-" else c.with_(m[1:])
    if extra:
        c = replace(c, extra={**c.extra, **{k.replace("__", "."): v for k, v in extra.items()}})
    return c


def _verify_arms(*base_mods):
    tag = (" " + " ".join(base_mods)) if base_mods else ""
    return [
        (f"recommended{tag}", rcfg(*base_mods)),
        (f"recommended{tag} (A/A)", rcfg(*base_mods)),
        (f"+completion_checklist{tag}", rcfg(*base_mods, "+completion_checklist")),
        (f"+request_checklist{tag}", rcfg(*base_mods, "+request_checklist")),
        (f"+critic_review diff{tag}", rcfg(*base_mods, "+critic_review", critic_review__mode="free")),
        (f"+critic_review trajectory{tag}", rcfg(*base_mods, "+critic_review", critic_review__mode="free",
                                                  critic_review__evidence="trajectory")),
        (f"+critic_review requirements{tag}", rcfg(*base_mods, "+critic_review", critic_review__mode="requirements")),
    ]


_NOPLAN = ("-todo_gate", "-todo_recitation")
EXPERIMENTS["verify arms: checklist"] = (T.PlanChecklistTask, "recommended", _verify_arms())
EXPERIMENTS["verify arms: checklist, no todo list"] = (T.PlanChecklistTask, "recommended -todo_gate -todo_recitation",
                                                       _verify_arms(*_NOPLAN))
EXPERIMENTS["verify arms: fanout"] = (T.PlanFanoutTask, "recommended", _verify_arms())
EXPERIMENTS["verify arms: maze anchor=0.10"] = (maze_with_anchor(0.10), "recommended", _verify_arms())


def _job(args):
    exp, vname, profile, seed = args
    task_cls, _, variants = EXPERIMENTS[exp]
    config = dict(variants)[vname]
    r = runner.run_episode(task_cls, seed, config, profile)
    d = {k: r[k] for k in ("success", "steps", "cost", "sim_time", "input_tokens", "error")}
    st = r.get("stats") or {}
    d.update({k: st.get(k, 0) for k in ("critic_calls", "critic_rejections", "critic_approvals",
                                        "critic_mech_rejections", "critic_uncited", "subagent_steps",
                                        "critical_sub_steps")})
    # critical steps (Kimi K2.5): orchestrator turns plus the longest child of each fan-out stage
    d["critical_steps"] = d["steps"] - d["subagent_steps"] + d["critical_sub_steps"]
    return exp, vname, profile, seed, d


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def sign_test(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def summarize(rows: dict, seeds: list[int]) -> dict:
    out = {}
    for exp, (_, ref, variants) in EXPERIMENTS.items():
        for profile in PROFILES:
            base = {s: rows[(exp, ref, profile, s)] for s in seeds}
            for vname, _ in variants:
                rs = {s: rows[(exp, vname, profile, s)] for s in seeds}
                k = sum(r["success"] for r in rs.values())
                wins = sum(rs[s]["success"] and not base[s]["success"] for s in seeds)
                losses = sum(base[s]["success"] and not rs[s]["success"] for s in seeds)
                n = len(seeds)
                mean = lambda key, d: sum(r[key] for r in d.values()) / n
                out[(exp, vname, profile)] = {
                    "success": k / n, "ci": wilson(k, n), "wins": wins, "losses": losses,
                    "p": sign_test(wins, losses),
                    "steps": mean("steps", rs), "crit": mean("critical_steps", rs), "cost": mean("cost", rs), "time": mean("sim_time", rs),
                    "d_cost": mean("cost", rs) - mean("cost", base), "d_time": mean("sim_time", rs) - mean("sim_time", base),
                    "bugs": sum(1 for r in rs.values() if (r["error"] or "").startswith("HARNESS BUG")),
                    "per_solved": sum(r["cost"] for r in rs.values()) / k if k else float("inf"),
                    # reviewer quality (Northeastern/Ant-style logging): a pass that was wrong, a rejection that led to a fix
                    "approved": sum(1 for r in rs.values() if r.get("critic_approvals")),
                    "false_pass": sum(1 for r in rs.values() if r.get("critic_approvals") and not r["success"]),
                    "rejected": sum(1 for r in rs.values() if r.get("critic_rejections")),
                    "repaired": sum(1 for r in rs.values() if r.get("critic_rejections") and r["success"]),
                }
    return out


def report(summary: dict, seeds: list[int], secs: float) -> str:
    lines = [
        "# Planning workstream eval results", "",
        f"Simulated model (evals/simmodel.py), {len(seeds)} paired seeds per cell, profiles weak / mid / strong. "
        f"Run time {secs:.0f}s. Generated by `python -m harness.planning.bench.run`.", "",
        "Success is the share of seeds where the task check passed, with a 95% Wilson interval. "
        "W/L counts seeds the variant won or lost against the reference config of that experiment; "
        "p is an exact sign test on those. Cost is simulated dollars per episode; time is simulated "
        "wall-clock seconds; $/solved is total cost over solved episodes. Crit. steps counts the orchestrator's model turns plus, for each group of sub-agents run together, only the longest child (Kimi K2.5's critical-steps metric): it tracks latency in model turns, where steps tracks total work. Reviewer: episodes where the reviewer "
        "approved and the task still failed, and episodes it rejected that ended solved. "
        "These are mechanism checks under stated assumptions, not real-model effect sizes.", ""]
    for exp, (task_cls, ref, variants) in EXPERIMENTS.items():
        lines += [f"## {exp} (task `{task_cls.family}`, reference `{ref}`)", "",
                  "| variant | profile | success | 95% CI | W/L vs ref | p | steps | crit. steps | cost $ | Δcost | $/solved | time s | Δtime | reviewer |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for vname, _ in variants:
            for profile in PROFILES:
                s = summary[(exp, vname, profile)]
                bug = f" ⚠{s['bugs']} harness bugs" if s["bugs"] else ""
                rev = (f"false pass {s['false_pass']}/{s['approved']}, repaired {s['repaired']}/{s['rejected']}"
                       if s["approved"] or s["rejected"] else "")
                lines.append(f"| {vname}{bug} | {profile} | {s['success']:.0%} | {s['ci'][0]:.0%}–{s['ci'][1]:.0%} | "
                             f"{s['wins']}/{s['losses']} | {s['p']:.3f} | {s['steps']:.1f} | {s['crit']:.1f} | {s['cost']:.3f} | "
                             f"{s['d_cost']:+.3f} | {s['per_solved']:.3f} | {s['time']:.0f} | {s['d_time']:+.0f} | {rev} |")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=60)
    ap.add_argument("--out", default="docs/results")
    ap.add_argument("--only", default="", help="comma-separated experiment name prefixes")
    a = ap.parse_args()
    if a.only:
        keep = [e for e in EXPERIMENTS if any(e.startswith(p) for p in a.only.split(","))]
        for e in list(EXPERIMENTS):
            if e not in keep:
                del EXPERIMENTS[e]
    seeds = list(range(a.seeds))
    jobs = [(exp, v, p, s) for exp, (_, _, vs) in EXPERIMENTS.items() for v, _ in vs for p in PROFILES for s in seeds]
    t0 = time.time()
    with Pool(max(1, (os.cpu_count() or 2))) as pool:
        rows = {(e, v, p, s): r for e, v, p, s, r in pool.imap_unordered(_job, jobs, chunksize=4)}
    summary = summarize(rows, seeds)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "planning.md").write_text(report(summary, seeds, time.time() - t0) + "\n")
    (out / "planning.json").write_text(json.dumps(
        {" | ".join(k): v for k, v in summary.items()}, indent=1, default=str))
    print(f"{len(jobs)} episodes in {time.time() - t0:.0f}s -> {out / 'planning.md'}")


if __name__ == "__main__":
    main()
