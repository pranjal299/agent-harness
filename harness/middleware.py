"""Middleware: how workstream features plug into the agent loop without editing agent.py.

A feature is a Middleware subclass registered against a flag. The Agent builds one instance of
each registered middleware whose flag is on, in registration order, and calls its hooks at fixed
points of the loop. Every hook is optional; the base class does nothing.

    from harness.config import register_flag
    from harness.middleware import Middleware, register

    FLAG = register_flag("concise_results", "Tools default to concise output", area="tools")

    @register(FLAG)
    class ConciseResults(Middleware):
        def after_tool(self, agent, call, out, is_error):
            return out if is_error else shorten(out)

Hook order inside one turn (see Agent._turn):
    on_start            once, before the first turn (and again after a resume)
    before_turn         context management runs here (core first, then middleware)
    before_model(req)   may return a modified ModelRequest
    after_model(resp)   may return a modified ModelResponse
    before_tool(call)   may return a ToolCall, or a string to short-circuit with that result
    after_tool(...)     may return modified output text
    tail_notes()        lines appended to the last tool result (nudges, plan recitation)
    on_finish(summary)  return (False, reason) to refuse a completion claim
Middleware may also contribute tools with tools(agent) -> list[Tool].
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from harness.agent import RunResult  # pragma: no cover
    from harness.agent import Agent
    from harness.types import ModelRequest, ModelResponse, ToolCall

REGISTRY: list[tuple[str, type["Middleware"]]] = []


def register(flag: str):
    def deco(cls: type["Middleware"]) -> type["Middleware"]:
        if not any(c is cls for _, c in REGISTRY):
            REGISTRY.append((flag, cls))
        cls.flag = flag
        return cls

    return deco


class Middleware:
    flag: str = ""

    def __init__(self, agent: "Agent") -> None:
        self.agent = agent

    def tools(self, agent: "Agent") -> list: return []
    def on_start(self, agent: "Agent") -> None: ...
    def before_turn(self, agent: "Agent") -> None: ...
    def before_model(self, agent: "Agent", req: "ModelRequest") -> "ModelRequest | None": return None
    def after_model(self, agent: "Agent", resp: "ModelResponse") -> "ModelResponse | None": return None
    def before_tool(self, agent: "Agent", call: "ToolCall") -> "ToolCall | str | None": return None
    def after_tool(self, agent: "Agent", call: "ToolCall", out: str, is_error: bool) -> str | None: return None
    def tail_notes(self, agent: "Agent") -> list[str]: return []
    def on_finish(self, agent: "Agent", summary: str) -> tuple[bool, str] | None: return None
    def on_end(self, agent: "Agent", result: "RunResult") -> None: ...
    def state(self) -> dict[str, Any]:
        """JSON-able state saved in checkpoints."""
        return {}
    def load_state(self, data: dict[str, Any]) -> None: ...


def load_plugins() -> None:
    """Import the workstream packages so their flags and middleware register."""
    import importlib

    for mod in ("harness.context", "harness.planning", "harness.tools", "harness.safety"):
        try:
            importlib.import_module(mod)
        except ModuleNotFoundError as e:
            if e.name != mod:
                raise


def build(agent: "Agent") -> list[Middleware]:
    load_plugins()
    return [cls(agent) for flag, cls in REGISTRY if agent.config.on(flag)]
