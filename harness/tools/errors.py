"""Typed tool error classes (observation only).

Idea (Cursor, "continually improving the agent harness"): sort every tool error into a small
set of classes and count them per tool, so a jump in one class shows up, and an error that
fits no class is treated as a harness bug to look at. Nothing the model sees changes.

Classes:
  invalid_arguments  bad JSON, schema violations, missing or wrong-typed arguments
  unknown_tool       a tool name that doesn't exist or isn't loaded
  not_found          a file, record or id the environment doesn't have (UnexpectedEnvironment)
  tool_failed        the tool ran and the action failed in the environment
  permission         refused by the permission policy
  timeout            a command or request ran out of time
  provider_error     an external tool (MCP server) or transport reported a failure
  code_error         a run_code script raised
  harness_guard      the harness refused to protect the work (stale file, edit that breaks syntax,
                     one call per turn)
  verification_failed  finish was refused because checks failed or todos are open
  unknown            none of the above: read these, they usually mean a gap in the harness

Counts go to agent.stats as flat keys "err_<class>" (the eval runner sums numeric stats), and
per tool to the middleware's state() as {"tool:class": n}.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("tool_error_classes", "Count tool errors by type (invalid arguments, not found, permission, "
                     "timeout, provider, ...) per tool; observation only, the model sees no change", area="tools")

CLASSES = ("invalid_arguments", "unknown_tool", "not_found", "tool_failed", "permission", "timeout",
           "provider_error", "code_error", "harness_guard", "verification_failed", "unknown")

# Checked in order against the error's first line: the first match wins.
_RULES: list[tuple[str, re.Pattern]] = [(c, re.compile(p, re.I)) for c, p in [
    ("verification_failed", r"not finished: verification failed|todo list still has open items"),
    ("permission", r"permission denied|not allowed by policy|outside the workspace|outside the memory folder"
                   r"|blocked by tool policy|was not approved\.|is blocked for the rest of this run"),
    ("timeout", r"timed out"),
    ("code_error", r"script raised|fix the script"),
    ("provider_error", r"reported an error|http error|connection (refused|reset)|transport error|server (exited|closed)"
                       r"|session expired|is not taking calls"),
    ("unknown_tool", r"unknown (catalog )?tool|is a catalog tool|has not been loaded|cannot be called here"
                     r"|no tools match"),
    ("harness_guard", r"only one tool call per turn|refusing to modify .* changed on disk|edit not applied"
                      r"|repeated the same call|loop detected|cannot spawn further"),
    ("invalid_arguments", r"invalid arguments|not valid json|missing required|should be \w+, got|must be"
                          r"|is empty|json object|invalid regex|non-empty list|at most \d+ tasks|needs a \w+ field"
                          r"|unexpected keyword|takes \d+ positional"),
    ("not_found", r"not found|no such|does not exist|^no \w+|is a directory|not a directory"
                  r"|expected exactly one match|is not a memory file"),
    ("tool_failed", r"\bfailed\b|exited with status|non-zero exit"),
]]


def classify(text: str) -> str:
    body = text[len("Error:"):].strip() if text.startswith("Error:") else text
    first = body.splitlines()[0] if body else ""
    for cls, pat in _RULES:
        if pat.search(first):
            return cls
    return "unknown"


@register(FLAG)
class ToolErrorClasses(Middleware):
    """Wraps the agent's per-call execution so errors that middleware short-circuits are counted too."""

    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.per_tool: Counter = Counter()
        self.unknown_samples: list[str] = []

    def on_start(self, agent) -> None:
        if getattr(agent, "_error_classes_wrapped", False):
            return
        inner = agent._execute_call

        def wrapped(call):
            call2, out, is_err = inner(call)
            if is_err:
                self.record(agent, call2.name, out)
            return call2, out, is_err

        agent._execute_call = wrapped  # instance attribute; the class method is untouched
        agent._error_classes_wrapped = True

    def record(self, agent, tool: str, out: str) -> str:
        cls = classify(out)
        agent.stats[f"err_{cls}"] = agent.stats.get(f"err_{cls}", 0) + 1
        self.per_tool[f"{tool}:{cls}"] += 1
        if cls == "unknown" and len(self.unknown_samples) < 20:
            self.unknown_samples.append(f"{tool}: {out[:200]}")
        return cls

    def state(self) -> dict[str, Any]:
        return {"per_tool": dict(self.per_tool), "unknown_samples": list(self.unknown_samples)}

    def load_state(self, data: dict[str, Any]) -> None:
        self.per_tool = Counter(data.get("per_tool", {}))
        self.unknown_samples = list(data.get("unknown_samples", []))
