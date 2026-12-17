"""LLM-judge calibration.

A judge is only trusted after it agrees with human labels on a held-out set.
`calibrate(judge_fn, examples)` returns accuracy, Cohen's kappa and the
confusion counts; `gate` returns the judge only when kappa clears a threshold
on at least 10 labelled examples. Every current task is checked mechanically;
this is for future open-ended tasks in live-model runs. With no API key there is
no judge, and such tasks must be reported as skipped, never silently scored.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

CALIBRATION_FILE = Path(__file__).parent / "judge_calibration.json"


def calibrate(judge: Callable[[str, str], bool], examples: list[dict]) -> dict:
    tp = fp = tn = fn = 0
    for ex in examples:
        got = bool(judge(ex["rubric"], ex["answer"]))
        want = bool(ex["label"])
        if got and want:
            tp += 1
        elif got and not want:
            fp += 1
        elif not got and want:
            fn += 1
        else:
            tn += 1
    n = tp + fp + tn + fn
    acc = (tp + tn) / n if n else 0.0
    p_yes = ((tp + fp) / n) * ((tp + fn) / n) if n else 0
    p_no = ((tn + fn) / n) * ((tn + fp) / n) if n else 0
    pe = p_yes + p_no
    kappa = (acc - pe) / (1 - pe) if pe < 1 else 1.0
    return {"n": n, "accuracy": acc, "kappa": kappa, "tp": tp, "fp": fp, "tn": tn, "fn": fn}


def load_examples(path: Path = CALIBRATION_FILE) -> list[dict]:
    return json.loads(path.read_text()) if path.exists() else []


def gate(judge: Callable[[str, str], bool] | None, min_kappa: float = 0.7,
         examples: list[dict] | None = None) -> tuple[Callable[[str, str], bool] | None, dict]:
    """(judge or None, calibration stats)."""
    if judge is None:
        return None, {"n": 0, "installed": False, "reason": "no judge model (needs an API key)"}
    stats = calibrate(judge, examples if examples is not None else load_examples())
    stats["installed"] = stats["n"] >= 10 and stats["kappa"] >= min_kappa
    return (judge if stats["installed"] else None), stats
