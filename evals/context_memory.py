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
from harness.config import HarnessConfig
from evals.tasks.orgrelease import N_SESSIONS, OrgReleaseTask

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
}


def _config(name: str):
    base, extra = CONFIGS[name]
    cfg = HarnessConfig.full()
    for part in base.split(","):
        if part.startswith("+"):
            cfg = cfg.with_(part[1:])
        elif part.startswith("-"):
            cfg = cfg.without(part[1:])
    return cfg, extra


def run_series(job):
    name, profile, seed = job
    cfg, extra = _config(name)
    mem = tempfile.mkdtemp(prefix="ev-mem-")
    try:
        cfg = replace(cfg, extra={**cfg.extra, **extra, "context.memory_dir": mem})
        out = []
        for k in range(1, N_SESSIONS + 1):
            r = run_episode(OrgReleaseTask.for_session(k), seed, cfg, profile)
            out.append({"session": k, "success": r["success"], "steps": r["steps"], "cost": r["cost"],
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
    a = ap.parse_args()
    names = a.configs.split(";") if ";" in a.configs else [c for c in CONFIGS if c in a.configs.split(",")] or list(CONFIGS)
    jobs = [(n, p, s) for n in names for p in a.profiles.split(",") for s in range(a.seeds)]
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
            for k in range(N_SESSIONS):
                wins = sum(series[s][k]["success"] for s in seeds)
                cells.append(f"s{k + 1} {100 * wins / len(seeds):3.0f}%/{statistics.fmean(series[s][k]['steps'] for s in seeds):4.1f}st")
            tot = sum(sum(x["success"] for x in series[s]) for s in seeds)
            lo, hi = wilson(tot, len(seeds) * N_SESSIONS)
            cost = [sum(x["cost"] for x in series[s]) for s in seeds]
            extra = ""
            if base and name != "full":
                bcost = [sum(x["cost"] for x in base[s]) for s in seeds]
                m, l, h = paired_boot([c / b - 1 for c, b in zip(cost, bcost)], [0] * len(seeds))
                bw = [sum(x["success"] for x in base[s]) / N_SESSIONS for s in seeds]
                w = [sum(x["success"] for x in series[s]) / N_SESSIONS for s in seeds]
                dm, dl, dh = paired_boot(w, bw)
                extra = f"  dSucc {100 * dm:+.1f} [{100 * dl:+.1f},{100 * dh:+.1f}]  dCost {100 * m:+.0f}% [{100 * l:+.0f},{100 * h:+.0f}]"
            print(f"  {name:32s} " + "  ".join(cells) + f"  all {100 * tot / (len(seeds) * N_SESSIONS):3.0f}% [{100 * lo:.0f},{100 * hi:.0f}]{extra}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(res, f)


if __name__ == "__main__":
    main()
