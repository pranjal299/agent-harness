"""Context management: clearing old tool results and compaction. Owned by the context workstream.

Functions take the Agent so they can read config, messages, stats and the cache simulator.
"""
from __future__ import annotations

import json
from typing import TYPE_CHECKING

from harness import tokens
from harness.tools import meta
from harness import prompts
from harness.types import Message, ModelRequest

if TYPE_CHECKING:  # pragma: no cover
    from harness.agent import Agent


def manage(agent: "Agent") -> None:
    cfg = agent.config
    n = agent.context_tokens()
    if cfg.compaction and n > cfg.compaction_trigger * cfg.context_window:
        compact(agent)
        return
    if cfg.clear_old_tool_results and n > cfg.clear_trigger_tokens:
        clear_old_results(agent)

def clear_old_results(agent: "Agent") -> None:
    tool_idx = [i for i, m in enumerate(agent.messages) if m.role == "tool"]
    cleared = 0
    for i in tool_idx[: -agent.config.clear_keep_last or None]:
        m = agent.messages[i]
        if m.meta.get("cleared") or tokens.count(m.content) < 100:
            continue
        args = json.dumps(m.meta.get("args", {}), sort_keys=True)[:160]
        where = f" Full output was saved to {m.meta['spill']}." if m.meta.get("spill") else ""
        m.content = f"[cleared to save context: output of {m.name}({args}).{where} Re-run the call if you need it again.]"
        m.meta["cleared"] = True
        cleared += 1
    if cleared:
        agent.stats["clears"] += 1

def compact(agent: "Agent") -> None:
    agent.stats["compactions"] += 1
    history = "\n\n".join(f"[{m.role}{':' + m.name if m.name else ''}] {m.text()}" for m in agent.messages)
    req = ModelRequest(system=prompts.COMPACT_SYSTEM, messages=[Message("user", history)], tools=[],
                       purpose="compact", max_tokens=4000)
    # The summary call itself can be too large; keep its input to the window.
    budget = int(agent.config.context_window * 0.9) * 4
    if len(history) > budget:
        req.messages = [Message("user", history[-budget:])]
    resp = agent.model.complete(req)
    u = agent.cache.account(req)
    u.output_tokens = resp.usage.output_tokens
    agent.usage.add(u)
    agent.cache.reset()
    keep = agent.config.compaction_keep_last
    tail_start = max(1, len(agent.messages) - keep)
    while tail_start < len(agent.messages) and agent.messages[tail_start].role != "assistant":
        tail_start += 1
    tail = agent.messages[tail_start:]
    recent_files = list(dict.fromkeys(reversed([m.meta.get("args", {}).get("path") for m in agent.messages
                                                if m.name == "read_file" and m.meta.get("args")])))[:5]
    parts = [agent._initial_user_message(agent.task_prompt), "[harness] Earlier context was compacted. Summary of work so far:", resp.text]
    if agent.ctx.todos:
        parts.append("Todo list:\n" + meta.render_todos(agent.ctx.todos))
    if agent.config.notes_memory and agent.ctx.notes_path.exists():
        parts.append("Your notes:\n" + agent.ctx.notes_path.read_text())
    if recent_files:
        parts.append("Recently read files: " + ", ".join(p for p in recent_files if p))
    agent.messages = [Message("user", "\n\n".join(parts))] + tail
