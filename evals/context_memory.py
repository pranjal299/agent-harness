"""Cross-session memory eval: runs the orgrelease series (4 sessions, a new repo each time, one
memory folder shared by the series) under several configs and reports per-session results.

    PYTHONPATH=. python3 -m evals.context_memory --seeds 40 [--json out.json]

Configs:
  full                 default config (memory_folder off; notes stay in each workspace)
  +memory_folder       memory folder shared across the series, index in the system prompt
  +memory_folder,noindex   same, but the model has to list the folder itself
  +memory_folder,-notes_memory   memory folder without workspace notes
  +memory_folder,+memory_journal the harness also records commands that worked in journal.md
  +memory_folder,+memory_consolidate  after each session one offline model call rewrites lessons.md
Paired by seed: each series uses the same repos, channels and draws under every config.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import statistics
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from evals.runner import run_episode
from harness.config import HarnessConfig, recommended
from evals.tasks.orgrelease import N_SESSIONS, OrgReleaseTask
from evals.tasks import promisekeep

# --family promise runs the promise series (evals/tasks/promisekeep.py, 3 sessions, one repository) instead.
FAMILIES = {"orgrelease": (OrgReleaseTask, N_SESSIONS), "promise": (promisekeep.PromiseKeepTask, promisekeep.N_SESSIONS)}
FAMILY = "orgrelease"

PROFILES = ("weak", "mid", "strong")
CONFIGS = {
    "full": ("full", {}),
    "+memory_folder": ("+memory_folder", {}),
    "+memory_folder,noindex": ("+memory_folder", {"context.memory_index": False}),
    "+memory_folder,-notes_memory": ("+memory_folder,-notes_memory", {}),
    "+memory_folder,+memory_journal": ("+memory_folder,+memory_journal", {}),
    "+memory_folder,+memory_consolidate": ("+memory_folder,+memory_consolidate", {}),
    "+memory_folder,+memory_consolidate,lean": ("+memory_folder,+memory_consolidate",
                                                {"context.consolidate_result_chars": 120, "context.consolidate_input_tokens": 1500}),
    "+memory_folder,+memory_journal,noindex": ("+memory_folder,+memory_journal", {"context.memory_index": False}),
    "+memory_folder,rule_carry": ("+memory_folder", {"context.rule_carry": True}),
    "+memory_folder,rule_carry,-rule_guard": ("+memory_folder,-rule_guard", {"context.rule_carry": True}),
}


def _config(name: str, family: str = "orgrelease"):
    base, extra = CONFIGS[name]
    # The promise series measures rule_guard's carry, so it starts from the preset (where rule_guard is on).
    cfg = recommended() if family == "promise" else HarnessConfig.full()
    for part in base.split(","):
        if part.startswith("+"):
            cfg = cfg.with_(part[1:])
        elif part.startswith("-"):
            cfg = cfg.without(part[1:])
    return cfg, extra


def run_series(job):
    name, profile, seed = job[:3]
    family = job[3] if len(job) > 3 else FAMILY
    task_cls, n_sessions = FAMILIES[family]
    cfg, extra = _config(name, family)
    mem = tempfile.mkdtemp(prefix="ev-mem-")
    try:
        cfg = replace(cfg, extra={**cfg.extra, **extra, "context.memory_dir": mem})
        out = []
        for k in range(1, n_sessions + 1):
            r = run_episode(task_cls.for_session(k), seed, cfg, profile)
            out.append({"session": k, "success": r["success"], "steps": r["steps"], "cost": r["cost"],
                        "rule_kept": r.get("task", {}).get("rule_kept", 1.0),
                        "carry_held": r["stats"].get("rule_carry_held", 0),
                        "input_tokens": r["input_tokens"], "error": r["error"] if not r["success"] else "",
                        "mem_reads": r["stats"].get("memory_reads", 0), "mem_writes": r["stats"].get("memory_writes", 0)})
        return name, profile, seed, out
    finally:
        shutil.rmtree(mem, ignore_errors=True)


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - a) / d, (c + a) / d)


def paired_boot(xs, ys, n=2000, seed=0):
    r = random.Random(seed)
    diffs = [x - y for x, y in zip(xs, ys)]
    means = sorted(statistics.fmean(r.choice(diffs) for _ in diffs) for _ in range(n))
    return statistics.fmean(diffs), means[int(0.025 * n)], means[int(0.975 * n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--profiles", default=",".join(PROFILES))
    ap.add_argument("--configs", default=";".join(CONFIGS), help="names separated by ';'")
    ap.add_argument("--json")
    ap.add_argument("--family", default="orgrelease", choices=sorted(FAMILIES))
    ap.add_argument("--seed-start", type=int, default=0)
    a = ap.parse_args()
    n_sess = FAMILIES[a.family][1]
    names = a.configs.split(";") if ";" in a.configs else [c for c in CONFIGS if c in a.configs.split(",")] or list(CONFIGS)
    jobs = [(n, p, s) for n in names for p in a.profiles.split(",") for s in range(a.seed_start, a.seed_start + a.seeds)]
    jobs = [j + (a.family,) for j in jobs]
    res: dict = {}
    with ProcessPoolExecutor() as ex:
        for name, prof, seed, out in ex.map(run_series, jobs, chunksize=2):
            res.setdefault(prof, {}).setdefault(name, {})[seed] = out
    for prof in a.profiles.split(","):
        print(f"\n== {prof}  (success % per session 1-4; mean steps; cost vs full, paired)")
        base = res[prof].get("full")
        for name in names:
            series = res[prof][name]
            seeds = sorted(series)
            cells = []
            for k in range(n_sess):
                wins = sum(series[s][k]["success"] for s in seeds)
                cells.append(f"s{k + 1} {100 * wins / len(seeds):3.0f}%/{statistics.fmean(series[s][k]['steps'] for s in seeds):4.1f}st")
            tot = sum(sum(x["success"] for x in series[s]) for s in seeds)
            lo, hi = wilson(tot, len(seeds) * n_sess)
            cost = [sum(x["cost"] for x in series[s]) for s in seeds]
            extra = ""
            if base and name != "full":
                bcost = [sum(x["cost"] for x in base[s]) for s in seeds]
                m, l, h = paired_boot([c / b - 1 for c, b in zip(cost, bcost)], [0] * len(seeds))
                bw = [sum(x["success"] for x in base[s]) / n_sess for s in seeds]
                w = [sum(x["success"] for x in series[s]) / n_sess for s in seeds]
                dm, dl, dh = paired_boot(w, bw)
                extra = f"  dSucc {100 * dm:+.1f} [{100 * dl:+.1f},{100 * dh:+.1f}]  dCost {100 * m:+.0f}% [{100 * l:+.0f},{100 * h:+.0f}]"
            kept = sum(x["rule_kept"] for s in seeds for x in series[s]) / (len(seeds) * n_sess)
            held = sum(x["carry_held"] for s in seeds for x in series[s])
            extra += f"  rule_kept {100 * kept:.0f}% carry_held {held}"
            print(f"  {name:32s} " + "  ".join(cells) + f"  all {100 * tot / (len(seeds) * n_sess):3.0f}% [{100 * lo:.0f},{100 * hi:.0f}]{extra}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(res, f)


if __name__ == "__main__":
    main()
