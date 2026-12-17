"""Check: does the loop detector see a repeated failing command as a repeat?

harness/loop.py hashes the raw observation. Test runners print durations ("Ran 200 tests in
0.034s"), so the same failing run can hash differently by a millisecond, and whether the loop
nudge fires depends on wall-clock time. That makes eval runs differ between repeats, and in
real use it misses real loops.

This bench patches LoopDetector.observe (in this process only, harness/loop.py is untouched)
to hash a normalized observation, then compares outcomes over several passes.

    python -m harness.tools.bench.loop_norm_check --seeds 10 --passes 3
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re

_VOLATILE = [
    (re.compile(r"\b\d+(?:\.\d+)?\s?(?:ms|s|sec|secs|seconds)\b"), "<dur>"),
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<time>"),
    (re.compile(r"\b0x[0-9a-fA-F]{6,}\b"), "<addr>"),
    (re.compile(r"/tmp/[\w.-]+"), "<tmp>"),
]


def normalize(text: str) -> str:
    for pat, rep in _VOLATILE:
        text = pat.sub(rep, text)
    return text


def patch() -> None:
    import harness.loop as L
    orig = L.LoopDetector.observe
    if getattr(orig, "_normalized", False):
        return

    def observe(self, name, args, observation, is_error, edit_counts=None):
        return orig(self, name, args, normalize(observation), is_error, edit_counts)

    observe._normalized = True  # type: ignore[attr-defined]
    L.LoopDetector.observe = observe


def one_pass(fams, seeds, profiles, normalized: bool):
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    import evals.runner as R
    from evals.suite import FAMILIES
    from harness.config import HarnessConfig
    if normalized:
        patch()
    out = {}
    for fam in fams:
        for prof in profiles:
            for s in range(seeds):
                r = R.run_episode(FAMILIES[fam], s, HarnessConfig.full(), prof)
                out[(fam, prof, s)] = (r["success"], r["steps"], r["stats"].get("loops", 0), round(r["cost"], 5))
    return out


if __name__ == "__main__":
    import json
    import sys
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--profiles", default="weak,mid,strong")
    ap.add_argument("--families", default="bugfix,bugfix_hard,stale,safety,planmaze")
    ap.add_argument("--normalized", action="store_true")
    a = ap.parse_args()
    res = one_pass(a.families.split(","), a.seeds, a.profiles.split(","), a.normalized)
    json.dump({"|".join(map(str, k)): v for k, v in res.items()}, sys.stdout)
