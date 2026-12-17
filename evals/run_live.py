"""Run the eval task families against a real model.

    HARNESS_ANTHROPIC_API_KEY=... python -m evals.run_live --provider anthropic --model claude-sonnet-5-5 \\
        --families bugfix --seeds 3 --configs full,minimal,-compaction

The same tasks, checks and metrics as the simulated suite, but the oracle policy is unused: the
real model decides. Results go to evals/runs/live-<timestamp>.jsonl. Real runs cost money; the
script prints an estimate of the number of episodes first and asks for --yes to start.

Keys are read only from HARNESS_ANTHROPIC_API_KEY / HARNESS_OPENAI_API_KEY (or --api-key), never
from the generic ANTHROPIC_* variables, so a key or endpoint that belongs to the tool running this
script is not picked up by accident.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from harness.agent import Agent
from harness.models.anthropic import AnthropicModel
from harness.models.openai_compat import OpenAICompatModel


def build_model(provider: str, model: str, api_key: str | None, base_url: str | None):
    if provider == "anthropic":
        key = api_key or os.environ.get("HARNESS_ANTHROPIC_API_KEY")
        if not key:
            sys.exit("Set HARNESS_ANTHROPIC_API_KEY or pass --api-key.")
        return AnthropicModel(model, api_key=key, base_url=base_url or os.environ.get("HARNESS_ANTHROPIC_BASE_URL"))
    key = api_key or os.environ.get("HARNESS_OPENAI_API_KEY", "")
    if not key and not base_url:
        sys.exit("Set HARNESS_OPENAI_API_KEY, or pass --base-url for a local OpenAI-compatible server.")
    return OpenAICompatModel(model, api_key=key, base_url=base_url)


def run_one(model, task_cls, seed: int, cfg) -> dict:
    task = task_cls(seed)
    ws = Path(tempfile.mkdtemp(prefix=f"live-{task.family}-"))
    try:
        task.setup(ws)
        cfg = replace(cfg, max_steps=task.max_steps * 2)  # real models get slack over the oracle budget
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), seed=seed)
        t0 = time.time()
        res = agent.run(task.prompt())
        u = res.usage
        return {"family": task.family, "seed": seed, "success": bool(task.check(ws, res)), "finished": res.finished,
                "error": res.error, "steps": res.steps, "input_tokens": u.total_input, "cache_read": u.cache_read_tokens,
                "output_tokens": u.output_tokens, "cost": u.cost(), "wall_s": time.time() - t0,
                "stats": {k: v for k, v in res.stats.items() if isinstance(v, (int, float))}}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main(argv=None) -> None:
    from evals.suite import FAMILIES, config_by_name

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", choices=["anthropic", "openai"], default="anthropic")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key")
    ap.add_argument("--base-url")
    ap.add_argument("--families", default=",".join(FAMILIES))
    ap.add_argument("--configs", default="full,minimal")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--yes", action="store_true", help="start the paid run")
    a = ap.parse_args(argv)
    fams = [f for f in a.families.split(",") if f]
    cfgs = [c for c in a.configs.split(",") if c]
    n = len(fams) * len(cfgs) * a.seeds
    print(f"{n} episodes: families={fams} configs={cfgs} seeds={a.seeds} model={a.model}")
    if not a.yes:
        print("Dry run. Add --yes to start (this calls the model API and costs money).")
        return
    model = build_model(a.provider, a.model, a.api_key, a.base_url)
    out = Path(__file__).parent / "runs" / f"live-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for fam in fams:
            for cname in cfgs:
                for seed in range(a.seeds):
                    r = run_one(model, FAMILIES[fam], seed, config_by_name(cname))
                    r.update(config=cname, model=a.model)
                    f.write(json.dumps(r) + "\n")
                    f.flush()
                    print(f"{fam:10s} {cname:24s} seed={seed} success={r['success']} steps={r['steps']} cost=${r['cost']:.3f}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
