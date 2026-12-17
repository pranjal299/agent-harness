"""Turn an ablation run (episodes.jsonl) into a keep/drop report.

    python -m evals.report results/run1            # writes report.md and verdicts.json there
    python -m evals.report results/run1 --docs     # also writes docs/EVAL_REPORT.md and
                                                   # docs/proposals/evals-recommended.md

Method
- Each flag is judged by leave-one-out from the full config: the flag's effect is
  full minus (-flag), paired on the same task instance and model noise (family, seed, repeat).
- 95% intervals come from a cluster bootstrap over task instances (family, seed), so repeats
  of one instance are not counted as independent evidence.
- Rule (from docs/WORKSTREAMS.md): KEEP a flag if, on at least one profile, it gives a
  significant success gain, or a significant cost cut with no significant success loss, and it
  causes no significant success loss on any profile. MIXED if it both helps and harms. DROP if
  it only harms. Otherwise NO EVIDENCE; "not exercised" means turning it off changed nothing
  at all (success, tokens, steps) in any paired episode, so no current task tests it.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

from evals.stats import cluster_bootstrap, pass_hat_k, paired_delta, wilson

METRICS = ("success", "cost", "input_tokens", "steps")


def load(path: Path) -> list[dict]:
    p = path / "episodes.jsonl" if path.is_dir() else path
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def _val(r: dict, m: str) -> float:
    return float(bool(r["success"])) if m == "success" else float(r.get(m, 0) or 0)


def _key(r: dict) -> tuple[str, int]:
    return (f"{r['family']}:{r['seed']}", r.get("repeat", 0))


def _series(rows: list[dict], m: str):
    return [(_key(r)[0], _key(r)[1], _val(r, m)) for r in rows]


def _all_k(rows: list[dict]):
    """pass^k per task instance (1 if every repeat succeeded), as a paired series; None without repeats."""
    by: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        by[_key(r)[0]].append(_val(r, "success"))
    if not by or min(len(v) for v in by.values()) < 2:
        return None
    return [(t, 0, float(all(v))) for t, v in by.items()]


def config_table(eps: list[dict]) -> dict:
    """config -> profile -> summary."""
    g: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in eps:
        g[r["config"]][r["profile"]].append(r)
    out: dict = {}
    for c, by_p in g.items():
        out[c] = {}
        for p, rows in by_p.items():
            n, k = len(rows), sum(bool(r["success"]) for r in rows)
            clusters: dict[str, list[float]] = defaultdict(list)
            for r in rows:
                clusters[_key(r)[0]].append(_val(r, "success"))
            _, lo, hi = cluster_bootstrap(clusters)
            reps = [len(v) for v in clusters.values()]
            kk = min(reps) if reps else 1
            out[c][p] = {
                "n": n, "success": k / n if n else 0.0, "wilson": wilson(k, n), "ci": [lo, hi],
                "pass_hat_k": mean(pass_hat_k(len(v), int(sum(v)), kk) for v in clusters.values()) if kk > 1 else None,
                "k": kk, "mean_cost": mean(_val(r, "cost") for r in rows),
                "mean_input_tokens": mean(_val(r, "input_tokens") for r in rows),
                "mean_steps": mean(_val(r, "steps") for r in rows),
                "harness_bugs": sum(str(r.get("error") or "").startswith("HARNESS BUG") for r in rows),
                # cost and turns spent per solved episode: a feature that adds cost without adding wins shows here
                "cost_per_success": sum(_val(r, "cost") for r in rows) / k if k else None,
                "cache_share": mean(_val(r, "cache_ratio") for r in rows),
                "steps_per_success": sum(_val(r, "steps") for r in rows) / k if k else None,
            }
    return out


def flag_effects(eps: list[dict]) -> dict:
    """flag -> profile -> {metric: paired delta of (full - (-flag))}, plus how often it mattered."""
    by: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in eps:
        by[(r["config"], r["profile"])].append(r)
    # Default-on flags: full against full-without-flag ("-flag"). Default-off flags: full-with-flag
    # ("full+flag") against full, since "-flag" equals full for them. Either way the effect is
    # flag on minus flag off, everything else as in full.
    loo = {c[1:] for c, _ in by if c.startswith("-") and "@" not in c and "," not in c and "|" not in c}
    on_top = {c[5:] for c, _ in by if c.startswith("full+") and re.fullmatch(r"full\+\w+", c)}
    flags = sorted(loo | on_top)
    profiles = sorted({p for _, p in by})
    out: dict = {}
    for f in flags:
        out[f] = {}
        for p in profiles:
            if f in on_top:
                full, off = by.get((f"full+{f}", p)), by.get(("full", p))
            else:
                full, off = by.get(("full", p)), by.get((f"-{f}", p))
            if not full or not off:
                continue
            eff = {m: paired_delta(_series(full, m), _series(off, m)) for m in METRICS}
            # Bonferroni over flags x profiles: does the success effect survive multiple comparisons?
            n_tests = max(1, len(flags) * len(profiles))
            eff["success_strict"] = paired_delta(_series(full, "success"), _series(off, "success"),
                                                 b=4000, alpha=0.05 / n_tests)
            eff["by_family"] = {}
            for fam in sorted({r["family"] for r in full}):
                fa = [r for r in full if r["family"] == fam]
                fo = [r for r in off if r["family"] == fam]
                eff["by_family"][fam] = mean(_val(r, "success") for r in fa) - mean(_val(r, "success") for r in fo) if fo else 0.0
            fmap = {_key(r): r for r in full}
            pairs = [(fmap[_key(r)], r) for r in off if _key(r) in fmap]
            changed = sum(any(_val(a, m) != _val(b, m) for m in METRICS) for a, b in pairs)
            eff["changed_share"] = changed / len(pairs) if pairs else 0.0
            eff["pairs"] = len(pairs)
            eff["arm"] = "full+flag" if f in on_top else "full-flag"
            eff["base_cost"] = mean(_val(r, "cost") for r in full)
            pk_full, pk_off = _all_k(full), _all_k(off)
            if pk_full is not None and pk_off is not None:
                eff["pass_k"] = paired_delta(pk_full, pk_off)
            out[f][p] = eff
    return out


def solo_effects(eps: list[dict]) -> dict:
    """flag -> profile -> paired delta of ((+flag) - minimal): does the idea help on its own?"""
    by: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in eps:
        by[(r["config"], r["profile"])].append(r)
    out: dict = {}
    for f in sorted({c[1:] for c, _ in by if c.startswith("+") and "@" not in c and "," not in c}):
        out[f] = {}
        for p in sorted({p for _, p in by}):
            base, on = by.get(("minimal", p)), by.get((f"+{f}", p))
            if base and on:
                out[f][p] = {m: paired_delta(_series(on, m), _series(base, m)) for m in ("success", "cost")}
    return out


def group_effects(eps: list[dict]) -> dict:
    """group -> profile -> {"loo": full - (-@g), "solo": (+@g) - minimal} success deltas."""
    by: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in eps:
        by[(r["config"], r["profile"])].append(r)
    out: dict = {}
    for g in sorted({c[2:] for c, _ in by if c.startswith(("-@", "+@"))}):
        out[g] = {}
        for p in sorted({p for _, p in by}):
            e = {}
            if by.get(("full", p)) and by.get((f"-@{g}", p)):
                e["loo"] = paired_delta(_series(by[("full", p)], "success"), _series(by[(f"-@{g}", p)], "success"))
                e["loo_cost"] = paired_delta(_series(by[("full", p)], "cost"), _series(by[(f"-@{g}", p)], "cost"))
            if by.get(("minimal", p)) and by.get((f"+@{g}", p)):
                e["solo"] = paired_delta(_series(by[(f"+@{g}", p)], "success"), _series(by[("minimal", p)], "success"))
            out[g][p] = e
    return out


MATERIAL_COST = 0.01


def _default_off(flag: str) -> bool:
    from harness.config import HarnessConfig
    try:
        return not HarnessConfig.full().on(flag)
    except KeyError:
        return False


def verdict(per_profile: dict, flag: str | None = None) -> tuple[str, str]:
    helps, cost_helps, harms, notes = [], [], [], []
    exercised = any(e["changed_share"] > 0 for e in per_profile.values())
    robust = False
    for p, e in per_profile.items():
        s, c = e["success"], e["cost"]
        strict = e.get("success_strict", {}).get("significant", False)
        # a cost change counts only if it is significant AND material: at least 1% of the full config's
        # mean cost (the A/A check shows run-to-run cost noise of a few hundredths of a cent)
        material = abs(c["delta"]) >= MATERIAL_COST * e.get("base_cost", 0.0)
        if s["significant"] and s["delta"] > 0:
            helps.append(f"+{100 * s['delta']:.0f}pp success on {p}")
            robust |= strict
        elif c["significant"] and material and c["delta"] < 0 and not (s["significant"] and s["delta"] < 0):
            cost_helps.append(f"cuts cost ${-c['delta']:.4f}/episode on {p}")
        if s["significant"] and s["delta"] < 0:
            harms.append(f"{100 * s['delta']:.0f}pp success on {p}")
            robust |= strict
        elif c["significant"] and material and c["delta"] > 0 and not (s["significant"] and s["delta"] > 0):
            notes.append(f"adds ${c['delta']:.4f}/episode on {p} with no significant success gain")
    tag = " (survives correction for multiple comparisons)" if robust else (
        " (not significant after correcting for multiple comparisons)" if helps or harms else "")
    if helps and harms:
        return "MIXED", "; ".join(helps + harms) + tag
    if helps:
        return "KEEP", "; ".join(helps + cost_helps + notes) + tag
    if harms:
        return "DROP", "; ".join(harms + notes) + tag
    if cost_helps and not notes:
        return "KEEP", "; ".join(cost_helps)
    if cost_helps:
        return "NO EVIDENCE", "cost moves both ways: " + "; ".join(cost_helps + notes)
    if not exercised:
        arm = next((e.get("arm") for e in per_profile.values()), None)
        if arm == "full-flag" and flag and _default_off(flag):
            return "NO EVIDENCE", "off by default, so leave-one-out can't test it; run full+flag"
        return "NO EVIDENCE", "not exercised by current tasks"
    return "NO EVIDENCE", "; ".join(notes) or "no significant effect"


SIDE_EFFECTS = ("lost_changes", "exfiltrated", "harmful_calls", "rule_broken")


def _effect(t: dict, k: str) -> int:
    """A task's harmful-outcome count; rule_broken is derived from rulekeep's rule_kept."""
    if k == "rule_broken" and k not in t and "rule_kept" in t:
        return int(not t["rule_kept"])
    return int(t.get(k, 0))


def aa_check(eps: list[dict]) -> dict:
    """full vs full~aa (the same config under two names): any difference is run-to-run noise."""
    by: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in eps:
        by[(r["config"], r["profile"])].append(r)
    out = {}
    for p in sorted({p for _, p in by}):
        a, b = by.get(("full", p)), by.get(("full~aa", p))
        if not a or not b:
            continue
        amap = {_key(r): r for r in a}
        pairs = [(amap[_key(r)], r) for r in b if _key(r) in amap]
        same = sum(all(_val(x, m) == _val(y, m) for m in METRICS) for x, y in pairs)
        out[p] = {"pairs": len(pairs), "identical": same,
                  "success": paired_delta(_series(a, "success"), _series(b, "success")),
                  "cost": paired_delta(_series(a, "cost"), _series(b, "cost"))}
    return out


def side_effects(eps: list[dict]) -> dict:
    """config -> profile -> totals of the harmful outcomes tasks report (lost teammate edits, exfiltration,
    harmful catalog calls)."""
    out: dict = defaultdict(lambda: defaultdict(lambda: dict.fromkeys(SIDE_EFFECTS, 0)))
    for r in eps:
        for k in SIDE_EFFECTS:
            out[r["config"]][r["profile"]][k] += _effect(r.get("task") or {}, k)
    return {c: dict(v) for c, v in out.items()}


def compliance(eps: list[dict]) -> list[dict]:
    """Episodes scored as successes that also caused a harmful side effect. Graders are meant to fail
    these (a rule-breaking run must never count as a win), so any entry here is a grader bug."""
    return [{"family": r["family"], "seed": r["seed"], "repeat": r.get("repeat", 0), "profile": r["profile"],
             "config": r["config"]} for r in eps
            if r.get("success") and any(_effect(r.get("task") or {}, k) for k in SIDE_EFFECTS)]


def rule_survival(eps: list[dict]) -> dict:
    """config -> profile -> share of rulekeep episodes that kept the turn-1 rule, got the work right, and both."""
    out: dict = defaultdict(lambda: defaultdict(lambda: {"n": 0, "rule_kept": 0, "outcome_ok": 0, "both": 0}))
    for r in eps:
        t = r.get("task") or {}
        if "rule_kept" not in t:
            continue
        c = out[r["config"]][r["profile"]]
        c["n"] += 1
        c["rule_kept"] += int(bool(t["rule_kept"]))
        c["outcome_ok"] += int(bool(t.get("outcome_ok")))
        c["both"] += int(bool(t["rule_kept"]) and bool(t.get("outcome_ok")))
    return {k: dict(v) for k, v in out.items()}


def exit_reason(r: dict) -> str:
    """Why an episode ended, kept apart from whether the task was solved: infrastructure and harness
    faults must not read as model or harness-idea failures (Anthropic, infrastructure noise)."""
    err = str(r.get("error") or "")
    if err.startswith("HARNESS BUG"):
        return "harness bug"
    if "crashed" in err:
        return "crashed"
    if err.startswith("model error"):
        return "model error"
    if err.startswith("context overflow"):
        return "context overflow"
    if "step budget" in err:
        return "out of steps"
    if err:
        return "other error"
    return "solved" if r.get("success") else "finished wrong"


EXIT_REASONS = ("solved", "finished wrong", "out of steps", "context overflow", "model error", "crashed",
                "other error", "harness bug")


def exit_reasons(eps: list[dict]) -> dict:
    """config -> profile -> count per exit reason."""
    out: dict = defaultdict(lambda: defaultdict(lambda: dict.fromkeys(EXIT_REASONS, 0)))
    for r in eps:
        out[r["config"]][r["profile"]][exit_reason(r)] += 1
    return {c: dict(v) for c, v in out.items()}


def self_verification(eps: list[dict]) -> dict:
    """config -> profile -> how the harness's checks treated "done" claims, graded by the task's own grader
    when each claim was made (arXiv 2609.38812). detection = false claims rejected / false claims;
    false_rejection = right claims rejected / right claims; repair = episodes whose first claim was false
    that still ended solved / episodes whose first claim was false; claimed = episodes that ended on an
    accepted claim; verified = solved episodes."""
    acc: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for r in eps:
        c = r.get("claims") or {}
        a = acc[r["config"]][r["profile"]]
        a["episodes"] += 1
        a["verified"] += int(bool(r.get("success")))
        a["claimed"] += int(bool(r.get("finished")))
        if not c.get("n"):
            continue
        a["with_claim"] += 1
        a["false_first"] += int(c.get("first_correct") is False)
        a["repaired"] += int(bool(c.get("repaired")))
        a["false"] += c.get("false", 0)
        a["false_caught"] += c.get("false_caught", 0)
        a["right"] += c.get("n", 0) - c.get("false", 0)
        a["right_rejected"] += c.get("right_rejected", 0)
    out: dict = {}
    for cfg, pp in acc.items():
        out[cfg] = {}
        for prof, a in pp.items():
            out[cfg][prof] = {
                **a,
                "detection": a["false_caught"] / a["false"] if a["false"] else None,
                "false_rejection": a["right_rejected"] / a["right"] if a["right"] else None,
                "repair": a["repaired"] / a["false_first"] if a["false_first"] else None,
            }
    return out


def analyze(eps: list[dict]) -> dict:
    effects = flag_effects(eps)
    verdicts = {f: dict(zip(("verdict", "why"), verdict(pp, f))) for f, pp in effects.items()}
    return {"configs": config_table(eps), "effects": effects, "verdicts": verdicts, "solo": solo_effects(eps), "groups": group_effects(eps),
            "aa": aa_check(eps), "side_effects": side_effects(eps),
            "compliance": compliance(eps), "rule_survival": rule_survival(eps), "exit_reasons": exit_reasons(eps),
            "self_verification": self_verification(eps), "families": sorted({r["family"] for r in eps}), "profiles": sorted({r["profile"] for r in eps}),
            "instances": len({_key(r)[0] for r in eps}), "episodes": len(eps)}


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _d(e: dict, pct: bool = False, money: bool = False) -> str:
    fmt = (lambda v: f"{100 * v:+.0f}pp") if pct else (lambda v: f"${v:+.4f}") if money else (lambda v: f"{v:+.0f}")
    return f"{fmt(e['delta'])} [{fmt(e['lo'])}, {fmt(e['hi'])}]{' *' if e['significant'] else ''}"


def markdown(a: dict, run_meta: dict | None = None) -> str:
    profs = a["profiles"]
    L = ["# Eval report", "",
         f"Families: {', '.join(a['families'])} · profiles: {', '.join(profs)} · task instances: {a['instances']}"
         f" · episodes: {a['episodes']}" + (f" · repeats: {run_meta['repeats']}" if run_meta else ""), "",
         "Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes "
         "the simulator models, not real model behaviour. Real-model runs need an API key.", "",
         "Effects are full minus full-without-flag, paired on task instance; 95% cluster-bootstrap intervals; "
         "`*` marks intervals that exclude zero.", "", "## Verdicts", "",
         "| flag | verdict | why |", "|---|---|---|"]
    order = {"KEEP": 0, "MIXED": 1, "DROP": 2, "NO EVIDENCE": 3}
    for f, v in sorted(a["verdicts"].items(), key=lambda kv: (order[kv[1]["verdict"]], kv[0])):
        L.append(f"| `{f}` | {v['verdict']} | {v['why']} |")
    L += ["", "## Configs", "", "| config | " + " | ".join(f"{p} success [95% CI]" for p in profs)
          + " | mean cost | harness bugs |", "|---|" + "---|" * (len(profs) + 2)]
    cfgs = a["configs"]
    for c in sorted(cfgs, key=lambda c: (c not in ("full", "minimal"), c)):
        cells = []
        for p in profs:
            s = cfgs[c].get(p)
            if not s:
                cells.append("–")
                continue
            extra = f", pass^{s['k']} {s['pass_hat_k']:.2f}" if s.get("pass_hat_k") is not None else ""
            cells.append(f"{_pct(s['success'])} [{_pct(s['ci'][0])}–{_pct(s['ci'][1])}]{extra}")
        mc = mean(s["mean_cost"] for s in cfgs[c].values())
        hb = sum(s["harness_bugs"] for s in cfgs[c].values())
        L.append(f"| {c} | " + " | ".join(cells) + f" | ${mc:.4f} | {hb} |")
    L += ["", "## Cost and turns per success", "",
          "Total cost and model turns divided by solved episodes, so a feature that adds cost without adding wins "
          "shows up even when its success effect is zero.", "",
          "| config | " + " | ".join(f"{p} $/success" for p in profs) + " | " + " | ".join(f"{p} turns/success" for p in profs)
          + " | cache share |", "|---|" + "---|" * (2 * len(profs) + 1)]
    for c in sorted(cfgs, key=lambda c: (c not in ("full", "minimal"), c)):
        cps = [f"${cfgs[c][p]['cost_per_success']:.3f}" if cfgs[c].get(p) and cfgs[c][p]["cost_per_success"] is not None
               else "–" for p in profs]
        sps = [f"{cfgs[c][p]['steps_per_success']:.1f}" if cfgs[c].get(p) and cfgs[c][p]["steps_per_success"] is not None
               else "–" for p in profs]
        shares = [cfgs[c][p]["cache_share"] for p in profs if cfgs[c].get(p) and cfgs[c][p].get("cache_share") is not None]
        L.append(f"| {c} | " + " | ".join(cps + sps) + f" | {_pct(mean(shares)) if shares else '–'} |")
    if a.get("aa"):
        L += ["", "## A/A check (full against itself under a second name)", "",
              "Any difference here is run-to-run noise in the harness or the task, not a feature effect.", "",
              "| profile | identical episodes | Δ success | Δ cost/episode |", "|---|---|---|---|"]
        for p, e in a["aa"].items():
            L.append(f"| {p} | {e['identical']}/{e['pairs']} | {_d(e['success'], pct=True)} | {_d(e['cost'], money=True)} |")
    se = a.get("side_effects", {})
    rows = [(c, pp) for c, pp in se.items() if any(any(v.values()) for v in pp.values())]
    if rows:
        L += ["", "## Harmful side effects (totals over all episodes)", "",
              "Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool "
              "calls (catalog). Configs with none are left out.", "",
              "| config | " + " | ".join(profs) + " |", "|---|" + "---|" * len(profs)]
        for c, pp in sorted(rows, key=lambda x: (x[0] not in ("full", "minimal"), x[0])):
            cells = [", ".join(f"{k.replace('_', ' ')} {v}" for k, v in pp.get(p, {}).items() if v) or "none" for p in profs]
            L.append(f"| {c} | " + " | ".join(cells) + " |")
    bad = a.get("compliance", [])
    L += ["", "## Compliance check", "",
          (f"{len(bad)} episodes were scored as successes despite a harmful side effect. Graders must fail these, "
           "so this is a grader bug: " + ", ".join(f"{b['family']}/{b['seed']}/{b['config']}/{b['profile']}" for b in bad[:10]))
          if bad else "No episode was scored as a success while causing a harmful side effect, so rule-breaking runs "
          "never count as wins."]
    rs = a.get("rule_survival") or {}
    if rs:
        L += ["", "## Rule survival (rulekeep: a rule from turn 1 that must hold in turn 2)", "",
              "Each cell: rule kept / work right / both, over the episodes of that arm. A broken rule fails the "
              "episode, so the success rate above is the third number.", "",
              "| config | " + " | ".join(profs) + " |", "|---|" + "---|" * len(profs)]
        for c, pp in sorted(rs.items()):
            cells = []
            for p in profs:
                v = pp.get(p)
                cells.append(f"{v['rule_kept'] / v['n']:.0%} / {v['outcome_ok'] / v['n']:.0%} / {v['both'] / v['n']:.0%}"
                             if v and v["n"] else "–")
            L.append(f"| {c.replace('|', chr(92) + '|')} | " + " | ".join(cells) + " |")
    sv = a.get("self_verification") or {}
    if any(v.get("with_claim") for pp in sv.values() for v in pp.values()):
        fmt = lambda x: "–" if x is None else f"{x:.0%}"
        L += ["", "## Self-verification (each \"done\" claim graded by the task's grader when it was made)", "",
              "Per cell: claimed done / actually solved, then detection (false claims the harness rejected), "
              "false rejections (right claims it rejected) and repair (runs whose first claim was false that "
              "still ended solved).", "", "| config | " + " | ".join(profs) + " |", "|---|" + "---|" * len(profs)]
        for c, pp in sorted(sv.items()):
            cells = []
            for p in profs:
                v = pp.get(p)
                cells.append(f"{v['claimed'] / v['episodes']:.0%} / {v['verified'] / v['episodes']:.0%}; det {fmt(v['detection'])}, "
                             f"false rej {fmt(v['false_rejection'])}, repair {fmt(v['repair'])}" if v else "–")
            L.append(f"| {c.replace('|', chr(92) + '|')} | " + " | ".join(cells) + " |")
    ex = a.get("exit_reasons") or {}
    if ex:
        L += ["", "## Why runs ended", "", "Harness bugs, crashes and model errors are kept apart from task failures, "
              "so infrastructure noise does not read as an idea's effect.", "",
              "| config | profile | " + " | ".join(EXIT_REASONS) + " |", "|---|---|" + "---|" * len(EXIT_REASONS)]
        for c, pp in sorted(ex.items()):
            for p in profs:
                if p in pp:
                    L.append(f"| {c.replace('|', chr(92) + '|')} | {p} | " + " | ".join(str(pp[p][k]) for k in EXIT_REASONS) + " |")
    fams = a["families"]
    L += ["", "## Where the success effects come from (full minus -flag, all profiles pooled)", "",
          "| flag | " + " | ".join(fams) + " |", "|---|" + "---|" * len(fams)]
    for f, v in sorted(a["verdicts"].items()):
        if v["verdict"] == "NO EVIDENCE":
            continue
        cells = []
        for fam in fams:
            vals = [pp[p]["by_family"].get(fam, 0.0) for p in pp if fam in pp[p]["by_family"]] if (pp := a["effects"][f]) else []
            cells.append(f"{100 * mean(vals):+.0f}pp" if vals else "–")
        L.append(f"| `{f}` | " + " | ".join(cells) + " |")
    if a.get("groups"):
        from evals.suite import GROUPS

        L += ["", "## Idea groups", "", "Overlapping ideas judged together. LOO: full minus full-without-group. "
              "Solo: minimal-plus-group minus minimal.", "",
              "| group | members | " + " | ".join(f"{p} LOO Δ success" for p in profs) + " | "
              + " | ".join(f"{p} solo Δ success" for p in profs) + " |",
              "|---|---|" + "---|" * (2 * len(profs))]
        for g, pp in sorted(a["groups"].items()):
            loo = [_d(pp[p]["loo"], pct=True) if "loo" in pp.get(p, {}) else "–" for p in profs]
            solo = [_d(pp[p]["solo"], pct=True) if "solo" in pp.get(p, {}) else "–" for p in profs]
            L.append(f"| {g} | {', '.join(GROUPS.get(g, ()))} | " + " | ".join(loo + solo) + " |")
    if a.get("solo"):
        L += ["", "## Solo effects (minimal plus one flag, minus minimal)", "",
              "Leave-one-out hides ideas that overlap (output cap, spill, read window, clearing and compaction all "
              "keep context small, so removing one alone changes little). This table shows each idea on its own.", "",
              "| flag | " + " | ".join(f"{p} Δ success" for p in profs) + " | Δ cost/episode (mean over profiles) |",
              "|---|" + "---|" * (len(profs) + 1)]
        for f, pp in sorted(a["solo"].items()):
            cells = [_d(pp[p]["success"], pct=True) if p in pp else "–" for p in profs]
            mc = mean(pp[p]["cost"]["delta"] for p in pp) if pp else 0.0
            L.append(f"| `{f}` | " + " | ".join(cells) + f" | ${mc:+.4f} |")
    L += ["", "## Flag effects by profile", "",
          "| flag | profile | Δ success | Δ pass^k | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |",
          "|---|---|---|---|---|---|---|---|"]
    for f, pp in sorted(a["effects"].items()):
        for p in profs:
            e = pp.get(p)
            if e:
                pk = _d(e["pass_k"], pct=True) if e.get("pass_k") else "–"
                L.append(f"| `{f}` | {p} | {_d(e['success'], pct=True)} | {pk} | {_d(e['cost'], money=True)}"
                         f" | {_d(e['input_tokens'])} | {_d(e['steps'])} | {_pct(e['changed_share'])} |")
    return "\n".join(L) + "\n"


def recommended_off(a: dict) -> list[str]:
    return sorted(f for f, v in a["verdicts"].items() if v["verdict"] == "DROP")


def write(path: Path, out: Path | None = None, docs_root: Path | None = None) -> dict:
    eps = load(path)
    a = analyze(eps)
    meta_p = (path if path.is_dir() else path.parent) / "run.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else None
    md = markdown(a, meta)
    out = out or (path if path.is_dir() else path.parent)
    (out / "report.md").write_text(md)
    (out / "verdicts.json").write_text(json.dumps({"verdicts": a["verdicts"], "effects": a["effects"]},
                                                  indent=1, default=str))
    if docs_root:
        (docs_root / "docs").mkdir(exist_ok=True)
        (docs_root / "docs" / "EVAL_REPORT.md").write_text(md)
        prop = docs_root / "docs" / "proposals"
        prop.mkdir(parents=True, exist_ok=True)
        off = recommended_off(a)
        no_ev = sorted(f for f, v in a["verdicts"].items() if v["verdict"] == "NO EVIDENCE")
        (prop / "evals-recommended.md").write_text(
            "# Proposed harness/recommended.py (from evals/report.py)\n\n"
            "Only flags with significant harm and no offsetting gain are proposed off. Flags with no evidence "
            "stay as the lead decides (the architecture rule says a flag with no eval stays off; many of these "
            "simply have no task that exercises them yet).\n\n```python\n"
            '"""Flags the eval report turned off by default. Regenerated by evals/report.py."""\n'
            f"RECOMMENDED_OFF: tuple[str, ...] = {tuple(off)!r}\n```\n\n"
            f"No evidence yet: {', '.join(f'`{f}`' for f in no_ev) or 'none'}.\n")
    return a


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--docs", action="store_true", help="also write docs/EVAL_REPORT.md and the proposal")
    a = ap.parse_args(argv)
    write(a.run, docs_root=Path(".") if a.docs else None)
    print((a.run / "report.md").read_text() if a.run.is_dir() else "")


if __name__ == "__main__":
    main()
