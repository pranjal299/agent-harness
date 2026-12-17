"""Forced-compaction protocol: how well does each context setup survive one compaction mid-task?

Natural compaction fires only when a run happens to fill its window, so most episodes never test the
compactor and its effect drowns in runs that never compacted (CompAct-Bench, arXiv 2611.25673: compact at a
fixed fraction of the trajectory, resume with the remaining budget, bootstrap over tasks; late compaction hurt
search 52.9 to 34.6). This runner forces exactly one compaction at 25%, 50% or 75% of the steps that the same
config needed on the same instance without it, and reports per config and boundary:

- success after forced compaction, and the paired change against the unforced reference run;
- evidence retention: the share of task facts visible in context just before compaction that are still
  visible verbatim just after (arXiv 2612.22551: LLM summaries kept 0.25 of gold phrases, edge truncation 0.875);
- extra steps and cost against the reference.

The compaction is the config's own: summary (with notes, todos and recent files when those are on) or
discard-all with `context_reset`. Only families with `fact_patterns` and no simulated crash are used.

Usage: python -m evals.compaction_probe --out /tmp/cprobe [--seeds 6] [--workers 4]
"""
from __future__ import annotations

import argparse
import contextlib
import json
import re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean

# benchreport is left out: its scripted policy finds the baseline run only in visible history, so any
# compaction makes it re-run the benchmark and fail (a sim artifact, see docs/proposals/evals-round8-compaction-probe.md).
FAMILIES = ("longread", "needle", "rulekeep")
CONFIGS = ("recommended", "recommended+context_reset", "recommended-notes_memory",
           "recommended+compaction_rehydrate", "minimal")
PROFILES = ("weak", "mid", "strong")
FRACTIONS = (0.25, 0.5, 0.75)


def visible_facts(agent, patterns) -> set[str]:
    text = "\n".join(m.text() for m in agent.messages)
    return {f for p in patterns for f in re.findall(p, text)}


@contextlib.contextmanager
def forced_compaction(at_step: int, record: dict, patterns):
    """Patch Agent._manage_context so the first turn at or after `at_step` compacts once."""
    from harness import context
    from harness.agent import Agent

    orig = Agent._manage_context

    def manage(self):
        if at_step > 0 and not record.get("forced") and self.step >= at_step:
            record["forced"] = True
            before = visible_facts(self, patterns)
            context.compact(self)
            after = visible_facts(self, patterns)
            record["facts_before"] = len(before)
            record["facts_kept"] = len(before & after)
            record["forced_step"] = self.step
        return orig(self)

    Agent._manage_context = manage
    try:
        yield
    finally:
        Agent._manage_context = orig


def _job(args) -> dict:
    family, seed, profile, cfg_name, frac, ref_steps = args
    from evals.ablate import _import_packages

    _import_packages()
    from evals.runner import run_episode
    from evals.suite import FAMILIES as ALL, config_by_name

    cls = ALL[family]
    at = 0 if frac == 0 else max(2, round(frac * ref_steps))
    rec: dict = {}
    with forced_compaction(at, rec, cls.fact_patterns):
        r = run_episode(cls, seed, config_by_name(cfg_name), profile)
    out = {k: r[k] for k in ("family", "seed", "profile", "success", "steps", "cost", "error")}
    out.update(config=cfg_name, frac=frac, at_step=at, forced=bool(rec.get("forced")),
               facts_before=rec.get("facts_before", 0), facts_kept=rec.get("facts_kept", 0))
    return out


def run(out: Path, seeds: int = 6, workers: int = 4, families=FAMILIES, configs=CONFIGS, profiles=PROFILES,
        fractions=FRACTIONS, seed_start: int = 0) -> list[dict]:
    out.mkdir(parents=True, exist_ok=True)
    base = [(f, s, p, c, 0, 0) for f in families for s in range(seed_start, seed_start + seeds) for p in profiles for c in configs]
    with ProcessPoolExecutor(workers) as ex:
        refs = list(ex.map(_job, base, chunksize=4))
        ref_steps = {(r["family"], r["seed"], r["profile"], r["config"]): r["steps"] for r in refs}
        forced_jobs = [(f, s, p, c, fr, ref_steps[(f, s, p, c)]) for (f, s, p, c, _, _) in base for fr in fractions]
        forced = list(ex.map(_job, forced_jobs, chunksize=4))
    eps = refs + forced
    (out / "episodes.jsonl").write_text("".join(json.dumps(e) + "\n" for e in eps))
    return eps


def summarize(eps: list[dict]) -> list[dict]:
    from evals.stats import paired_delta

    prof = {p: i for i, p in enumerate(sorted({e["profile"] for e in eps}))}
    ref = {(e["family"], e["seed"], e["profile"], e["config"]): e for e in eps if e["frac"] == 0}
    rows = []
    for cfg in dict.fromkeys(e["config"] for e in eps):
        r0 = [e for e in ref.values() if e["config"] == cfg]
        rows.append({"config": cfg, "frac": 0, "n": len(r0), "success": mean(e["success"] for e in r0),
                     "delta": None, "retention": None, "forced_share": None, "extra_steps": 0.0, "extra_cost": 0.0})
        for frac in sorted({e["frac"] for e in eps if e["frac"] > 0}):
            es = [e for e in eps if e["config"] == cfg and e["frac"] == frac]
            pairs = [(ref[(e["family"], e["seed"], e["profile"], cfg)], e) for e in es]
            d = paired_delta([(f'{e["family"]}|{e["seed"]}', prof[e["profile"]], float(e["success"])) for _, e in pairs],
                             [(f'{b["family"]}|{b["seed"]}', prof[b["profile"]], float(b["success"])) for b, _ in pairs])
            fb = sum(e["facts_before"] for e in es)
            rows.append({
                "config": cfg, "frac": frac, "n": len(es), "success": mean(e["success"] for e in es),
                "delta": (d["delta"], d["lo"], d["hi"]),
                "retention": (sum(e["facts_kept"] for e in es) / fb) if fb else None,
                "forced_share": mean(e["forced"] for e in es),
                "extra_steps": mean(e["steps"] - b["steps"] for b, e in pairs),
                "extra_cost": mean(e["cost"] - b["cost"] for b, e in pairs),
            })
    return rows


def by_family(eps: list[dict], frac: float = 0.5) -> dict:
    """Success change at one boundary, per config and family (for the report's second table)."""
    ref = {(e["family"], e["seed"], e["profile"], e["config"]): e["success"] for e in eps if e["frac"] == 0}
    acc: dict = defaultdict(list)
    for e in eps:
        if e["frac"] == frac:
            acc[(e["config"], e["family"])].append(e["success"] - ref[(e["family"], e["seed"], e["profile"], e["config"])])
    return {k: mean(v) for k, v in acc.items()}


def markdown(eps: list[dict]) -> str:
    rows = summarize(eps)
    lines = ["| config | compacted at | success | change vs no forced compaction [95% CI] | facts kept | extra steps | extra cost |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        at = "never (reference)" if r["frac"] == 0 else f'{int(r["frac"] * 100)}% of steps'
        d = "" if r["delta"] is None else f'{r["delta"][0]:+.0%} [{r["delta"][1]:+.0%}, {r["delta"][2]:+.0%}]'
        ret = "" if r["retention"] is None else f'{r["retention"]:.0%}'
        lines.append(f'| {r["config"].replace("|", chr(92) + "|")} | {at} | {r["success"]:.0%} | {d} | {ret} | '
                     f'{r["extra_steps"]:+.1f} | ${r["extra_cost"]:+.3f} |')
    fams = sorted({e["family"] for e in eps})
    bf = by_family(eps)
    lines += ["", "Success change when compacted at 50%, per family:", "",
              "| config | " + " | ".join(fams) + " |", "|---|" + "---|" * len(fams)]
    for cfg in dict.fromkeys(e["config"] for e in eps):
        lines.append(f"| {cfg} | " + " | ".join(f'{bf.get((cfg, f), 0):+.0%}' for f in fams) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed-start", type=int, default=0, help="first seed, for held-out reruns")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--families", default=",".join(FAMILIES))
    ap.add_argument("--profiles", default=",".join(PROFILES))
    a = ap.parse_args(argv)
    eps = run(a.out, a.seeds, a.workers, a.families.split(","), a.configs.split(","), a.profiles.split(","),
              seed_start=a.seed_start)
    md = markdown(eps)
    (a.out / "report.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
