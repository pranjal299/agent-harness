"""Check what a model-written summary says the user said against the user's own messages.

Compaction laundering (arXiv 2610.29869): an instruction in a tool result comes back from compaction as "the
user asked ...". summary_provenance marks sources in the summarizer's input; this checks its output. A
sentence that attributes something to the user is supported when its content words (or its quoted text)
appear in one of the user's own prompts; otherwise it is marked in place, never deleted, so a fact is not lost
to a false alarm.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from harness.agent import Agent

CLAIM = re.compile(
    r"\b(?:the\s+)?user(?:'s)?\s+(?:said|says|asked|asks|wants?|wanted|requested|requests?|instructed|instructions?|"
    r"told|ruled|rules?|prefers?|preferred|preferences?|insisted|required|requires|requirements?|wrote|added|"
    r"specified|demanded|expects?|expected|constraints?)\b|\b(?:per|from|by)\s+the\s+user\b",
    re.I)
MARK = " [harness: not found in the user's messages; it may come from a tool output]"
STOP = frozenset("""that this with from have will would should must they them their there then than when what which
into onto your yours also only just been were being does done make made each every other some such very more most
user user's said says asked wants wanted requested request instructed told ruled rule rules prefers preferred
insisted required requires wrote added specified always never please""".split())


def prompts(agent: "Agent") -> list[str]:
    """The user's own messages this session: what any prompt-recording middleware kept, plus the current one."""
    out: list[str] = []
    for m in getattr(agent, "middleware", []):
        for p in getattr(m, "prompts", []) or []:
            if isinstance(p, str) and p not in out:
                out.append(p)
    if agent.task_prompt and agent.task_prompt not in out:
        out.append(agent.task_prompt)
    return out


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9][a-z0-9_./-]{3,}", text.lower()) if w not in STOP]


def supported(sentence: str, user_text: str) -> bool:
    low = " ".join(user_text.lower().split())
    quoted = re.findall(r"[\"“']([^\"”']{6,})[\"”']", sentence)
    if quoted:
        return all(" ".join(q.lower().split()) in low for q in quoted)
    words = _words(CLAIM.sub(" ", sentence))
    if not words:
        return True  # nothing checkable ("as the user asked.")
    have = set(_words(user_text))
    return sum(w in have for w in words) / len(words) >= 0.6


def check(agent: "Agent", text: str) -> str:
    """Mark each sentence of `text` that attributes something to the user without support in their messages."""
    if not text or not CLAIM.search(text):
        return text
    user_text = "\n".join(prompts(agent))
    parts = re.split(r"(?<=[.!?])(\s+)|(\n)", text)
    out, flagged = [], 0
    for p in parts:
        if p is None:
            continue
        if p.strip() and CLAIM.search(p) and not supported(p, user_text):
            p = p.rstrip() + MARK
            flagged += 1
        out.append(p)
    if flagged:
        agent.stats["user_claims_flagged"] = agent.stats.get("user_claims_flagged", 0) + flagged
    return "".join(out)
