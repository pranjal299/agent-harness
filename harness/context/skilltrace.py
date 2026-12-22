"""skill_trace: the skill lifecycle in run stats (Langfuse, Dec 2026: record available, requested and loaded apart).

A skill that is listed but never requested, requested under a wrong name, loaded and then cleared, or loaded
twice says something different about a run, and a pass rate alone hides which. Stats (all numbers):
skills_available, skills_inline (1 when bodies are in the system prompt), skill_requests, skill_requests_unknown,
skills_loaded (distinct), skill_reloads, skill_bodies_cleared (loaded bodies cleared or evicted by the end).
stats["skill_trace"] lists each request as [step, name, "loaded" | "unknown" | "error"]. Changes nothing the model sees.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from harness.context.flags import SKILL_TRACE
from harness.middleware import Middleware, register

if TYPE_CHECKING:
    from harness.agent import Agent


@register(SKILL_TRACE)
class SkillTrace(Middleware):
    def __init__(self, agent: "Agent | None" = None) -> None:
        self.loaded: list[str] = []

    def on_start(self, agent: "Agent") -> None:
        skills = getattr(agent, "skills", None) or {}
        if not (skills and agent.config.skills):
            return
        agent.stats["skills_available"] = len(skills)
        agent.stats["skills_inline"] = int(agent.config.skills_mode != "progressive")
        agent.stats.setdefault("skill_requests", 0)

    def after_tool(self, agent: "Agent", call, out: str, is_error: bool):
        if call.name != "load_skill":
            return None
        name = str((call.args or {}).get("name", "")) if isinstance(call.args, dict) else ""
        known = name in (getattr(agent, "skills", None) or {})
        agent.stats["skill_requests"] = agent.stats.get("skill_requests", 0) + 1
        if not known:
            agent.stats["skill_requests_unknown"] = agent.stats.get("skill_requests_unknown", 0) + 1
            what = "unknown"
        elif is_error:
            what = "error"
        else:
            what = "loaded"
            if name in self.loaded:
                agent.stats["skill_reloads"] = agent.stats.get("skill_reloads", 0) + 1
            else:
                self.loaded.append(name)
            agent.stats["skills_loaded"] = len(self.loaded)
        agent.stats.setdefault("skill_trace", []).append([agent.step, name[:60], what])
        return None

    def on_end(self, agent: "Agent", result) -> None:
        if not self.loaded:
            return
        cleared = sum(1 for m in agent.messages if m.role == "tool" and m.name == "load_skill" and m.meta.get("cleared"))
        agent.stats["skill_bodies_cleared"] = cleared
        if getattr(result, "stats", None) is not None and result.stats is not agent.stats:
            for k in ("skill_bodies_cleared",):
                result.stats[k] = agent.stats[k]

    def state(self) -> dict:
        return {"loaded": list(self.loaded)}

    def load_state(self, data: dict) -> None:
        self.loaded = list(data.get("loaded", []))
