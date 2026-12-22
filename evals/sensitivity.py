"""Flag sensitivity map: which task families can see each harness flag at all.

The gate (evals/gate.py) runs a small pinned set of families. A change to a flag that none of them exercise
passes with "no change" whatever it does, which the lead has noted four rounds running for the tool flags.
This module measures, for every flag, whether flipping it from a base preset changes anything in each family.

The simulated model is deterministic per (family, seed, profile, repeat), so the test is exact, not
statistical: run the base config and the flipped config on the same instances and compare episodes.

- changed: the model's view or the outcome differs. Split in two:
  - outcome: success, finish or step count differs. Only these families tell a gate anything about success.
  - tokens: only tokens or cost differ (a schema or a prompt line got longer). Any family shows that, and the
    gate's pinned set already measures cost, so these do not pull extra families into the gate.
- touched: only the harness's own counters differ (episode stats), so the feature ran but the model saw the
  same thing. A gate cannot measure it; its value lies outside the simulator (crash resume, safety on real
  injections, wall clock).
- blind: neither, on every family. The suite cannot see the flag at all.

A flag that is on in the base is flipped off ("-flag"); a flag that is off is flipped on ("+flag").

    python -m evals.sensitivity --seeds 2 --out evals/results/sensitivity

writes episodes.jsonl (resumable), map.json and map.md under --out, and with --save also
evals/data/flag_sensitivity.json (+ .md), the tracked copy that gate.families_for() reads.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

MAP_PATH = Path(__file__).parent / "data" / "flag_sensitivity.json"  # tracked; results/ is git-ignored
OUTCOME_KEYS = ("success", "finished", "steps")
TOKEN_KEYS = ("input_tokens", "output_tokens", "cache_read")
# eval-side probes that measure flags the natural suite cannot (forced compaction, cross-session memory, caching)
EVAL_PROBES = ("compaction_probe.py", "context_memory.py", "cache_breaks.py", "thinking_binding.py")


def _num_stats(ep: dict) -> dict:
    out = {}
    for k, v in (ep.get("stats") or {}).items():
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        if k.endswith(("_s", "_ms")) or "latency" in k or "wall" in k or "time" in k:
            continue  # timings are not behaviour
        out[k] = round(float(v), 6)
    return out


def outcome(ep: dict) -> tuple:
    return tuple(ep.get(k) for k in OUTCOME_KEYS)


def tokens(ep: dict) -> tuple:
    return tuple(ep.get(k) for k in TOKEN_KEYS) + (round(float(ep.get("cost") or 0.0), 6),)


def compare(base: dict, other: dict) -> str:
    """'outcome', 'tokens', 'touched' or 'same' for two episodes on one instance."""
    if outcome(base) != outcome(other):
        return "outcome"
    if tokens(base) != tokens(other):
        return "tokens"
    if _num_stats(base) != _num_stats(other):
        return "touched"
    return "same"


def flips(base_name: str = "recommended", flags: list[str] | None = None) -> list[str]:
    """Config names that flip each flag from the base."""
    import harness.agent  # noqa: F401  (registers workstream flags)
    try:
        import harness.safety  # noqa: F401
    except ImportError:
        pass
    from harness.config import all_flags
    from evals.suite import config_by_name

    base = config_by_name(base_name)
    out = []
    for f in flags or all_flags():
        out.append(f"{base_name}-{f}" if base.on(f) else f"{base_name}+{f}")
    return out


def flag_of(cfg: str, base_name: str) -> str:
    return re.sub(rf"^{re.escape(base_name)}[+-]", "", cfg)


def build_map(eps: list[dict], base_name: str = "recommended") -> dict:
    """{flag: {"direction": "-"/"+", "outcome": {fam: n}, "tokens": {fam: n}, "changed": {fam: n},
    "touched": {fam: n}, "success": {fam: delta}, "cost": {fam: rel}, "n": {fam: pairs}}} from episodes of the
    base and flipped configs. changed = outcome + tokens episodes per family."""
    idx = {}
    for e in eps:
        idx[(e["config"], e["family"], e["seed"], e["profile"], e.get("repeat", 0))] = e
    out: dict[str, dict] = {}
    for (cfg, fam, seed, prof, rep), e in idx.items():
        if cfg == base_name:
            continue
        b = idx.get((base_name, fam, seed, prof, rep))
        if b is None:
            continue
        flag = flag_of(cfg, base_name)
        m = out.setdefault(flag, {"direction": cfg[len(base_name)], "outcome": {}, "tokens": {}, "touched": {},
                                  "success": defaultdict(float), "cost": defaultdict(float),
                                  "base_cost": defaultdict(float), "n": defaultdict(int)})
        kind = compare(b, e)
        if kind != "same":
            m[kind][fam] = m[kind].get(fam, 0) + 1
        m["n"][fam] += 1
        m["success"][fam] += float(e["success"]) - float(b["success"])
        m["cost"][fam] += float(e.get("cost") or 0) - float(b.get("cost") or 0)
        m["base_cost"][fam] += float(b.get("cost") or 0)
    for m in out.values():
        m["changed"] = {f: m["outcome"].get(f, 0) + m["tokens"].get(f, 0)
                        for f in sorted(set(m["outcome"]) | set(m["tokens"]))}
        n, bc = m.pop("n"), m.pop("base_cost")
        m["n"] = dict(n)
        m["success"] = {f: round(v / n[f], 4) for f, v in m["success"].items() if v}
        m["cost"] = {f: round(v / bc[f], 4) for f, v in m["cost"].items() if v and bc[f]}
    return dict(sorted(out.items()))


def summary(mp: dict) -> dict:
    changed = sorted(f for f, m in mp.items() if m["changed"])
    outcome_ = sorted(f for f, m in mp.items() if m.get("outcome"))
    touched = sorted(f for f, m in mp.items() if not m["changed"] and m["touched"])
    blind = sorted(f for f, m in mp.items() if not m["changed"] and not m["touched"])
    return {"changed": changed, "outcome": outcome_, "tokens_only": sorted(set(changed) - set(outcome_)),
            "touched_only": touched, "blind": blind}


def fingerprint(base: str) -> dict:
    """Every setting of a named config as plain strings, so a saved map can tell when its base preset changed."""
    import dataclasses
    from evals.suite import config_by_name
    d = dataclasses.asdict(config_by_name(base))
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update({f"{k}.{kk}": str(vv) for kk, vv in v.items()})
        else:
            out[k] = str(v)
    return dict(sorted(out.items()))


def preset_diff(old: dict, now: dict) -> list[str]:
    """Settings that differ between a saved fingerprint and now (evals round 47). A key that is new and off
    ("features.<flag>" absent before, "False" now) is a newly registered flag that the preset leaves off: every other
    row is still valid, so it is not a preset change; --add-missing adds its row (lead round 51's run_budget)."""
    return sorted(k for k in set(old) | set(now) if old.get(k) != now.get(k)
                  and not (k not in old and k.startswith("features.") and now.get(k) == "False"))


def staleness(path: Path = MAP_PATH, base: str = "recommended") -> list[str]:
    """Why the saved map may no longer match the suite (evals round 35). Empty when it matches.

    A map built on an older preset or fewer families sends the gate to the wrong families: in round 35 the map from
    Dec 21 lacked 12 flags and the two skills tasks and livelock, and 11 flags moved families it did not list."""
    if not path.exists():
        return ["no saved sensitivity map; run python -m evals.sensitivity --save"]
    from evals.suite import EXTRA_FAMILIES, FAMILIES
    data = json.loads(path.read_text())
    meta, flags = data.get("meta", {}), data.get("flags", {})
    notes = []
    if meta.get("base", base) != base:
        notes.append(f"map was built on {meta.get('base')!r}, not {base!r}")
    fp = meta.get("fingerprint")
    if fp is None:
        notes.append("map has no preset fingerprint (built before round 35); rebuild it to check")
    else:
        now = fingerprint(base)
        diff = preset_diff(fp, now)
        if diff:
            notes.append(f"preset changed since the map was built ({len(diff)} settings: "
                         + ", ".join(diff[:6]) + (", ..." if len(diff) > 6 else "") + ")")
    missing_flags = sorted(set(flip_names(base)) - set(flags))
    if missing_flags:
        notes.append(f"{len(missing_flags)} flags not in the map: " + ", ".join(missing_flags[:6])
                     + (", ..." if len(missing_flags) > 6 else ""))
    missing_fams = sorted((set(FAMILIES) | set(EXTRA_FAMILIES)) - set(meta.get("families", [])))
    if missing_fams:
        notes.append("families not in the map: " + ", ".join(missing_fams))
    return notes


def add_missing(base: str, seeds: int, workers: int, out: Path) -> int:
    """Rows for flags added since the map was built, when the preset itself has not changed (evals round 41).

    A new flag that is off, or on but not yet part of the fingerprinted preset, leaves every other row valid, so only
    its own row is run: one config per new flag over the map's families. Returns a process exit code."""
    from evals.ablate import run
    data = json.loads(MAP_PATH.read_text())
    meta, flags = data["meta"], data["flags"]
    now = fingerprint(base)
    if meta.get("fingerprint") is None or preset_diff(meta["fingerprint"], now):
        print("preset changed since the map was built: rebuild it in full", file=sys.stderr)
        return 2
    meta["fingerprint"] = now  # only new, off flags differ (preset_diff); their rows are added below
    names = sorted(set(flip_names(base)) - set(flags))
    if not names:
        print("map has every flag", file=sys.stderr)
        return 0
    cfgs = [base] + flips(base, names)
    fams = meta["families"]
    sds = list(range(seeds))
    path = run(fams, meta.get("profiles", ["weak", "mid", "strong"]), sds, 1, cfgs, out, workers=workers)
    eps = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    eps = [e for e in eps if e["config"] in set(cfgs) and e["family"] in set(fams)]
    mp = build_map(eps, base)
    for f in names:
        flags[f] = mp[f]
    meta.setdefault("added_flags", []).append({"flags": names, "seeds": sds, "episodes": len(eps)})
    MAP_PATH.write_text(json.dumps({"meta": meta, "flags": flags}, indent=1, sort_keys=True) + "\n")
    MAP_PATH.with_suffix(".md").write_text(markdown(flags, meta))
    for f in names:
        print(f"{f}: outcome {sorted(flags[f].get('outcome') or {})}, changed {sorted(flags[f].get('changed') or {})}",
              file=sys.stderr)
    return 0


def flip_names(base: str) -> list[str]:
    """The flag names flips() would test from this base."""
    return [c.split("-", 1)[1] if "-" in c else c.split("+", 1)[1] for c in flips(base, None)]


def load_map(path: Path = MAP_PATH) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text()).get("flags", {})


def bench_for(flag: str, root: Path | None = None) -> list[str]:
    """Workstream bench scripts that measure the flag: named after it (edit_undo.py, bound_args.py for
    tool_bound_args) or naming it as a word in their text. Where a blind flag is measured instead."""
    root = root or Path(__file__).resolve().parent.parent / "harness"
    pat = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(flag)}(?![A-Za-z0-9_])")
    hits = []
    probes = [root.parent / "evals" / n for n in EVAL_PROBES]
    for p in sorted(root.glob("*/bench/*.py")) + [q for q in probes if q.exists()]:
        stem = p.stem
        # a partial name match needs a two-word stem, so tasks.py does not claim mcp_tasks
        named = stem == flag or ("_" in stem and (flag.endswith("_" + stem) or flag.startswith(stem + "_")))
        try:
            hit = named or bool(pat.search(p.read_text()))
        except OSError:
            continue
        if hit and stem != "__init__":
            hits.append(str(p.relative_to(root.parent)))
    return hits


def markdown(mp: dict, meta: dict) -> str:
    s = summary(mp)
    lines = [f"# Flag sensitivity map (base `{meta['base']}`, {meta['episodes']} episodes, "
             f"{len(meta['families'])} families x {len(meta['profiles'])} profiles x {len(meta['seeds'])} seeds)", "",
             f"- {len(s['changed'])} flags change at least one family: {len(s['outcome'])} change an outcome "
             f"(success, finish or steps), {len(s['tokens_only'])} only tokens or cost",
             f"- {len(s['touched_only'])} flags only change the harness's own counters",
             f"- {len(s['blind'])} flags change nothing on any family", "",
             "| flag | flip | families with an outcome change (episodes) | token-only families | success delta where nonzero "
             "| cost change where nonzero |",
             "|---|---|---|---|---|---|"]
    for f, m in mp.items():
        if not m["changed"]:
            continue
        fams = ", ".join(f"{k} ({v})" for k, v in sorted(m.get("outcome", {}).items())) or "none"
        tok = len(m.get("tokens", {}))
        succ = ", ".join(f"{k} {v:+.0%}" for k, v in sorted(m["success"].items())) or "none"
        cost = ", ".join(f"{k} {v:+.0%}" for k, v in sorted(m["cost"].items()) if abs(v) >= 0.005) or "<0.5%"
        lines.append(f"| {f} | {m['direction']} | {fams} | {tok} | {succ} | {cost} |")
    for key, title in (("tokens_only", "Tokens or cost only (the gate measures their cost, not their value)"),
                       ("touched_only", "Harness counters only"), ("blind", "Blind")):
        lines += ["", f"{title}, with the benches or probes that measure the flag:", ""]
        for f in s[key]:
            b = meta.get("bench", {}).get(f) or []
            lines.append(f"- {f}: " + (", ".join(b) if b else "no bench names it"))
    return "\n".join(lines) + "\n"


COST_EPS = 0.005  # mean cost change under half a percent counts as none


def cost_loo(mp: dict, families: list[str]) -> list[dict]:
    """Cost-only leave-one-out of every default-on flag (the anti-pattern ablation): turning the flag off,
    which families change an outcome, and the mean relative cost change over all families (families with no
    cost change count as 0). `on_cost` is what keeping the flag on costs: positive means it adds cost."""
    rows = []
    for f, m in sorted(mp.items()):
        if m.get("direction") != "-":
            continue  # off in the base preset
        costs = m.get("cost") or {}
        mean_off = sum(costs.get(fam, 0.0) for fam in families) / max(1, len(families))
        on_cost = -mean_off + 0.0  # no "-0.0"
        outcome_fams = sorted(m.get("outcome") or {})
        succ = m.get("success") or {}
        if outcome_fams and succ and all(v >= 0 for v in succ.values()) and any(v > 0 for v in succ.values()):
            kind = "success only rises when off"
        elif outcome_fams:
            kind = "changes an outcome"
        elif on_cost > COST_EPS:
            kind = "adds cost, no outcome change"
        elif on_cost < -COST_EPS:
            kind = "saves cost, no outcome change"
        else:
            kind = "no change"
        rows.append({"flag": f, "kind": kind, "on_cost": round(on_cost, 4) + 0.0, "outcome": outcome_fams,
                     "success": m.get("success") or {}})
    return rows


def recheck_note(flag: str, rechecks: dict | None) -> str:
    """One cell: what the held-out recheck (evals/recheck.py) found for this flag, or that there is none."""
    r = (rechecks or {}).get(flag)
    if not r:
        return "lead, not rechecked"
    s = r.get("seeds", {})
    parts = []
    for fam, v in sorted(r.get("families", {}).items()):
        bits = []
        if v.get("success") != "no":
            bits.append(f"success {v['success']}")
        if v.get("cost") != "no":
            bits.append(f"cost {v['cost']}")
        parts.append(f"{fam}: " + (", ".join(bits) if bits else "no change holds"))
    seeds = f"seeds {s.get('tuning', ['?'])[0]}-{s.get('tuning', ['?', '?'])[-1]} and {s.get('held_out', ['?'])[0]}-{s.get('held_out', ['?', '?'])[-1]}"
    return f"rechecked ({seeds}, off vs on): " + "; ".join(parts)


def cost_loo_markdown(rows: list[dict], meta: dict, rechecks: dict | None = None) -> str:
    def pct(x: float) -> str:
        return f"{x * 100:+.1f}%"

    n_seeds = len(meta.get("seeds") or []) or "?"
    groups = {}
    for r in rows:
        groups.setdefault(r["kind"], []).append(r)
    out = [f"# Cost-only leave-one-out of default-on flags (base `{meta.get('base')}`, {meta.get('episodes')} episodes)",
           "", f"Each default-on flag turned off alone, on {n_seeds} seeds per profile. With so few seeds one episode "
           "moves a family's success by a sixth, so every row here is a lead, not a finding, until the recheck "
           "column says what `python -m evals.recheck --leads` found on 30 tuning and 30 held-out seeds per profile. "
           "A change holds only when both seed sets put it on the same side of zero. `cost when on` is the mean cost "
           "the flag adds per episode across all families (negative: it saves cost). For flags that change an "
           "outcome, cost is confounded with it (a run that ends early is cheaper).", ""]
    for kind in ("adds cost, no outcome change", "success only rises when off", "changes an outcome", "saves cost, no outcome change", "no change"):
        rs = sorted(groups.get(kind, []), key=lambda r: -r["on_cost"])
        out.append(f"## {kind} ({len(rs)})")
        out.append("")
        if not rs:
            out += ["none", ""]
            continue
        if kind == "no change":
            out += [", ".join(r["flag"] for r in rs), ""]
            continue
        lead = kind in ("adds cost, no outcome change", "success only rises when off")
        out += ["| flag | cost when on | families with an outcome change (success change when off) | measured by |"
                + (" recheck |" if lead else ""),
                "|---|---|---|---|" + ("---|" if lead else "")]
        for r in rs:
            fams = ", ".join(f"{fam} ({pct(r['success'][fam])})" if r["success"].get(fam) else fam for fam in r["outcome"]) or "none"
            bench = "suite" if r["outcome"] else (", ".join(meta.get("bench", {}).get(r["flag"], [])) or "nothing found")
            out.append(f"| {r['flag']} | {pct(r['on_cost'])} | {fams} | {bench} |"
                       + (f" {recheck_note(r['flag'], rechecks)} |" if lead else ""))
        out.append("")
    return "\n".join(out)


def merge_maps(old: dict, mp: dict, meta: dict) -> tuple[dict, dict]:
    """The tracked map with the families in `meta` replaced by the new rows in `mp`; the rest kept as built. The
    merged meta lists every family and records which were added when, so a mixed base stays visible."""
    new_fams = set(meta["families"])
    out: dict = {}
    for flag in set(old.get("flags", {})) | set(mp):
        row_old, row_new = old.get("flags", {}).get(flag, {}), mp.get(flag, {})
        row = {}
        for key in set(row_old) | set(row_new):
            vo, vn = row_old.get(key), row_new.get(key)
            if isinstance(vo, dict) or isinstance(vn, dict):
                merged = {f: v for f, v in (vo or {}).items() if f not in new_fams}
                merged.update(vn or {})
                row[key] = merged
            else:
                row[key] = vn if vn is not None else vo
        out[flag] = row
    om = old.get("meta", {})
    fams = [f for f in om.get("families", []) if f not in new_fams] + list(meta["families"])
    merged_meta = {**om, "families": fams, "episodes": om.get("episodes", 0) + meta["episodes"],
                   "bench": {**om.get("bench", {}), **meta.get("bench", {})},
                   "merged": om.get("merged", []) + [{"families": meta["families"], "seeds": meta["seeds"],
                                                       "episodes": meta["episodes"], "base": meta["base"]}]}
    return out, merged_meta


def write_cost_loo(map_path: Path = MAP_PATH) -> str:
    """Rebuild the tracked cost-only report from the tracked map and the saved rechecks (no new episodes)."""
    from evals.recheck import load as load_rechecks

    m = json.loads(map_path.read_text())
    mp, meta = m["flags"], m["meta"]
    md = cost_loo_markdown(cost_loo(mp, meta.get("families", [])), {**meta, "bench": {f: bench_for(f) for f in mp}},
                           load_rechecks())
    (map_path.parent / "flag_cost_loo.md").write_text(md)
    return md


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="recommended")
    ap.add_argument("--families", default="")
    ap.add_argument("--profiles", default="weak,mid,strong")
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--start-seed", type=int, default=0)
    ap.add_argument("--flags", default="", help="comma list; default every registered flag")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("results/sensitivity"))
    ap.add_argument("--save", action="store_true", help="also write the tracked map the gate reads")
    ap.add_argument("--merge", action="store_true",
                    help="with --save: add these families' rows to the tracked map instead of replacing it")
    ap.add_argument("--add-missing", action="store_true",
                    help="add rows only for flags the tracked map lacks, over its families, and save; refused when "
                         "the preset changed since the map was built (then rebuild in full)")
    a = ap.parse_args(argv)
    if a.add_missing:
        raise SystemExit(add_missing(a.base, a.seeds, a.workers, a.out))
    from evals.ablate import run
    from evals.suite import FAMILIES

    fams = a.families.split(",") if a.families else list(FAMILIES)
    profs = a.profiles.split(",")
    seeds = list(range(a.start_seed, a.start_seed + a.seeds))
    cfgs = [a.base] + flips(a.base, a.flags.split(",") if a.flags else None)
    path = run(fams, profs, seeds, 1, cfgs, a.out, workers=a.workers)
    eps = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    eps = [e for e in eps if e["config"] in set(cfgs) and e["family"] in set(fams)]
    mp = build_map(eps, a.base)
    meta = {"base": a.base, "families": fams, "profiles": profs, "seeds": seeds, "episodes": len(eps),
            "fingerprint": fingerprint(a.base),
            "bench": {f: bench_for(f) for k in ("blind", "touched_only", "tokens_only") for f in summary(mp)[k]}}
    from evals.recheck import load as load_rechecks

    loo = cost_loo_markdown(cost_loo(mp, fams), {**meta, "bench": {f: bench_for(f) for f in mp}}, load_rechecks())
    (a.out / "cost_loo.md").write_text(loo)
    (a.out / "map.json").write_text(json.dumps({"meta": meta, "flags": mp}, indent=1))
    (a.out / "map.md").write_text(markdown(mp, meta))
    if a.save and a.merge and MAP_PATH.exists():
        mp, meta = merge_maps(json.loads(MAP_PATH.read_text()), mp, meta)
        loo = cost_loo_markdown(cost_loo(mp, meta["families"]), {**meta, "bench": {f: bench_for(f) for f in mp}},
                                load_rechecks())
    if a.save:
        MAP_PATH.parent.mkdir(parents=True, exist_ok=True)
        MAP_PATH.write_text(json.dumps({"meta": meta, "flags": mp}, indent=1, sort_keys=True) + "\n")
        MAP_PATH.with_suffix(".md").write_text(markdown(mp, meta))
        (MAP_PATH.parent / "flag_cost_loo.md").write_text(loo)
    s = summary(mp)
    print(f"changed {len(s['changed'])}, touched only {len(s['touched_only'])}, blind {len(s['blind'])}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
