"""Planner pass: before the first turn, one model call with a fresh, short context (the request
only: no tool schemas, no system prompt of the main loop) writes the to-do list.

Ideas from the research log: Anthropic's planner / generator / evaluator split for long-running
apps, LangChain's "reasoning sandwich" (plan on a stronger setting than the build), and the
research / plan / implement phases with a fresh context per phase (Dex Horthy). The plan goes
into the to-do list, so `todo_recitation` restates it at the end of context and `todo_gate`
holds `finish` until it is done; it is also shown once under the request.

A different model can plan: set `agent.planner_model` (the harness does not build models from
config). Usage is charged as uncached input, like the reviewer's call.

Parameters (HarnessConfig.extra):
    planner_pass.max_items     default 20
    planner_pass.min_items     default 2    fewer than this and the plan is dropped (a one-step task)
"""
from __future__ import annotations

import re

from harness import cache as cachemod
from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.types import Message, ModelRequest, ModelResponse, TransientModelError, Usage

PLANNER = register_flag("planner_pass", "A separate planning call with a fresh context writes the to-do list first",
                        area="planning", default=False)

PLANNER_SYSTEM = (
    "You are the planner. Read the request and list every concrete deliverable or step it asks for, "
    "one per line, each starting with '- '. Use the request's own words for file names and values. "
    "List only what the request asks for. If it asks for a single thing, write just that one line.")

ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.+?)\s*$")


def aux_complete(agent, model, req: ModelRequest) -> ModelResponse | None:
    """A side call (planner, reviewer) with the same transient-error retries as the main loop.
    Returns None if every attempt failed: a side call never ends the run."""
    cfg = agent.config
    attempts = cfg.retry_max if cfg.retry_backoff else 1
    for i in range(attempts):
        try:
            return model.complete(req)
        except TransientModelError:
            agent.stats["retries"] = agent.stats.get("retries", 0) + 1
            if i + 1 < attempts:
                agent.clock.sleep(cfg.retry_base_delay * (2 ** i) * (1 + 0.25 * agent.rng.random()))
    agent.stats["side_call_failures"] = agent.stats.get("side_call_failures", 0) + 1
    return None


def parse_plan(text: str, max_items: int) -> list[str]:
    seen, out = set(), []
    for line in (text or "").splitlines():
        m = ITEM.match(line)
        if m and m.group(1).lower() not in seen:
            seen.add(m.group(1).lower())
            out.append(m.group(1)[:200])
    return out[:max_items]


@register(PLANNER)
class PlannerPass(Middleware):
    def on_start(self, agent) -> None:
        if agent.depth >= 1 or agent.step > 0 or agent.ctx.todos:
            return  # children, resumed runs and runs that already have a plan keep it
        ex = agent.config.extra
        model = getattr(agent, "planner_model", None) or agent.model
        req = ModelRequest(system=PLANNER_SYSTEM, messages=[Message("user", f"<request>\n{agent.task_prompt}\n</request>")],
                           tools=[], purpose="plan", max_tokens=800)
        resp = aux_complete(agent, model, req)
        if resp is None:
            return
        agent.sub_usage.add(Usage(input_tokens=cachemod.request_tokens(req), output_tokens=resp.usage.output_tokens))
        agent.clock.advance(resp.latency_s)
        agent.stats["planner_calls"] = agent.stats.get("planner_calls", 0) + 1
        items = parse_plan(resp.text, int(ex.get("planner_pass.max_items", 20)))
        agent.stats["planner_items"] = len(items)
        if len(items) < int(ex.get("planner_pass.min_items", 2)):
            return
        agent.ctx.todos = [{"content": c, "status": "pending"} for c in items]
        if agent.messages and agent.messages[0].role == "user":
            agent.messages[0].content += ("\n\n[harness] A planning pass wrote this to-do list from the request. "
                                          "Work through it, update it with todo_write as you go, and check it "
                                          "against the request:\n" + "\n".join(f"- {c}" for c in items))
