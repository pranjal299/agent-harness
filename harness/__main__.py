"""Command line: run the harness on a task in a workspace.

    HARNESS_ANTHROPIC_API_KEY=... python -m harness run --workspace ./repo "Fix the failing tests"
    python -m harness flags        # list every flag and its owner
"""
from __future__ import annotations

import argparse
import sys

from harness.agent import Agent
from harness.config import FEATURE_FLAGS, FLAGS, HarnessConfig, recommended
from harness.middleware import load_plugins


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m harness")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the agent on a task")
    r.add_argument("task")
    r.add_argument("--workspace", default=".")
    r.add_argument("--provider", choices=["anthropic", "openai"], default="anthropic")
    r.add_argument("--model", default="claude-sonnet-5-5")
    r.add_argument("--base-url")
    r.add_argument("--preset", choices=["recommended", "full", "minimal"], default="recommended")
    r.add_argument("--off", default="", help="comma-separated flags to turn off")
    r.add_argument("--max-steps", type=int, default=60)
    r.add_argument("--resume", action="store_true")
    sub.add_parser("flags", help="list flags")
    a = ap.parse_args(argv)
    load_plugins()
    if a.cmd == "flags":
        for k, v in FLAGS.items():
            print(f"{k:26s} core       {v}")
        for k, (d, area, default) in FEATURE_FLAGS.items():
            print(f"{k:26s} {area:10s} {d}{'' if default else ' (default off)'}")
        return 0
    from evals.run_live import build_model

    cfg = {"recommended": recommended, "full": HarnessConfig.full, "minimal": HarnessConfig.minimal}[a.preset]()
    if a.off:
        cfg = cfg.without(*[f for f in a.off.split(",") if f])
    cfg.max_steps = a.max_steps
    model = build_model(a.provider, a.model, None, a.base_url)
    res = Agent(model, a.workspace, cfg).run(a.task, resume=a.resume)
    print(res.summary if res.finished else f"Stopped: {res.error}")
    print(f"steps={res.steps} input_tokens={res.usage.total_input} cache_read={res.usage.cache_read_tokens} "
          f"cost=${res.cost:.3f}", file=sys.stderr)
    return 0 if res.finished else 1


if __name__ == "__main__":
    sys.exit(main())
