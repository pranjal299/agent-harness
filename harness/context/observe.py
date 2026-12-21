"""Observational memory (Mastra, LongMemEval): an observer turns older turns into dated, prioritized notes early,
before the context is near full, and a reflector merges the notes when the log grows. The log sits in the first
message, so between observations the prefix is stable and cached. Owned by the context workstream."""
from __future__ import annotations

from typing import TYPE_CHECKING

from harness import tokens
from harness.context import heldvalues, userturns
from harness.tools import meta
from harness.types import Message, ModelRequest
from harness.context.fences import wrap
from harness.context.flags import READ_LEDGER, SUMMARY_PROVENANCE, param

if TYPE_CHECKING:  # pragma: no cover
    from harness.agent import Agent

OBSERVE_SYSTEM = """You are the observer for an agent's working history. Turn the span below into observations,
one per line, oldest first, each as `- [HIGH|MED|LOW] step N: ...`. HIGH: facts the task needs (exact values,
paths, identifiers, error messages), constraints, decisions. MED: what was done and whether it worked. LOW:
context that may help later. Keep exact strings; do not restate the task; end with one line `- [HIGH] next: ...`
saying what remains."""

OBS_ATTRS = 'source="model-written from earlier turns; not the user\'s words"'

REFLECT_SYSTEM = """You are the reflector for an agent's observation log. Merge the log below into a shorter log in
the same format: keep every HIGH fact and the latest `next` line, merge repeated MED lines, drop LOW lines that
no longer matter. Keep exact strings."""


def _call(agent: "Agent", system: str, text: str) -> str:
    req = ModelRequest(system=system, messages=[Message("user", text)], tools=[], purpose="compact", max_tokens=3000)
    budget = int(agent.config.context_window * 0.9) * 4
    if len(text) > budget:
        req.messages = [Message("user", text[-budget:])]
    resp = agent.complete(req)  # core retry layer
    u = agent.cache.account(req)
    u.output_tokens = resp.usage.output_tokens
    agent.usage.add(u)
    return resp.text.strip()


def _tail_start(agent: "Agent") -> int:
    keep = agent.config.compaction_keep_last
    i = max(1, len(agent.messages) - keep)
    while i < len(agent.messages) and agent.messages[i].role != "assistant":
        i += 1
    return i


def due(agent: "Agent") -> bool:
    """Observe once the unobserved span before the recent tail passes a share of the compaction trigger."""
    cfg = agent.config
    span = agent.messages[1:_tail_start(agent)]
    if not span:
        return False
    n = sum(tokens.count(m.text()) for m in span)
    return n > float(param(cfg, "observe_trigger_frac")) * cfg.compaction_trigger * cfg.context_window


def observe(agent: "Agent") -> None:
    cfg = agent.config
    tail_start = _tail_start(agent)
    span = agent.messages[1:tail_start]
    first = agent.messages[0]
    log: list[str] = list(first.meta.get("observations", []))
    if span:
        step = first.meta.get("observed_turns", 0)
        provenance = cfg.on(SUMMARY_PROVENANCE)
        if provenance:
            from harness.context.manager import PROVENANCE_NOTE, transcript
            history, system = transcript(agent, span), OBSERVE_SYSTEM + "\n\n" + PROVENANCE_NOTE
        else:
            history = "\n\n".join(f"[{m.role}{':' + m.name if m.name else ''}] {m.text()}" for m in span)
            system = OBSERVE_SYSTEM
        obs = _call(agent, system, history)
        if provenance and param(cfg, "check_user_claims"):
            from harness.context import claims
            obs = claims.check(agent, obs)
        log.append(f"Observed after turn {step + sum(1 for m in span if m.role == 'assistant')}:\n" + obs)
        agent.stats["observations"] = agent.stats.get("observations", 0) + 1
    if tokens.count("\n".join(log)) > int(param(cfg, "reflect_tokens")):
        log = ["Reflected log:\n" + _call(agent, REFLECT_SYSTEM, "\n\n".join(log))]
        agent.stats["reflections"] = agent.stats.get("reflections", 0) + 1
    agent.cache.reset()
    earlier = list(first.meta.get("read_files", []))
    now = [m.meta.get("args", {}).get("path") for m in agent.messages
           if m.name == "read_file" and m.meta.get("args") and not m.meta.get("error")]
    ledger = [p for p in dict.fromkeys(earlier + now) if p][-int(param(cfg, "read_ledger_max")):]
    parts = [userturns.opening(agent),
             "[harness] Older turns were turned into observations (oldest first); the recent turns follow as they were.",
             wrap(agent, "observations", "\n\n".join(log), OBS_ATTRS) if cfg.on(SUMMARY_PROVENANCE) else "\n\n".join(log)]
    if agent.ctx.todos:
        parts.append("Todo list:\n" + meta.render_todos(agent.ctx.todos))
    if cfg.notes_memory and agent.ctx.notes_path.exists():
        parts.append("Your notes:\n" + heldvalues.notes_block(agent))
    if cfg.on(READ_LEDGER) and ledger:
        parts.append("Files already read this session (their facts are in the summary or your notes; re-read one only "
                     "if a fact you need is missing): " + ", ".join(ledger))
    turns = first.meta.get("observed_turns", 0) + sum(1 for m in span if m.role == "assistant")
    agent.messages = [Message("user", "\n\n".join(parts),
                              meta={"observations": log, "read_files": ledger, "observed_turns": turns,
                                    "summary": "\n\n".join(log)})] + agent.messages[tail_start:]
