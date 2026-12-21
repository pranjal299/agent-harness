"""Hardened variants of families the preset saturates, accepted only when the gold solver still passes.

Idea: GEvol (arXiv 2612.29820; intake 30 candidate for ws/evals): harden a task with edits that keep it solvable,
accepted only if a solution passes both the original and the added checks. Round 29's anchors showed 11 of 24
families at 95% or more for every profile on the preset, including five of the gate's six pinned families, so the
gate has little headroom to see a harness change on them.

`family@hardN` scales the family's size knobs by level N (sizes below), so the same job needs more reading, more
items or more fixes. A level is accepted (`accept`) when:
1. the oracle profile still solves it under "full" and "minimal" (the task stays solvable and the grader sound), and
2. on the preset some profile is below 95% and some profile above 5% (inside the band: headroom both ways).

Sizes (multipliers on the family's own knobs; step budgets scale with the work):
- longread: lines_per_doc x N (more reading per doc, same number of docs).
- needle: lines_per_log x N.
- bugfix: pad_funcs x N and one more bug per level; max_steps + 6 a level.
- planlist: n_items x N, max_steps x N.
"""
from __future__ import annotations

KNOBS = {
    "longread": lambda c, n: {"lines_per_doc": int(c.lines_per_doc * n)},
    "needle": lambda c, n: {"lines_per_log": int(c.lines_per_log * n)},
    "bugfix": lambda c, n: {"pad_funcs": int(c.pad_funcs * n), "n_bugs": c.n_bugs + int(n) - 1,
                            "max_steps": c.max_steps + 6 * (int(n) - 1)},
    "planlist": lambda c, n: {"n_items": int(c.n_items * n), "max_steps": int(c.max_steps * n)},
}
LEVELS = (1.5, 2, 3)
_CACHE: dict[str, type] = {}


def hardened(base: str, level: str):
    """Task class for base@hardN (N in LEVELS, written 1.5 -> 'hard1.5'), or None."""
    if base not in KNOBS or not level.startswith("hard"):
        return None
    try:
        n = float(level[4:])
    except ValueError:
        return None
    if n not in LEVELS:
        return None
    key = f"{base}@{level}"
    if key not in _CACHE:
        from evals.suite import FAMILIES
        cls = FAMILIES[base]
        attrs = dict(KNOBS[base](cls, n))
        attrs.update(family=key, __module__=__name__)
        _CACHE[key] = type(f"{cls.__name__}_{level.replace('.', '_')}", (cls,), attrs)
    return _CACHE[key]


def accept(records: list[dict], oracle_ok: bool, preset: str = "recommended") -> dict:
    """The acceptance rule over a variant's preset records (all profiles) and its oracle result."""
    rates = {}
    for r in records:
        if r["config"] == preset:
            rates.setdefault(r["profile"], []).append(r["success"])
    rates = {p: sum(v) / len(v) for p, v in rates.items()}
    in_band = bool(rates) and min(rates.values()) < 0.95 and max(rates.values()) > 0.05
    return {"oracle_ok": oracle_ok, "rates": rates, "in_band": in_band, "accepted": oracle_ok and in_band}
