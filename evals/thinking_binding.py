"""How much reasoning would a preserved-thinking model lose to this harness's own history edits?

On models that bind each thinking block to the exact conversation that produced it (Claude Opus 5.5,
Fable 5.1/5.2; MiniMax M2 asks callers to keep it), clearing an old tool result, evicting an episode,
rebuilding the system prompt or keep-tail compaction invalidates the thinking of every later turn still in
the transcript. The simulated model has no thinking, so success and cost here do not move; this counts the
structural loss per config (harness.cache.ThinkingBinding) so a real-model run knows what to measure.

    PYTHONPATH=. python3 -m evals.thinking_binding --seeds 10 --profile mid \
        --configs "recommended,recommended|-episode_eviction" --json out.json
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict

from harness import cache as cachemod
from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name

_made: list = []
_init = cachemod.CacheSimulator.__init__


def _tracking_init(self):
    _init(self)
    _made.append(self)


cachemod.CacheSimulator.__init__ = _tracking_init


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--profile", default="mid")
    ap.add_argument("--families", default="all")
    ap.add_argument("--configs", default="recommended")
    ap.add_argument("--json", default="")
    a = ap.parse_args(argv)
    fams = list(FAMILIES) if a.families == "all" else a.families.split(",")
    rows = []
    for name in a.configs.split(","):
        cfg = config_by_name(name)
        for fam in fams:
            agg = defaultdict(float)
            for s in range(a.seeds):
                _made.clear()
                r = run_episode(FAMILIES[fam], s, cfg, a.profile)
                for c in _made:
                    for k, v in c.thinking.stats().items():
                        agg[k] += v
                agg["success"] += bool(r["success"])
                agg["cost"] += r["cost"]
            rows.append({"config": name, "family": fam, **agg})
    by_cfg = defaultdict(lambda: defaultdict(float))
    for r in rows:
        for k, v in r.items():
            if k not in ("config", "family"):
                by_cfg[r["config"]][k] += v
    print(f"{'config':55s} {'turns':>7s} {'lost':>6s} {'lost%':>6s} {'edits':>6s} {'succ':>5s} {'cost$':>8s} {'$/solved':>9s} {'recent kept':>12s}")
    for name, t in by_cfg.items():
        pct = 100 * t["thinking_invalidated"] / max(1, t["thinking_turns"])
        print(f"{name:55s} {t['thinking_turns']:7.0f} {t['thinking_invalidated']:6.0f} {pct:5.1f}% "
              f"{t['thinking_edit_requests']:6.0f} {t['success']:5.0f} {t['cost']:8.2f} {(t['cost'] / t['success'] if t['success'] else float('nan')):9.3f} {100 * t['thinking_recent_kept'] / max(1, t['thinking_recent_slots']):11.1f}%")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"profile": a.profile, "seeds": a.seeds, "rows": rows}, f, indent=1)


if __name__ == "__main__":
    main()
