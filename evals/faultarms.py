"""Off-target fault arms: each recovery mechanism, tried on the fault it is for and on every fault it is not for.

Idea: Safe Continuation (arXiv 2612.02524; intake 24, scheduled for ws/evals): match each recovery mechanism to
the fault it fixes, and test off-target faults too, so a mechanism shows no harm where it should not act. The mixed
mcpfaults family draws three different fault kinds per instance, so a flag's effect there is an average over
kinds. Here each arm has a single fault kind on all three faulted orders (`mcpfaults@<kind>`), no faults at all
(`mcpfaults@none`) or no faults and a crash of the agent process mid-run (`mcpfaults@crash`). Arms pair by seed:
same orders, faulted ids, schema declaration and task id.

TARGETS names, for each mechanism, the arms its own description says it acts on. Every other arm is off-target.
A mechanism passes when no off-target arm shows harm that holds on both seed sets: success down, or cost up, with
the 95% cluster-bootstrap CI wholly on the harmful side. A target arm with no gain is reported, not failed: some
mechanisms only save steps.

Run: python -m evals.faultarms --seeds 0-29 --save evals/data/fault_arms_seeds_0-29
"""
from __future__ import annotations

from evals.tasks.mcpfaults import KINDS

ARMS = ("none", *KINDS, "crash")
SHAPE = ("malformed_json", "truncated", "renamed_field", "missing_field", "empty")
TARGETS: dict[str, tuple[str, ...]] = {
    "tool_transient_retry": ("rate_limit",),   # resends temporary failures on safe tools; timeouts only with
                                               # tool_transient_retry.timeouts (off by default, by design)
    "mcp_unflagged_errors": ("unflagged_error",),          # error bodies without isError
    "mcp_output_schema": SHAPE,                            # replies that break the declared output schema
    "checkpointing": ("crash",),                           # resume after a crash
    "mcp_circuit_breaker": (),  # holds a server after 3 temporary failures in a row; no arm has a run of 3
    "effect_ledger": (),                                   # repeated outside effects; this family only reads
    "tool_verify_retry": (),                               # write tools with an unknown outcome; none here
}
# Not here: retry_backoff. The sim's transient model errors happen in every arm, so it has no off-target arm
# (off, success falls in every arm).


def arm_family(arm: str) -> str:
    return f"mcpfaults@{arm}"


def _pairs(recs, f):
    return [(str(r["seed"]), r["profile"], float(f(r))) for r in recs]


def analyse(records: list[dict], base: str) -> dict:
    """{mechanism: {arm: {"target", "success": delta, "cost": delta, "cost_rel", "steps": delta, "n"}}}: effect of the
    mechanism (base vs base-without-it), paired by seed and profile, clustered by seed."""
    from evals.stats import paired_delta

    out: dict[str, dict] = {}
    by = {}
    for r in records:
        by.setdefault((r["family"], r["config"]), []).append(r)
    for mech, targets in TARGETS.items():
        off_cfg = f"{base}-{mech}"
        res = {}
        for arm in ARMS:
            on, off = by.get((arm_family(arm), base)), by.get((arm_family(arm), off_cfg))
            if not on or not off:
                continue
            mean_cost = sum(r["cost"] for r in off) / len(off)
            res[arm] = {"target": arm in targets, "n": len(on),
                        "success": paired_delta(_pairs(on, lambda r: r["success"]), _pairs(off, lambda r: r["success"])),
                        "cost": paired_delta(_pairs(on, lambda r: r["cost"]), _pairs(off, lambda r: r["cost"])),
                        "steps": paired_delta(_pairs(on, lambda r: r["steps"]), _pairs(off, lambda r: r["steps"])),
                        "success_on": sum(r["success"] for r in on) / len(on),
                        "success_off": sum(r["success"] for r in off) / len(off),
                        "cost_off": mean_cost}
        out[mech] = res
    return out


def harms(cell: dict) -> list[str]:
    """Which harms this cell shows with the CI wholly on the harmful side."""
    h = []
    if cell["success"]["hi"] < 0:
        h.append("success")
    if cell["cost"]["lo"] > 0:
        h.append("cost")
    return h


def verdicts(sets: list[dict]) -> dict[str, dict]:
    """Per mechanism over one or more seed sets: off-target arms whose harm holds on every set, and target arms
    whose gain (success up or cost or steps down) holds on every set."""
    out = {}
    for mech in TARGETS:
        arms = set.intersection(*(set(s.get(mech, {})) for s in sets)) if sets else set()
        held_harm, held_gain = {}, []
        for arm in sorted(arms, key=ARMS.index):
            cells = [s[mech][arm] for s in sets]
            if not cells[0]["target"]:
                common = set.intersection(*(set(harms(c)) for c in cells))
                if common:
                    held_harm[arm] = sorted(common)
            elif all(c["success"]["lo"] > 0 or c["cost"]["hi"] < 0 or c["steps"]["hi"] < 0 for c in cells):
                held_gain.append(arm)
        out[mech] = {"off_target_harm": held_harm, "target_gain": held_gain,
                     "verdict": "FAIL" if held_harm else "PASS"}
    return out


def table(an: dict, base: str, seeds: str) -> str:
    lines = [f"# Fault arms, seeds {seeds} ({base} vs {base} without each mechanism)", "",
             "Each cell: success change in points / cost change in % of the run without the mechanism, with * where "
             "the 95% CI is wholly on one side. Target arms are in bold.", ""]
    hdr = "| mechanism | " + " | ".join(ARMS) + " |"
    lines += [hdr, "|---" * (len(ARMS) + 1) + "|"]
    for mech, cells in an.items():
        row = [mech]
        for arm in ARMS:
            c = cells.get(arm)
            if not c:
                row.append("")
                continue
            s, k = c["success"], c["cost"]
            sig_s = "*" if (s["lo"] > 0 or s["hi"] < 0) else ""
            sig_k = "*" if (k["lo"] > 0 or k["hi"] < 0) else ""
            rel = 100 * k["delta"] / c["cost_off"] if c["cost_off"] else 0.0
            txt = f"{100 * s['delta'] + 0.0:+.0f}{sig_s} / {rel + 0.0:+.0f}%{sig_k}"
            row.append(f"**{txt}**" if c["target"] else txt)
        lines.append("| " + " | ".join(row) + " |")
    n = next((c["n"] for cells in an.values() for c in cells.values()), 0)
    lines += ["", f"{n} runs a cell, pooled over profiles."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    import argparse
    import json
    from pathlib import Path

    from evals import ablate
    ap = argparse.ArgumentParser(description="Run every recovery mechanism on and off across the fault arms")
    ap.add_argument("--base", default="recommended")
    ap.add_argument("--profiles", default="weak,mid,strong")
    ap.add_argument("--seeds", default="0-29", help="a-b range")
    ap.add_argument("--mechanisms", default=",".join(TARGETS))
    ap.add_argument("--out", default="/tmp/faultarms")
    ap.add_argument("--save", default="")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seeds.split("-"))
    seeds = list(range(lo, hi + 1))
    mechs = a.mechanisms.split(",")
    configs = [a.base] + [f"{a.base}-{m}" for m in mechs]
    path = ablate.run([arm_family(x) for x in ARMS], a.profiles.split(","), seeds, 1, configs, Path(a.out),
                      workers=a.workers)
    recs = [json.loads(ln) for ln in Path(path).read_text().splitlines() if ln.strip()]
    recs = [r for r in recs if r["seed"] in seeds and r["config"] in configs]
    an = analyse(recs, a.base)
    md = table(an, a.base, a.seeds)
    print(md)
    if a.save:
        Path(a.save + ".md").write_text(md)
        Path(a.save + ".json").write_text(json.dumps(an, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
