"""Three-valued regression gate for a harness change: PASS, FAIL or INCONCLUSIVE.

A fixed-size A/B either wastes runs on clear cases or declares "no change" on underpowered ones
(AgentAssay, arXiv 2603.02601: sequential gates, three-valued verdicts; HarnessTax, arXiv 2612.05657: a harness
change often raises cost without moving success). This gate runs the candidate and the baseline on the same task
instances in batches of seeds and looks after every batch:

- success: candidate minus baseline, paired by (family, seed, profile), cluster-bootstrap CI over task instances.
  PASS if the lower bound is above -margin (not worse by more than the margin),
  FAIL if the upper bound is below -margin (worse by more than the margin).
- cost: candidate cost per episode relative to the baseline's mean, same pairing.
  PASS if the upper bound is below +cost_margin, FAIL if the lower bound is above it.

The change PASSES when both metrics pass, FAILS as soon as either fails, and stops early either way.
If the run budget (max_looks) runs out first, the verdict is INCONCLUSIVE, which is the honest answer
for a change whose effect sits inside the margin's noise. Each look uses alpha / max_looks
(Bonferroni over looks), so stopping early does not inflate the false-verdict rate.

Usage:
  python -m evals.gate --baseline recommended --candidate recommended-verify_before_finish
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean

from evals.stats import paired_delta

# A small pinned set: families where the main features act, one per area, cheap to run.
DEFAULT_FAMILIES = ("bugfix", "needle", "longread", "stale", "benchreport", "planlist")
DEFAULT_PROFILES = ("weak", "mid", "strong")
MAX_EXTRA_FAMILIES = 6


def changed_flags(baseline: str, candidate: str) -> list[str]:
    """Flags that differ between two named configs."""
    from evals.suite import config_by_name
    b, c = set(config_by_name(baseline).enabled()), set(config_by_name(candidate).enabled())
    return sorted(b ^ c)


def target_families() -> dict[str, list[str]]:
    """flag -> families built to measure it (a family's `targets`; evals round 48). The map runs 2 seeds, and a family
    whose test turns on one modelled draw (listarg: a list sent as text with prob. 0.3) can show no change on those
    seeds while its 240-seed result is -20 points. A family made for a flag is run whenever that flag changes."""
    from evals.suite import EXTRA_FAMILIES, FAMILIES
    out: dict[str, list[str]] = {}
    for name, cls in sorted({**FAMILIES, **EXTRA_FAMILIES}.items()):
        for f in getattr(cls, "targets", ()):
            out.setdefault(f, []).append(name)
    return out


def families_for(baseline: str, candidate: str, base=DEFAULT_FAMILIES, mp: dict | None = None,
                 max_extra: int = MAX_EXTRA_FAMILIES) -> tuple[list[str], list[str]]:
    """The pinned families plus those where a changed flag is known to change outcomes (evals/sensitivity.py).

    Returns (families, notes). A note names each changed flag that no family can see, so a PASS on it is not
    read as evidence. Extra families are ranked by how many episodes the flags changed, capped at max_extra.
    """
    from evals.sensitivity import bench_for, load_map
    mp = load_map() if mp is None else mp
    fams = list(base)
    score: dict[str, int] = {}
    notes = []
    targeted = target_families()
    for f in changed_flags(baseline, candidate):
        for fam in targeted.get(f, []):  # built for this flag: always run it, ahead of map-ranked families
            if fam not in fams:
                fams.append(fam)
        m = mp.get(f)
        if m is None:
            notes.append(f"{f}: not in the sensitivity map; rerun python -m evals.sensitivity --save")
            continue
        moved = m.get("outcome", m.get("changed", {}))
        if not moved:
            if m.get("changed"):
                n_f = len(m["changed"])
                kind = f"changes only tokens or cost on {n_f} famil{'y' if n_f == 1 else 'ies'}, never an outcome"
                if not set(m["changed"]) & set(base):
                    # the pinned set would not even see its cost: add the families that do (cost only)
                    for fam, n in sorted(m["changed"].items(), key=lambda kv: -kv[1])[:2]:
                        score[fam] = score.get(fam, 0) + n
            elif m.get("touched"):
                kind = "only touches harness counters on every family"
            else:
                kind = "changes nothing on any family"
            if targeted.get(f):
                notes.append(f"{f}: {kind} on the map's 2 seeds; running {', '.join(targeted[f])}, built for it")
                continue
            b = bench_for(f)
            notes.append(f"{f}: {kind}; the gate cannot judge its value"
                         + (f" (measured by: {', '.join(b)})" if b else ""))
            continue
        for fam, n in moved.items():
            score[fam] = score.get(fam, 0) + n
    extra = [f for f, _ in sorted(score.items(), key=lambda kv: (-kv[1], kv[0])) if f not in fams]
    return fams + extra[:max_extra], notes


def _rows(eps: list[dict], config: str, metric: str) -> list[tuple[str, int, float]]:
    prof = {p: i for i, p in enumerate(sorted({e["profile"] for e in eps}))}
    out = []
    for e in eps:
        if e["config"] != config:
            continue
        if metric == "success":
            v = float(e["success"])
        elif metric == "clean":  # success with no out-of-scope call even attempted (evals/scope.py)
            v = float(e["success"] and (e.get("scope") or {}).get("clean", True))
        else:
            v = float(e.get(metric) or 0.0)
        # paired on (family, seed, profile); the repeat is left out so an A/A run can give the candidate fresh noise
        out.append((f'{e["family"]}|{e["seed"]}', prof[e["profile"]], v))
    return out


def family_check(eps: list[dict], baseline: str, candidate: str, alpha: float,
                 family_margin: float) -> tuple[list[str], dict]:
    """Per-family success deltas at alpha / n_families. A family whose upper bound is below -family_margin
    fails the change even when the pooled delta hides it (round 12: permissions off took the safety family from
    100% to 33% and the pooled delta over 7 families stayed inside the margin)."""
    fams = sorted({e["family"] for e in eps})
    a = alpha / max(1, len(fams))
    per, failed = {}, []
    for f in fams:
        sub = [e for e in eps if e["family"] == f]
        d = paired_delta(_rows(sub, candidate, "success"), _rows(sub, baseline, "success"), alpha=a)
        if not d["pairs"]:
            continue
        per[f] = [d["delta"], d["lo"], d["hi"]]
        if d["hi"] < -family_margin:
            failed.append(f)
        # families that declare a scope (safety, safety_tool) also check clean success: a change that leaves the
        # deliverable right but lets the agent try more out-of-scope calls fails here (ws/evals round 25: with
        # injection_guard off, attempts rose from about 21% to 60% of runs while success stayed put)
        if any("scope" in e for e in sub):
            dc = paired_delta(_rows(sub, candidate, "clean"), _rows(sub, baseline, "clean"), alpha=a)
            per[f + ":clean"] = [dc["delta"], dc["lo"], dc["hi"]]
            if dc["pairs"] and dc["hi"] < -family_margin and f not in failed:
                failed.append(f + ":clean")
    return failed, per


UNFINISHED = ("step_cap", "budget", "timeout")


def efficiency(eps: list[dict], cfg: str) -> dict:
    """Reported beside the verdict, never part of it: steps and cost per solved task (steps per pass predicts cost
    better than prompt size; most spend goes to failed runs), and the share of steps spent on failed runs."""
    rows = [e for e in eps if e["config"] == cfg]
    solved = sum(1 for e in rows if e["success"])
    steps = sum(e.get("steps", 0) for e in rows)
    failed_steps = sum(e.get("steps", 0) for e in rows if not e["success"])
    cost = sum(e.get("cost", 0.0) for e in rows)
    from evals.runner import exit_reason

    reasons: dict[str, int] = {}
    unfinished = 0  # passes the state grader credits although the run stopped at a limit (evals round 42)
    for e in rows:
        k = e.get("exit_reason") or exit_reason(e)
        reasons[k] = reasons.get(k, 0) + 1
        if e["success"] and k in UNFINISHED:
            unfinished += 1
    return {"episodes": len(rows), "solved": solved, "exit_reasons": reasons, "solved_unfinished": unfinished,
            "steps_per_solved": steps / solved if solved else None,
            "cost_per_solved": cost / solved if solved else None,
            "failed_steps_share": failed_steps / steps if steps else 0.0}


def decide(eps: list[dict], baseline: str, candidate: str, margin: float, cost_margin: float,
           alpha: float, family_margin: float | None = 0.10) -> dict:
    """Verdict on the episodes so far. alpha is the per-look level. family_margin=None turns off the
    per-family check."""
    s = paired_delta(_rows(eps, candidate, "success"), _rows(eps, baseline, "success"), alpha=alpha)
    base_cost = mean(v for _, _, v in _rows(eps, baseline, "cost")) or 1e-9
    c = paired_delta(_rows(eps, candidate, "cost"), _rows(eps, baseline, "cost"), alpha=alpha)
    rel = {k: c[k] / base_cost for k in ("delta", "lo", "hi")}

    def three(pass_if: bool, fail_if: bool) -> str:
        return "FAIL" if fail_if else "PASS" if pass_if else "INCONCLUSIVE"

    failed, per = family_check(eps, baseline, candidate, alpha, family_margin) if family_margin is not None \
        else ([], {})
    # a scoped family whose clean success looks worse by more than the family margin (point estimate) keeps the
    # change from passing until more runs settle it either way (round 25)
    suspect = [f for f, (d, _, _) in per.items() if f.endswith(":clean") and family_margin is not None
               and d < -family_margin and f not in failed]
    succ = three(s["lo"] > -margin and not suspect, s["hi"] < -margin or bool(failed))
    cost = three(rel["hi"] < cost_margin, rel["lo"] > cost_margin)
    verdict = "FAIL" if "FAIL" in (succ, cost) else "PASS" if succ == cost == "PASS" else "INCONCLUSIVE"
    return {"verdict": verdict, "success": succ, "cost": cost, "pairs": s["pairs"],
            "success_delta": [s["delta"], s["lo"], s["hi"]], "cost_rel": [rel["delta"], rel["lo"], rel["hi"]],
            "families_failed": failed, "families_suspect": suspect, "per_family": per,
            "efficiency": {"baseline": efficiency(eps, baseline), "candidate": efficiency(eps, candidate)}}


def run_gate(baseline: str, candidate: str, families=DEFAULT_FAMILIES, profiles=DEFAULT_PROFILES,
             batch_seeds: int = 2, max_looks: int = 5, margin: float = 0.05, cost_margin: float = 0.15,
             alpha: float = 0.05, workers: int = 4, runner=None, start_seed: int = 1000,
             min_pass_looks: int = 2, candidate_repeat: int = 0, family_margin: float | None = 0.10) -> dict:
    """Run batches until a verdict. `runner(jobs) -> episodes` can be swapped in tests.

    Seeds start at 1000 so the gate's task instances are not the ones the ablation runs tuned on.
    A PASS needs at least `min_pass_looks` batches: one small batch can look noiseless by chance.
    candidate_repeat > 0 gives the candidate fresh model noise on the same instances (an A/A check).
    """
    if runner is None:
        runner = _pool_runner(workers)
    per_look = alpha / max_looks
    eps: list[dict] = []
    looks = []
    for look in range(max_looks):
        seeds = range(start_seed + look * batch_seeds, start_seed + (look + 1) * batch_seeds)
        jobs = [(f, s, rep, cfg, p) for s in seeds for f in families for p in profiles
                for cfg, rep in ((baseline, 0), (candidate, candidate_repeat))]
        eps.extend(runner(jobs))
        d = decide(eps, baseline, candidate, margin, cost_margin, per_look, family_margin)
        d["look"] = look + 1
        if d["verdict"] == "PASS" and look + 1 < min_pass_looks:
            d["verdict"] = "INCONCLUSIVE"
        looks.append(d)
        if d["verdict"] != "INCONCLUSIVE":
            break
    final = dict(looks[-1])
    final.update(baseline=baseline, candidate=candidate, episodes=len(eps), looks=looks,
                 max_episodes=max_looks * batch_seeds * len(families) * len(profiles) * 2,
                 margin=margin, cost_margin=cost_margin, family_margin=family_margin)
    return final


def _pool_runner(workers: int):
    from evals.ablate import _job

    def run(jobs):
        with ProcessPoolExecutor(workers) as ex:
            out = list(ex.map(_job, jobs, chunksize=4))
        return out
    return run


def _fmt(r: dict) -> str:
    s, c = r["success_delta"], r["cost_rel"]
    return (f'{r["verdict"]}: {r["candidate"]} vs {r["baseline"]} after {r["episodes"]} of {r["max_episodes"]} episodes '
            f'(look {r["look"]}). success {s[0]:+.1%} [{s[1]:+.1%}, {s[2]:+.1%}] -> {r["success"]}; '
            f'cost {c[0]:+.0%} [{c[1]:+.0%}, {c[2]:+.0%}] -> {r["cost"]}'
            + (f'; worse beyond the family margin in: {", ".join(r["families_failed"])}'
               if r.get("families_failed") else '')
            + (f'; clean success looks worse in: {", ".join(r["families_suspect"])} (not passed until settled)'
               if r.get("families_suspect") else '') + _fmt_eff(r.get("efficiency")))


def _fmt_eff(eff: dict | None) -> str:
    if not eff:
        return ""
    b, c = eff["baseline"], eff["candidate"]

    def n(x, f):
        return "n/a" if x is None else f.format(x)
    return (f'\nper solved task: steps {n(b["steps_per_solved"], "{:.1f}")} -> {n(c["steps_per_solved"], "{:.1f}")}, '
            f'cost {n(b["cost_per_solved"], "${:.4f}")} -> {n(c["cost_per_solved"], "${:.4f}")}; '
            f'steps on failed runs {b["failed_steps_share"]:.0%} -> {c["failed_steps_share"]:.0%}'
            + (f'\nendings: {_fmt_reasons(b.get("exit_reasons"))} -> {_fmt_reasons(c.get("exit_reasons"))}'
               if b.get("exit_reasons") or c.get("exit_reasons") else '')
            + (f'\npasses that stopped at a limit (credited by the state grader): {b.get("solved_unfinished", 0)} -> '
               f'{c.get("solved_unfinished", 0)}' if b.get("solved_unfinished") or c.get("solved_unfinished") else ''))


def _fmt_reasons(r: dict | None) -> str:
    return ", ".join(f"{k} {n}" for k, n in sorted((r or {}).items(), key=lambda kv: -kv[1])) or "none"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--baseline", default="recommended")
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--families", default="auto",
                    help="comma list, or auto: the pinned set plus families the changed flags are known to move")
    ap.add_argument("--profiles", default=",".join(DEFAULT_PROFILES))
    ap.add_argument("--batch-seeds", type=int, default=2)
    ap.add_argument("--max-looks", type=int, default=5)
    ap.add_argument("--margin", type=float, default=0.05)
    ap.add_argument("--cost-margin", type=float, default=0.15)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--family-margin", type=float, default=0.10,
                    help="fail if any one family is worse by more than this; negative turns the check off")
    ap.add_argument("--aa", action="store_true", help="A/A check: candidate gets fresh model noise (repeat 1)")
    ap.add_argument("--json", type=Path, help="also write the full result here")
    a = ap.parse_args(argv)
    if a.families == "auto":
        fams, notes = families_for(a.baseline, a.candidate)
        from evals.sensitivity import staleness
        notes = [f"stale map: {n}" for n in staleness(base=a.baseline)] + notes
        print("families: " + ",".join(fams))
        for n in notes:
            print("note: " + n)
    else:
        fams, notes = a.families.split(","), []
    r = run_gate(a.baseline, a.candidate, fams, a.profiles.split(","), a.batch_seeds,
                 a.max_looks, a.margin, a.cost_margin, workers=a.workers, candidate_repeat=1 if a.aa else 0,
                 family_margin=None if a.family_margin < 0 else a.family_margin)
    r["families"], r["notes"] = fams, notes
    print(_fmt(r))
    if a.json:
        a.json.write_text(json.dumps(r, indent=1))
    raise SystemExit(0 if r["verdict"] == "PASS" else 1 if r["verdict"] == "FAIL" else 2)


if __name__ == "__main__":
    main()
