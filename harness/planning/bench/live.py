"""Real-model checks for the planning flags that wait on a live run.

    HARNESS_ANTHROPIC_API_KEY=... PYTHONPATH=. python3 -m harness.planning.bench.live \\
        --model claude-sonnet-5-5 --check all --seeds 5 --yes

Checks (--check, default reviewer):
- reviewer: the reviewer pass (critic_review) on planlist, with and without it, on top of the
  preset and without a todo list (where the simulator says it helps);
- grouped: the grouped to-do list (todo_grouped) against the flat one on planpages, 24 items,
  where the simulator's gain rests only on the paper's reread rate (planning-grouped-16k.md).
Paired seeds, seed-major. Stops as soon as the running cost passes --max-cost. Without --yes it
only prints the plan. Reuses evals/run_live.py for the model adapter and the episode runner, so
keys come only from HARNESS_ANTHROPIC_API_KEY / HARNESS_OPENAI_API_KEY.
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
from evals.suite import config_by_name  # noqa: E402
import harness.planning  # noqa: E402,F401
from . import tasks as T  # noqa: E402

CHECKS = {  # name: (task class, {arm: preset string})
    "reviewer": (T.PlanChecklistTask, {
        "recommended": "recommended",
        "+critic_review": "recommended|+critic_review",
        "-todo_recitation": "recommended|-todo_recitation",
        "-todo_recitation +critic_review": "recommended|-todo_recitation|+critic_review",
    }),
    "grouped": (T.PlanPagesTask, {
        "flat": "recommended",
        "grouped": "recommended|+todo_grouped",
    }),
}
CONFIGS = {k: config_by_name(v) for k, v in CHECKS["reviewer"][1].items()}  # kept for older callers


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", choices=["anthropic", "openai"], default="anthropic")
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url")
    ap.add_argument("--check", choices=[*CHECKS, "all"], default="reviewer")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--max-cost", type=float, default=15.0, help="stop once the run has cost this many dollars")
    ap.add_argument("--yes", action="store_true", help="start the paid run")
    a = ap.parse_args(argv)
    checks = list(CHECKS) if a.check == "all" else [a.check]
    plan = [(c, arm) for c in checks for arm in CHECKS[c][1]]
    print(f"{len(plan) * a.seeds} episodes: {', '.join(f'{c}/{arm}' for c, arm in plan)}; "
          f"seeds={a.seeds} model={a.model} cap=${a.max_cost:.2f}")
    if not a.yes:
        print("Dry run. Add --yes to start (this calls the model API and costs money).")
        return
    model = build_model(a.provider, a.model, None, a.base_url)
    out = Path("docs/results") / f"planning-live-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    with out.open("w") as f:
        for seed in range(a.seeds):          # seed-major, so a cap still leaves paired seeds
            for check, arm in plan:
                if spent >= a.max_cost:
                    print(f"Cost cap reached (${spent:.2f}); stopping.")
                    print(f"Wrote {out}")
                    return
                task_cls, arms = CHECKS[check]
                r = run_one(model, task_cls, seed, replace(config_by_name(arms[arm])))
                spent += r["cost"]
                r.update(check=check, config=arm, model=a.model)
                f.write(json.dumps(r) + "\n")
                f.flush()
                print(f"{check}/{arm:32s} seed={seed} success={r['success']} steps={r['steps']} "
                      f"cost=${r['cost']:.3f} total=${spent:.2f}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
