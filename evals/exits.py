"""How episodes ended, per config: exit reasons, claimed-done-but-wrong runs by family, and endings that disagree
with the grade (benchmark trace audit; claimed-done vs verified-done, arXiv 2608.13867).

Usage: python -m evals.exits path/to/episodes.jsonl
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from evals.runner import EXIT_REASONS, OUTCOME_LABELS, exit_mismatches, exit_reason, outcome_label


def summarize(eps: list[dict]) -> dict:
    out: dict = {}
    by_cfg = defaultdict(list)
    for e in eps:
        by_cfg[e.get("config", "?")].append(e)
    for cfg, rows in sorted(by_cfg.items()):
        reasons = Counter(e.get("exit_reason") or exit_reason(e) for e in rows)
        wrong = Counter(e["family"] for e in rows if (e.get("exit_reason") or exit_reason(e)) == "done_wrong")
        mism = Counter(m for e in rows for m in (e.get("exit_mismatch") if "exit_mismatch" in e else exit_mismatches(e)))
        finished = sum(1 for e in rows if e.get("finished"))
        labels = Counter(e.get("outcome_label") or outcome_label(e) for e in rows)
        out[cfg] = {"episodes": len(rows), "reasons": {k: reasons.get(k, 0) for k in EXIT_REASONS if reasons.get(k)},
                    "done_wrong_by_family": dict(wrong.most_common()),
                    "claimed_done_but_wrong": (reasons.get("done_wrong", 0) / finished) if finished else 0.0,
                    "mismatches": dict(mism), "labels": {k: labels.get(k, 0) for k in OUTCOME_LABELS}}
    return out


def markdown(s: dict) -> str:
    lines = ["| config | episodes | " + " | ".join(OUTCOME_LABELS) + " | " + " | ".join(EXIT_REASONS)
             + " | claimed done but wrong | mismatches |",
             "|---|---|" + "---|" * (len(OUTCOME_LABELS) + len(EXIT_REASONS)) + "---|---|"]
    for cfg, v in s.items():
        cells = [str(v["labels"].get(k, 0)) for k in OUTCOME_LABELS] + [str(v["reasons"].get(k, 0)) for k in EXIT_REASONS]
        mm = ", ".join(f"{k} {n}" for k, n in v["mismatches"].items()) or "none"
        lines.append(f"| {cfg} | {v['episodes']} | " + " | ".join(cells)
                     + f" | {v['claimed_done_but_wrong']:.0%} | {mm} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("episodes", type=Path)
    a = ap.parse_args(argv)
    eps = [json.loads(x) for x in a.episodes.read_text().splitlines() if x.strip()]
    print(markdown(summarize(eps)))


if __name__ == "__main__":
    main()
