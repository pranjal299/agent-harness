"""Ablation of the context flags on the longread family (ws/context's own driver until the
suite's ablation driver lands; it uses the same runner and configs).

    python -m evals.context_ablation --seeds 30 --json /tmp/ctx.json

Each config is compared with "full" on the same seeds (paired): success difference with a
paired bootstrap 95% interval, and mean cost / steps / cache-hit ratio / peak context.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from harness.config import HarnessConfig
from evals.runner import run_episode
from evals.tasks.longread import LongReadTask

CONTEXT_FLAGS = ["clear_old_tool_results", "compaction", "clear_before_compact", "compaction_rehydrate",
                 "notes_memory", "spill_to_file", "tool_output_cap", "cache_friendly"]


def configs() -> dict[str, HarnessConfig]:
    full = HarnessConfig.full()
    out = {"full": full}
    for f in CONTEXT_FLAGS:
        out[f"-{f}"] = full.without(f)
    out["-clear_old_tool_results,-compaction"] = full.without("clear_old_tool_results", "compaction")
    out["-notes_memory,-clear_before_compact"] = full.without("notes_memory", "clear_before_compact")
    out["-notes_memory,-clear_old_tool_results"] = full.without("notes_memory", "clear_old_tool_results")
    # Clearing trigger at the API default (100k): on a 64k window compaction fires first, which is
    # the regime where clear_before_compact and compaction_rehydrate matter.
    late = replace(full, clear_trigger_tokens=100_000)
    out["clear@100k"] = late
    out["clear@100k,-clear_before_compact"] = late.without("clear_before_compact")
    out["clear@100k,-compaction_rehydrate"] = late.without("compaction_rehydrate")
    out["clear@100k,-clear_before_compact,-compaction_rehydrate"] = late.without("clear_before_compact", "compaction_rehydrate")
    out["clear@100k,-notes_memory"] = late.without("notes_memory")
    out["context_off"] = full.without(*CONTEXT_FLAGS)
    # Round 3: typed-episode eviction (clear exploration results once an action has used them).
    out["+episode_eviction"] = full.with_("episode_eviction")
    out["+episode_eviction,-clear_old_tool_results"] = full.with_("episode_eviction").without("clear_old_tool_results")
    out["+episode_eviction,-notes_memory"] = full.with_("episode_eviction").without("notes_memory")
    # Round 4: archive cleared output of tools that cannot simply be re-run.
    out["+archive_cleared"] = full.with_("archive_cleared")
    out["-notes_memory"] = full.without("notes_memory")
    out["+archive_cleared,-notes_memory"] = full.with_("archive_cleared").without("notes_memory")
    out["+archive_cleared,+episode_eviction"] = full.with_("archive_cleared", "episode_eviction")
    out["+episode_eviction@8k"] = replace(full.with_("episode_eviction"),
                                          extra={**full.extra, "context.episode_trigger_tokens": 8_000})
    # Round 5: batched clearing (only rewrite old messages when that frees enough tokens).
    ev = full.with_("episode_eviction")
    out["+episode_eviction,+batched_clearing"] = ev.with_("batched_clearing")
    for k in (2_000, 8_000):
        out[f"+episode_eviction,+batched_clearing@{k // 1000}k"] = replace(
            ev.with_("batched_clearing"), extra={**full.extra, "context.clear_at_least": k})
    out["+batched_clearing"] = full.with_("batched_clearing")
    # Round 8: discard-all reset instead of a model summary, where compaction fires (late clearing).
    for base_name, base in (("clear@100k", late), ("clear@100k,-clear_before_compact", late.without("clear_before_compact")),
                            ("clear@100k,-notes_memory", late.without("notes_memory"))):
        out[f"{base_name},+context_reset"] = base.with_("context_reset")
        out[f"{base_name},+context_reset,nolog"] = replace(base.with_("context_reset"),
                                                         extra={**base.extra, "context.reset_log": False})
    # Round 9: where to put the clearing trigger, alone and with episode eviction.
    for t in (50_000, 70_000, 100_000):
        at = replace(full, clear_trigger_tokens=t)
        out.setdefault(f"clear@{t // 1000}k", at)
        out[f"+episode_eviction,clear@{t // 1000}k"] = at.with_("episode_eviction")
        out[f"+episode_eviction@24k,clear@{t // 1000}k"] = replace(
            at.with_("episode_eviction"), extra={**full.extra, "context.episode_trigger_tokens": 24_000})
    use = {**full.extra, "context.evict_requires_use": True}
    plain = {**full.extra, "context.evict_requires_use": False}
    out["+episode_eviction,use"] = replace(full.with_("episode_eviction"), extra=use)
    out["+episode_eviction,use,clear@50k"] = replace(replace(full, clear_trigger_tokens=50_000).with_("episode_eviction"), extra=use)
    # round 9: evict_requires_use is the default now; these keep the plain rule measurable
    out["+episode_eviction,plain"] = replace(full.with_("episode_eviction"), extra=plain)
    nonotes = full.without("notes_memory")
    out["-notes_memory"] = nonotes
    out["-notes_memory,+episode_eviction,use"] = replace(nonotes.with_("episode_eviction"), extra={**nonotes.extra, "context.evict_requires_use": True})
    out["-notes_memory,+episode_eviction,plain"] = replace(nonotes.with_("episode_eviction"), extra={**nonotes.extra, "context.evict_requires_use": False})
    # round 10: the boilerplate filter (evict_common_min) on and off
    out["+episode_eviction,use,nocommon"] = replace(full.with_("episode_eviction"), extra={**use, "context.evict_common_min": 0})
    # Round 25: rule_compaction (no model call) where compaction fires on its own: the preset with
    # clearing moved to 100k, so a weak 64k window compacts.
    from harness.config import recommended
    rec_late = replace(recommended(), clear_trigger_tokens=100_000)
    out["rec,clear@100k"] = rec_late
    out["rec,clear@100k,+rule_compaction"] = rec_late.with_("rule_compaction")
    out["rec,clear@100k,+compaction_read_ledger"] = rec_late.with_("compaction_read_ledger")
    # The preset rarely gets near its trigger on longread; a low trigger makes compaction fire on its own.
    rec_low = replace(recommended(), compaction_trigger=0.15)
    out["rec,trigger.15"] = rec_low
    out["rec,trigger.15,+rule_compaction"] = rec_low.with_("rule_compaction")
    rk = rec_low.with_("rule_compaction")
    out["rec,trigger.15,+rule_compaction,keep_unused"] = replace(rk, extra={**rk.extra, "context.rule_keep_unused_chars": 8_000})
    out["rec,trigger.15,+compaction_read_ledger"] = rec_low.with_("compaction_read_ledger")
    out["rec,trigger.15,+observational_memory"] = rec_low.with_("observational_memory")
    out["rec,trigger.15,-compaction_read_ledger"] = rec_low.without("compaction_read_ledger")
    out["rec,trigger.15,+rule_compaction,-compaction_read_ledger"] = rec_low.with_("rule_compaction").without("compaction_read_ledger")
    return out


def task_family(name: str):
    """longread and bugfix from this branch; needle straight from the ws/evals branch (read-only)."""
    if name == "longread":
        return LongReadTask
    if name == "benchreport":
        from evals.tasks.benchreport import BenchReportTask
        return BenchReportTask
    if name == "benchreport_bp":
        from evals.tasks.benchreport import BenchReportBoilerplateTask
        return BenchReportBoilerplateTask
    if name == "bugfix":
        from evals.tasks.bugfix import BugfixTask
        return BugfixTask
    if name == "needle":
        import importlib.util, subprocess, tempfile
        src = subprocess.run(["git", "show", "ws/evals:evals/tasks/needle.py"], capture_output=True, text=True,
                             check=True, cwd=os.path.dirname(os.path.abspath(__file__))).stdout
        path = os.path.join(tempfile.gettempdir(), f"ws_evals_needle_{os.getpid()}.py")
        with open(path, "w") as f:
            f.write(src)
        spec = importlib.util.spec_from_file_location("ws_evals_needle", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.NeedleTask
    raise KeyError(name)


FAMILY = os.environ.get("CTX_FAMILY", "longread")


def _job(args):
    name, cfg, prof, seed = args
    cls = task_family(FAMILY)
    r = run_episode(cls, seed, cfg, prof)
    parts = getattr(cls, "PARTS", {}).get(f"{cls.family}-{seed}", {})
    return name, prof, seed, {k: r[k] for k in ("success", "cost", "steps", "cache_ratio", "error")} | {
        "parts": parts,
        "peak": r["stats"].get("peak_context", 0), "compactions": r["stats"].get("compactions", 0),
        "clears": r["stats"].get("clears", 0)}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(100 * (c - h), 1), round(100 * (c + h), 1))


def paired_boot(a, b, iters=2000, seed=0):
    """95% interval of mean(b - a) over paired samples."""
    r = random.Random(seed)
    diffs = [y - x for x, y in zip(a, b)]
    n = len(diffs)
    means = sorted(sum(diffs[r.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return (means[int(0.025 * iters)], means[int(0.975 * iters)])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--seed-start", type=int, default=0, help="first seed, for held-out reruns")
    ap.add_argument("--profiles", nargs="*", default=["weak", "mid", "strong"])
    ap.add_argument("--configs", help="config names separated by ';' (use --configs=... when a name starts with -)")
    ap.add_argument("--json")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args(argv)
    cfgs = configs()
    names = a.configs.split(";") if a.configs else list(cfgs)
    if "full" not in names:
        names = ["full"] + names
    jobs = [(n, cfgs[n], p, s) for n in names for p in a.profiles for s in range(a.seed_start, a.seed_start + a.seeds)]
    with ProcessPoolExecutor(a.workers) as ex:
        results = list(ex.map(_job, jobs, chunksize=4))
    by = {}
    for name, prof, seed, r in results:
        by.setdefault((name, prof), {})[seed] = r
    rows = []
    for prof in a.profiles:
        base = by[("full", prof)]
        seeds = sorted(base)
        for name in names:
            cur = by[(name, prof)]
            succ = [int(cur[s]["success"]) for s in seeds]
            bsucc = [int(base[s]["success"]) for s in seeds]
            cost = [cur[s]["cost"] for s in seeds]
            bcost = [base[s]["cost"] for s in seeds]
            lo, hi = paired_boot(bsucc, succ)
            clo, chi = paired_boot(bcost, cost)
            mean_b = sum(bcost) / len(bcost)
            rows.append({
                "profile": prof, "config": name, "success": round(100 * sum(succ) / len(succ), 1),
                "ci": wilson(sum(succ), len(succ)),
                "d_success": f"{100 * (sum(succ) - sum(bsucc)) / len(seeds):+.0f} [{100 * lo:+.0f},{100 * hi:+.0f}]",
                "cost": round(sum(cost) / len(cost), 3),
                "d_cost%": f"{100 * (sum(cost) / len(cost) - mean_b) / mean_b:+.0f} [{100 * clo / mean_b:+.0f},{100 * chi / mean_b:+.0f}]",
                # HarnessTax: cost per solved task beside the pass rate ("-" when nothing was solved)
                "$/solved": round(sum(cost) / sum(succ), 3) if sum(succ) else "-",
                "steps": round(sum(cur[s]["steps"] for s in seeds) / len(seeds), 1),
                "cache": round(sum(cur[s]["cache_ratio"] for s in seeds) / len(seeds), 2),
                "peak": round(sum(cur[s]["peak"] for s in seeds) / len(seeds)),
                "compact": round(sum(cur[s]["compactions"] for s in seeds) / len(seeds), 2),
                "baseline_ok": (round(100 * sum(bool(cur[s]["parts"].get("baseline")) for s in seeds) / len(seeds))
                                if any(cur[s].get("parts") for s in seeds) else "-"),
                "errors": sum(1 for s in seeds if cur[s]["error"] and cur[s]["error"].startswith(("context", "HARNESS"))),
            })
    cols = ["profile", "config", "success", "d_success", "cost", "d_cost%", "$/solved", "steps", "cache", "peak", "compact", "baseline_ok", "errors"]
    w = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols}
    print(" | ".join(c.ljust(w[c]) for c in cols))
    for r in rows:
        print(" | ".join(str(r[c]).ljust(w[c]) for c in cols))
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"rows": rows, "raw": [[n, p, s, r] for n, p, s, r in results]}, f, indent=1)


if __name__ == "__main__":
    main()
