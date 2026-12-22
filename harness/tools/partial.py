"""Say which outside writes went through when a code-mode script fails partway (flag code_partial_effects,
tools round 121).

A run_code script that sends three invoices and then hits an error reports the error. The model fixes the script and
runs all of it again, and the first invoices go out twice. "Agent Recovery Gone Wrong" (arXiv 2611.31554, in the
ideas log) found 145 such partial executions in 13,988 AppWorld runs, harm in 24.6% of them, about two thirds
duplicates; ids the model made up did not reduce it. The effect ledger (round 7) returns the earlier result for an
exact repeat, but a rerun often changes arguments a little (a recomputed amount, a fixed note), and then nothing
links the new call to the one that landed.

While a run_code script runs, the harness records each call it makes to a tool with outside effects (the ledger's
guarded tools: MCP and catalog tools that are not read-only): the tool, its arguments and how it ended (done,
failed, or failed with an unknown outcome such as a timeout). When the script fails, the error gets a list of the
calls that went through, then those whose outcome is unknown, so the model can run only the rest or check those
records first. A failed write is unknown unless its error says the service refused it (4xx, invalid, refused
connection, rate limited); those and read-only calls are not listed. A script that
ends normally gets nothing. Arguments are shown as JSON cut to 100 characters. Up to 12 calls are named; past that
the first 6 and the last 6 are named with the count between, since scripts usually write in loop order.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged
from .ledger import guarded
from .retrysafe import _NOT_SENT

FLAG = register_flag("code_partial_effects", "When a run_code script fails, list the calls with outside effects it "
                     "already made (and those with an unknown outcome), so a rerun can skip them", area="tools")
MAX_LISTED = 12
# A failed write counts as "not done" only when its error says the service refused it; anything else (timeouts,
# 5xx, resets, wordings nobody listed) may have landed and is listed as unknown. Round 121's first held-out run
# missed an Envoy "upstream connect error or disconnect/reset before headers" that had landed.
_REFUSED = re.compile(r"\b4\d\d\b|unprocessable|not found|no such|already exists|invalid|must be|is required|"
                      r"too many requests|rate limit|quota|bad request|conflict|denied|not allowed", re.I)


def refused(message: str) -> bool:
    return bool(_NOT_SENT.search(message) or _REFUSED.search(message))


def _short(args: dict[str, Any]) -> str:
    s = json.dumps(args, sort_keys=True, default=str, ensure_ascii=False)
    return s if len(s) <= 100 else s[:97] + "..."


@register(FLAG)
class CodePartialEffects(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.active: list[list[tuple[str, str, str]]] = []  # one list per running script (scripts can't nest, but be safe)

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_partial_owner", None) is self:
                continue
            if t.name == "run_code":
                t._partial_owner = self
                t.fn = self._wrap_script(t.fn, agent)
            elif guarded(t, agent.config):
                t._partial_owner = self
                t.fn = self._wrap_effect(t.name, t.fn)

    def _wrap_effect(self, name, orig):
        def fn(ctx, args):
            if not self.active:
                return orig(ctx, args)
            log = self.active[-1]
            try:
                out = orig(ctx, args)
            except Exception as e:  # a tool error, or a raw timeout/connection error from a client
                if not refused(str(e)):
                    log.append((name, _short(args or {}), "unknown"))
                raise
            log.append((name, _short(args or {}), "done"))
            return out
        fn.__wrapped__ = orig
        return fn

    def _wrap_script(self, orig, agent):
        def fn(ctx, args):
            self.active.append([])
            try:
                return orig(ctx, args)
            except ToolError as e:
                log = self.active[-1]
                note = self._note(log)
                if not note:
                    raise
                agent.stats["code_partial_effects"] = agent.stats.get("code_partial_effects", 0) + 1
                raise ToolError(f"{e}\n{note}", getattr(e, "hint", "") or "") from e
            finally:
                self.active.pop()
        fn.__wrapped__ = orig
        return fn

    @staticmethod
    def _names(items: list[tuple[str, str]]) -> str:
        fmt = [f"{n}({a})" for n, a in items]
        if len(fmt) <= MAX_LISTED:
            return "; ".join(fmt)
        h = MAX_LISTED // 2
        return "; ".join(fmt[:h]) + f"; ... {len(fmt) - 2 * h} more in between ...; " + "; ".join(fmt[-h:])

    @staticmethod
    def _note(log: list[tuple[str, str, str]]) -> str:
        done = [(n, a) for n, a, s in log if s == "done"]
        unknown = [(n, a) for n, a, s in log if s == "unknown"]
        if not done and not unknown:
            return ""
        parts = []
        if done:
            parts.append(f"{len(done)} call(s) with outside effects went through before it stopped, in order: "
                         f"{CodePartialEffects._names(done)}.")
        if unknown:
            parts.append(f"Outcome unknown (may have gone through): {CodePartialEffects._names(unknown)}.")
        return ("[harness] " + " ".join(parts) + " Running the whole script again would send these again; run only "
                "the rest, or check those records first.")
