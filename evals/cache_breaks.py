"""Where does the prompt cache break? Runs episodes one at a time and attributes re-written tokens
(already cached, then paid again at write price) to the first request block that changed.

    CTX_FAMILY=longread PYTHONPATH=. python3 -m evals.cache_breaks --seeds 10 --config full
"""
from __future__ import annotations

import argparse
import os
from collections import Counter

from harness import cache as cachemod
from evals.runner import run_episode
from evals import context_ablation as ca

_made: list = []
_init = cachemod.CacheSimulator.__init__


def _tracking_init(self):
    _init(self)
    _made.append(self)


cachemod.CacheSimulator.__init__ = _tracking_init


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--config", default="full")
    ap.add_argument("--profile", default="mid")
    a = ap.parse_args(argv)
    cfg = ca.configs()[a.config]
    cls = ca.task_family(os.environ.get("CTX_FAMILY", "longread"))
    total, write, read = Counter(), 0, 0
    for s in range(a.seeds):
        _made.clear()
        r = run_episode(cls, s, cfg, a.profile)
        for c in _made:
            total.update(c.breaks)
        read += r["cache_read"]
        write += r["input_tokens"] - r["cache_read"]
    print(f"{cls.family} {a.config} {a.profile}: input {read + write} tokens, cache read {read}, written {write}")
    print(f"re-written after a break: {sum(total.values())} ({100 * sum(total.values()) / max(1, write):.0f}% of writes)")
    for k, v in total.most_common(10):
        print(f"  {k:28s} {v:9d}")


if __name__ == "__main__":
    main()
