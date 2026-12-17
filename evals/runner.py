"""Run one (task, seed, config, profile) episode with the simulated model and return metrics."""
from __future__ import annotations

import os
import shutil
import tempfile
import traceback
from dataclasses import replace
from pathlib import Path

from harness.agent import Agent, SimClock
from harness.config import HarnessConfig
from harness.types import Usage
from evals.session import follow_up
from evals.simmodel import PROFILES, SimModel


# Repeatable runs: no bytecode caches anywhere in an episode (see run_tests in evals/tasks/base.py).
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"


class SimulatedCrash(Exception):
    """The process running the agent died (OOM, deploy, laptop lid). Raised by the model wrapper."""


class CrashingModel:
    """Wraps SimModel and kills the 'process' once, at a given model call."""

    def __init__(self, inner: SimModel, crash_at: int | None) -> None:
        self.inner, self.crash_at, self.crashed = inner, crash_at, False
        self.name = inner.name
        self.act_calls = 0

    def complete(self, req):
        if req.purpose == "act":
            self.act_calls += 1
        if self.crash_at and not self.crashed and req.purpose == "act" and self.inner.calls + 1 >= self.crash_at:
            self.crashed = True
            self.inner.calls += 1
            raise SimulatedCrash("process died")
        return self.inner.complete(req)


def run_episode(task_cls, seed: int, config: HarnessConfig, profile: str, keep_ws: bool = False,
                repeat: int = 0) -> dict:
    """`seed` fixes the task instance; `repeat` > 0 re-runs the same instance with fresh model noise
    (needed for pass^k). repeat=0 keeps the original behaviour."""
    task = task_cls(seed)
    sim_seed = seed if repeat == 0 else seed * 1009 + repeat
    ws = Path(tempfile.mkdtemp(prefix=f"ev-{task.family}-"))
    try:
        task.setup(ws)
        cfg = replace(config, max_steps=task.max_steps, context_window=PROFILES[profile].window)
        sim = SimModel(task, PROFILES[profile], seed=sim_seed)
        sim.workspace = str(ws)
        model = CrashingModel(sim, getattr(task, "crash_at", None))
        clock = SimClock()
        kw = dict(verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                  task_hooks=task.hooks(ws), clock=clock, seed=sim_seed)
        usage, steps, crashes = Usage(), 0, 0
        stats_sum: dict = {}
        res = None
        resume = False
        while True:
            remaining = cfg.max_steps - steps
            if remaining <= 0:
                break
            # with a checkpoint the agent resumes its own step count; without one it starts over
            agent = Agent(model, ws, cfg if resume else replace(cfg, max_steps=remaining), **kw)
            try:
                res = agent.run(task.prompt(), resume=resume)
                # Multi-turn session: later user messages on the same agent and history.
                for turn in getattr(task, "follow_ups", lambda: [])():
                    if not res.finished:
                        break
                    res = follow_up(agent, turn)
            except SimulatedCrash:
                crashes += 1
                steps = model.act_calls
                usage.add(agent.usage)
                usage.add(agent.sub_usage)
                _merge(stats_sum, agent.stats)
                resume = cfg.checkpointing
                continue
            usage.add(res.usage)
            _merge(stats_sum, {k: v for k, v in res.stats.items() if isinstance(v, (int, float))})
            break
        success = bool(res and task.check(ws, res))
        task_metrics = task.metrics(ws) if hasattr(task, "metrics") else {}
        return {
            "family": task.family, "seed": seed, "repeat": repeat, "profile": profile,
            "success": success, "finished": bool(res and res.finished),
            "error": res.error if res else "crashed out of budget",
            "steps": model.act_calls, "crashes": crashes,
            "input_tokens": usage.total_input, "cache_read": usage.cache_read_tokens,
            "output_tokens": usage.output_tokens, "cost": usage.cost(),
            "cache_ratio": usage.cache_read_tokens / max(1, usage.total_input),
            "sim_time": clock.now(),
            "stats": stats_sum, "events": dict(sim.events), "task": task_metrics,
        }
    except Exception:
        return {"family": task.family, "seed": seed, "repeat": repeat, "profile": profile, "success": False, "finished": False,
                "error": "HARNESS BUG: " + traceback.format_exc(limit=6), "steps": 0, "crashes": 0,
                "input_tokens": 0, "cache_read": 0, "output_tokens": 0, "cost": 0.0, "cache_ratio": 0.0,
                "sim_time": 0.0, "stats": {}, "events": {}}
    finally:
        if not keep_ws:
            shutil.rmtree(ws, ignore_errors=True)


def _merge(acc: dict, stats: dict) -> None:
    for k, v in stats.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            acc[k] = max(acc.get(k, 0), v) if k == "peak_context" else acc.get(k, 0) + v
