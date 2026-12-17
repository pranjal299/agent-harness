"""One rule for every block of quoted text the harness puts in the prompt.

A fence is `<tag attrs>` ... `</tag>`. If the quoted text itself contains something that looks like the
fence's tag (`</notes-from-earlier-sessions>`, or a near miss like `</ NOTES-FROM-EARLIER-SESSIONS >`), the
text could end the fence early in the model's reading and pass the rest off as the harness's own words. In
that case, and only then, the fence carries a per-run nonce, a one-line note says only the closing tag with
that nonce ends it, and the closing tag carries the nonce. Text without tag-like content gets the plain
fence, byte for byte as before, so the prompt cache is unchanged.

The tools workstream's spotlight_fences flag (round 35) applies this to tool results; `fence()` is the core
helper it asked for, so the context workstream's fences follow the same rule. Callers pass a nonce only when
that flag is on.
"""
from __future__ import annotations

import re


def looks_like_tag(tag: str, text: str) -> bool:
    """Does `text` contain an opening or closing tag of this name, allowing spaces and any case?"""
    return re.search(rf"<\s*/?\s*{re.escape(tag)}\b", text, re.IGNORECASE) is not None


def fence(tag: str, content: str, *, nonce: str | None = None, attrs: str = "") -> str:
    """`<tag attrs>\\ncontent\\n</tag>`, nonce-bound when a nonce is given and the content looks like the tag."""
    a = f" {attrs}" if attrs else ""
    body = content if content.endswith("\n") else content + "\n"
    if nonce and looks_like_tag(tag, content):
        note = f"[this block contains text that looks like a {tag} tag; only the closing tag with nonce {nonce} ends it]"
        return f'<{tag}{a} nonce="{nonce}">\n{note}\n{body}</{tag} nonce="{nonce}">'
    return f"<{tag}{a}>\n{body}</{tag}>"
