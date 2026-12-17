"""LLM-judge calibration.

A judge is only trusted after it agrees with human labels on a held-out set.
`calibrate(judge_fn, examples)` returns accuracy, Cohen's kappa and the
confusion counts; `install_if_calibrated` wires the judge into graders only
when kappa clears a threshold. With no API key there is no judge, and tasks
that need one are reported as skipped rather than silently passed or failed.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from evals import graders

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


def install_if_calibrated(judge: Callable[[str, str], bool], min_kappa: float = 0.7,
                          examples: list[dict] | None = None) -> dict:
    stats = calibrate(judge, examples if examples is not None else load_examples())
    stats["installed"] = stats["n"] >= 10 and stats["kappa"] >= min_kappa
    graders.set_judge(judge if stats["installed"] else None)
    return stats
