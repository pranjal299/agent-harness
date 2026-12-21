"""tool_subset: offer a fixed, smaller tool list picked from what earlier runs called (tools round 107).

From the lead's intake 33 ("a usage-based tool subset arm"), after Specialization by Subtraction (CUHK,
arXiv 2612.08852): a deployment usually calls a few of the tools it offers, and every offered tool's schema is
paid for on every request. The paper picks a static subset from call records plus dependencies, adopts it only
if development runs get cheaper with no repeated regression, then freezes it (Haiku 5.5 Terminal-Bench charges
-24.2% at equal completion; removing a needed tool cost more than it saved).

The flag does nothing until `tool_subset.keep` (a list of names or globs) is set. Then every tool not in the
list is left out of the offered list for the whole run (one fixed list, so the prompt cache is not broken), and
a call to a left-out tool is refused with the list of offered tools. `finish` is always kept. Catalog tools
behind tool search are untouched: they are already not offered.

Helpers for picking the list:
    calls_from(records)      count calls per tool from run records (dicts with a "calls" mapping)
    pick(counts, deps, ...)  tools called at least `min_calls` times, plus the tools they depend on
    adopt(full, subset)      the paper's rule: cheaper on development runs and no task that full solved lost
"""
from __future__ import annotations

import fnmatch
from collections import Counter

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag(
    "tool_subset",
    "Offer only the tools in tool_subset.keep (picked from earlier runs' calls), one fixed list per run; "
    "inert until a list is set",
    area="tools",
)
ALWAYS = ("finish",)
# A tool whose use needs another: editing is refused on a file the run has not read.
DEPS = {"edit_file": ("read_file",), "undo_edit": ("edit_file",), "spawn_subagents": ("spawn_subagent",),
        "call_tool": ("search_tools",), "read_notes": ("note",)}


def calls_from(records) -> Counter:
    c: Counter = Counter()
    for r in records:
        c.update(r.get("calls", {}))
    return c


def pick(counts, deps=None, min_calls: int = 1, always=ALWAYS) -> list[str]:
    deps = DEPS if deps is None else deps
    keep = {n for n, k in counts.items() if k >= min_calls} | set(always)
    todo = list(keep)
    while todo:
        for d in deps.get(todo.pop(), ()):
            if d not in keep:
                keep.add(d)
                todo.append(d)
    return sorted(keep)


def adopt(full: list[dict], subset: list[dict]) -> tuple[bool, str]:
    """Each list holds one dict per development episode, same order: {"task", "success", "cost"}."""
    lost = [f["task"] for f, s in zip(full, subset) if f["success"] and not s["success"]]
    cf, cs = sum(f["cost"] for f in full), sum(s["cost"] for s in subset)
    if lost:
        return False, f"lost {len(lost)} task(s) full solved: {', '.join(lost[:5])}"
    if cs >= cf:
        return False, f"not cheaper ({cs:.3f} vs {cf:.3f})"
    return True, f"cost {cf:.3f} -> {cs:.3f} ({(cs - cf) / cf:+.1%}), no task lost"


@register(FLAG)
class ToolSubset(Middleware):
    def __init__(self, agent) -> None:
        keep = agent.config.extra.get("tool_subset.keep")
        if isinstance(keep, str):
            keep = [k.strip() for k in keep.split(",") if k.strip()]
        self.keep = list(keep) if keep else []
        self.hidden: list[str] = []

    def _kept(self, name: str) -> bool:
        return name in ALWAYS or any(fnmatch.fnmatchcase(name, k) for k in self.keep)

    def on_start(self, agent) -> None:
        if not self.keep:
            return
        reg = agent.registry
        self.hidden = sorted(t.name for t in reg.all() if not t.deferred and not self._kept(t.name))
        reg.hidden = set(self.hidden)
        agent.stats["tools_left_out"] = len(self.hidden)

    def before_tool(self, agent, call):
        if self.hidden and call.name in agent.registry.hidden:
            agent.stats["left_out_tool_calls"] = agent.stats.get("left_out_tool_calls", 0) + 1
            offered = ", ".join(t.name for t in agent.registry.visible())
            return f"Error: {call.name} is not offered in this setup.\nUse one of: {offered}."
        return None
