"""Context's quoted blocks follow the core fence rule (harness/fence.py).

The bytes stay exactly as they were unless spotlight_fences is on and the quoted text looks like the block's
own tag; only then is the block nonce-bound. So the prompt cache and every earlier eval are unchanged.
"""
from __future__ import annotations

from harness.fence import fence, looks_like_tag


def wrap(agent, tag: str, text: str, attrs: str = "") -> str:
    nonce = agent._fence_nonce() if hasattr(agent, "_fence_nonce") else None
    if nonce and looks_like_tag(tag, text):
        agent.stats["fenced_with_nonce"] = agent.stats.get("fenced_with_nonce", 0) + 1
        return fence(tag, text, nonce=nonce, attrs=attrs)
    a = f" {attrs}" if attrs else ""
    return f"<{tag}{a}>\n{text}\n</{tag}>"
