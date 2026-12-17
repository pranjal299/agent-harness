"""Real-model check of the reviewer pass (critic_review) on the planning checklist task.

    HARNESS_ANTHROPIC_API_KEY=... PYTHONPATH=. python3 -m harness.planning.bench.live \\
        --model claude-sonnet-5-5 --seeds 5 --yes

Four configs, each with and without the reviewer, so the reviewer is judged both on top of the
todo gate and without a todo list (where the simulator says it helps). Paired seeds. Stops as
soon as the running cost passes --max-cost. Without --yes it only prints the plan. Reuses
evals/run_live.py for the model adapter and the episode runner, so keys come only from
HARNESS_ANTHROPIC_API_KEY / HARNESS_OPENAI_API_KEY.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

from evals.run_live import build_model, run_one  # noqa: E402
from harness.config import HarnessConfig  # noqa: E402
import harness.planning  # noqa: E402,F401
from . import tasks as T  # noqa: E402

CONFIGS = {
    "full": HarnessConfig.full(),
    "+critic_review": HarnessConfig.full().with_("critic_review"),
    "-todo_recitation": HarnessConfig.full().without("todo_recitation"),
    "-todo_recitation +critic_review": HarnessConfig.full().without("todo_recitation").with_("critic_review"),
}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", choices=["anthropic", "openai"], default="anthropic")
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--max-cost", type=float, default=15.0, help="stop once the run has cost this many dollars")
    ap.add_argument("--yes", action="store_true", help="start the paid run")
    a = ap.parse_args(argv)
    n = len(CONFIGS) * a.seeds
    print(f"{n} episodes of planlist: configs={list(CONFIGS)} seeds={a.seeds} model={a.model} cap=${a.max_cost:.2f}")
    if not a.yes:
        print("Dry run. Add --yes to start (this calls the model API and costs money).")
        return
    model = build_model(a.provider, a.model, None, a.base_url)
    out = Path("docs/results") / f"planning-live-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    with out.open("w") as f:
        for seed in range(a.seeds):          # seed-major, so a cap still leaves paired seeds
            for name, cfg in CONFIGS.items():
                if spent >= a.max_cost:
                    print(f"Cost cap reached (${spent:.2f}); stopping.")
                    print(f"Wrote {out}")
                    return
                r = run_one(model, T.PlanChecklistTask, seed, replace(cfg))
                spent += r["cost"]
                r.update(config=name, model=a.model)
                f.write(json.dumps(r) + "\n")
                f.flush()
                print(f"{name:34s} seed={seed} success={r['success']} steps={r['steps']} "
                      f"cost=${r['cost']:.3f} total=${spent:.2f}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
