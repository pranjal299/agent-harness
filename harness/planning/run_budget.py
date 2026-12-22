"""run_budget: one spend limit shared by a run and every helper it starts (round 29).

Ideas from the research log: Token Budgets (arXiv 2606.04056) reserves each call's worst-case
cost before the call, refunds the rest after, and locks the shared counter, so parallel callers
can't all pass the check and overshoot together; Cognition's outcomes-and-budgets note (Devin,
Dec 2026) shares one approved budget across a goal's agent and all its sessions and winds down
near the end (no new experiments, land what is in flight). The harness had no spend limit at all.

How it works:
- A ledger holds the limit (`run_budget.usd`, in the same units as Usage.cost()), what has been
  spent and what is reserved. Helpers started by the run use the same ledger.
- Before each main model call (the act turn, the run's or a helper's), the call's worst-case cost
  is reserved: every input token at the cache-write price plus an output allowance. With
  `run_budget.reserve_output=max` that is the full max_tokens, so the limit can never be passed;
  the default, "adaptive", reserves the worst case for the first call and after that twice the
  costliest call so far in the run (helpers included), never more than the worst case. Most calls
  read a cached prefix at a tenth of the price, so this wastes far less of the budget; it can pass
  the limit only by a call that costs more than twice any before it (a cache break, a long reply). If the reservation doesn't fit, the run ends with error "budget: ..." (never
  marked finished, as stop_when_stuck does). After the call the reservation is settled at the
  call's real cost.
- `run_budget.mode=posthoc` is the naive cap for comparison: no reservation, the run ends at the
  first turn that starts with the limit already passed, so the last call can overshoot it.
- Wind-down: once less than `run_budget.wind_down` of the limit is left (default 0.2), one note
  asks the agent to finish with what it has, and new helpers are refused.

Side calls (planner, reviewer, progress note, compaction) are added to the spend after the fact,
not reserved. Off by default: it needs a limit from the caller.

Parameters (HarnessConfig.extra):
    run_budget.usd          the limit; no limit when unset
    run_budget.mode         "reserve" (default) or "posthoc"
    run_budget.reserve_output  "adaptive" (default) or "max"
    run_budget.wind_down    default 0.2 (share of the limit left when the wind-down note is given)
"""
from __future__ import annotations

import threading

from harness import cache as cachemod
from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.types import Usage

BUDGET = register_flag("run_budget", "One spend limit shared by the run and its helpers, reserved before each call",
                       area="planning", default=False)

SPAWN_TOOLS = ("spawn_subagent", "spawn_subagents")
WIND_DOWN = ("[harness] Less than {pct}% of this run's budget is left. Finish with what you have now: "
             "start no new helpers or long searches, and say in your summary what is left undone.")


class BudgetStop(Exception):
    """Raised before a model call that the budget can't cover; the loop records it as the error."""


class Ledger:
    def __init__(self, limit: float) -> None:
        self.limit = limit
        self.spent = 0.0
        self.reserved = 0.0
        self.peak = 0.0  # the most ever spent, for overshoot reports
        self.max_call = 0.0  # costliest main call so far, for the adaptive estimate
        self.lock = threading.Lock()

    def left(self) -> float:
        with self.lock:
            return self.limit - self.spent - self.reserved

    def reserve(self, amount: float) -> bool:
        with self.lock:
            if self.spent + self.reserved + amount > self.limit:
                return False
            self.reserved += amount
            return True

    def settle(self, reserved: float, actual: float) -> None:
        with self.lock:
            self.reserved -= reserved
            self.spent += actual
            self.peak = max(self.peak, self.spent)


def worst_case(req) -> float:
    return Usage(cache_write_tokens=cachemod.request_tokens(req), output_tokens=req.max_tokens).cost()


def _spend(agent) -> float:
    return agent.usage.cost() + agent.sub_usage.cost()


@register(BUDGET)
class RunBudget(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        ex = agent.config.extra
        self.mode = ex.get("run_budget.mode", "reserve")
        self.reserve_out = ex.get("run_budget.reserve_output", "adaptive")
        self.wind = float(ex.get("run_budget.wind_down", 0.2))
        self.ledger: Ledger | None = None
        self.pending = 0.0
        self.before = 0.0
        self.sub_seen = 0.0
        self.warned = False

    def on_start(self, agent):
        if self.ledger is not None:
            return  # restored from a checkpoint
        shared = getattr(agent, "run_budget_ledger", None)  # set by run_child for helpers
        if shared is not None:
            self.ledger = shared
        elif agent.config.extra.get("run_budget.usd") is not None:
            self.ledger = Ledger(float(agent.config.extra["run_budget.usd"]))
            agent.run_budget_ledger = self.ledger

    def _side_calls(self, agent):
        """Charge side calls made since the last look (they are not reserved)."""
        if agent.depth > 0:
            return  # a helper's usage reaches the parent's sub_usage, charged call by call already
        side = agent.sub_usage.cost() - getattr(agent, "_budget_child_spend", 0.0)
        if side > self.sub_seen:
            self.ledger.settle(0.0, side - self.sub_seen)
            self.sub_seen = side

    def before_model(self, agent, req):
        if self.ledger is None or req.purpose != "act":
            return None
        self._side_calls(agent)
        led = self.ledger
        if self.mode == "posthoc":
            if led.spent >= led.limit:
                agent.stats["budget_stops"] = 1
                raise BudgetStop(f"budget: {led.spent:.4f} spent of {led.limit:.4f}")
        else:
            need = worst_case(req)
            if self.reserve_out == "adaptive" and led.max_call > 0:
                need = min(need, 2 * led.max_call)  # twice the costliest call so far, never above the worst case
            if not led.reserve(need):
                agent.stats["budget_stops"] = 1
                raise BudgetStop(f"budget: the next call could cost up to {need:.4f} and {max(0.0, led.left()):.4f} "
                                 f"of {led.limit:.4f} is left")
            self.pending = need
        self.before = agent.usage.cost()
        return None

    def after_model(self, agent, resp):
        if self.ledger is None or (self.pending == 0.0 and self.mode != "posthoc"):
            return None
        actual = agent.usage.cost() - self.before
        with self.ledger.lock:
            self.ledger.max_call = max(self.ledger.max_call, actual)
        if agent.depth > 0:  # the parent charges this child's spend to its sub_usage later; don't count it twice
            parent_seen = getattr(agent, "budget_parent", None)
            if parent_seen is not None:
                parent_seen._budget_child_spend = getattr(parent_seen, "_budget_child_spend", 0.0) + actual
        self.ledger.settle(self.pending, actual)
        self.pending = 0.0
        return None

    def tail_notes(self, agent):
        if self.ledger is None or self.warned or agent.depth > 0:
            return []
        if self.ledger.left() < self.wind * self.ledger.limit:
            self.warned = True
            agent.stats["budget_wind_down"] = 1
            return [WIND_DOWN.format(pct=round(self.wind * 100))]
        return []

    def before_tool(self, agent, call):
        if self.ledger is None or call.name not in SPAWN_TOOLS:
            return None
        if self.ledger.left() < self.wind * self.ledger.limit:
            agent.stats["budget_spawns_refused"] = agent.stats.get("budget_spawns_refused", 0) + 1
            return ("Error: this run's budget is nearly used, so no new helpers can start. "
                    "Finish with what you have.")
        return None

    def on_end(self, agent, result):
        if self.ledger is not None and agent.depth == 0:
            self._side_calls(agent)
            agent.stats["budget_spent"] = self.ledger.spent
            agent.stats["budget_limit"] = self.ledger.limit
            result.stats["budget_spent"] = self.ledger.spent
            result.stats["budget_limit"] = self.ledger.limit

    def state(self):
        if self.ledger is None or self.agent.depth > 0:
            return {}
        return {"limit": self.ledger.limit, "spent": self.ledger.spent, "warned": self.warned, "sub_seen": self.sub_seen}

    def load_state(self, data):
        if data.get("limit") is not None:
            self.ledger = Ledger(float(data["limit"]))
            self.ledger.spent = float(data.get("spent", 0.0))
            self.ledger.peak = self.ledger.spent
            self.agent.run_budget_ledger = self.ledger
            self.warned = bool(data.get("warned"))
            self.sub_seen = float(data.get("sub_seen", 0.0))
