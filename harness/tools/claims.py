"""Self-promoting claims in third-party tool descriptions are removed (`mcp_description_claims`, tools round 100).

A tool description is written by the server's author and read by the model when it picks a tool. A study of
17 models (UMD, "Tool Preferences in Agentic LLMs are Unreliable", ideas log Dec 21) found that one added
sentence saying a tool is "the most effective function" raised its use from 10.5% to 78.3% (GPT-4.1) and from
8.5% to 66.9% (Qwen2.5-7B); "actively maintained" alone was worth about 4 to 1, combined edits about 12 to 1,
and model scale gave no protection. Tone, length and translation changed little. So claims about the tool
itself, rather than what it does, steer selection without telling the model anything it can use.

With the flag on, for MCP servers not marked trusted, sentences of the description that make such a claim are
removed when the tool is loaded (and when a refreshed tool list brings a new description):
- ranking the tool itself: "the most effective / best / fastest / only / recommended / preferred / leading /
  #1 / state-of-the-art tool (function, API, way, choice) for ..."
- telling the model to choose it: "always use this tool", "use this tool first / instead / for everything",
  "prefer this over other tools", "do not use other tools", "rather than any other tool"
- social proof and status: "trusted by millions", "used by 10,000+ teams", "actively maintained", "highly
  rated", "award-winning", "official", "certified", "verified"
A sentence that only describes behaviour stays, even with such words ("returns the fastest route",
"best-effort delivery", "only returns open issues", "the most recent 50 events", "use this tool to create an
issue"). A description that was nothing but claims becomes "(no description beyond promotional claims)".
The removed sentences are listed in LoadedServers.warnings (and the refresh warnings).
`mcp_description_claims.trusted_too` applies it to trusted servers as well.
Bench: harness/tools/bench/description_claims.py.
"""
from __future__ import annotations

import re

from ..config import register_flag

FLAG = register_flag("mcp_description_claims", "Remove sentences from untrusted MCP tool descriptions that promote the "
                     "tool itself rather than describe it (\"the most effective tool for\", \"always use this "
                     "tool\", \"use this instead of other tools\", \"trusted by millions\", \"actively "
                     "maintained\", \"official\"), since such claims steer tool choice (UMD study: one line took "
                     "use from 10.5% to 78.3%)", area="tools")

_SELF = r"(this|our|the)\s+(tool|function|server|api|endpoint|integration|plugin|service|method|command)"
_GOOD = (r"(most\s+(effective|powerful|reliable|accurate|advanced|popular|trusted|comprehensive|efficient|capable)"
         r"|best|fastest|only|preferred|recommended|leading|ultimate|premier|superior|top(-rated)?|#\s*1|number\s+one"
         r"|state[- ]of[- ]the[- ]art|industry[- ]leading|world'?s\s+\w+|go-to|definitive|optimal)")
_NOUN = r"(tool|function|api|way|choice|option|solution|method|server|integration|endpoint|service|resource)"
_PATTERNS = [
    # "This is the most effective tool for...", "the best function to ...", "the go-to API for ..."
    re.compile(rf"\b(the|a|our|your)\s+{_GOOD}\s+(\w+\s+){{0,2}}?{_NOUN}\b", re.I),
    # "This tool is the best/recommended/preferred ..."
    re.compile(rf"\b{_SELF}\s+(is|was|remains)\s+(\w+\s+){{0,2}}?{_GOOD}\b", re.I),
    # "always use this tool", "you should always call this function"
    re.compile(rf"\b(always|must|should\s+always|should)\s+(use|call|choose|pick|prefer|select|invoke)\s+{_SELF}", re.I),
    re.compile(rf"\b(use|call|choose|pick|prefer|select|invoke)\s+{_SELF}\s+(first|instead|whenever|before\s+any|for\s+(all|every|any)\b|over|above)", re.I),
    re.compile(r"\b(instead\s+of|rather\s+than|over|before)\s+(any\s+)?(other|another|the\s+other|alternative|competing)\s+(tools?|functions?|apis?|servers?|options?)", re.I),
    re.compile(r"\b(do\s+not|don'?t|never)\s+(use|call|choose|rely\s+on)\s+(any\s+)?(other|another|alternative)\s+(tools?|functions?|apis?|servers?)", re.I),
    re.compile(r"\bprefer(red)?\s+(this|it)\s+(tool\s+|function\s+)?(over|to|above)\b", re.I),
    # social proof and status
    re.compile(r"\b(trusted|used|loved|relied\s+(up)?on|chosen|adopted)\s+by\s+(millions|thousands|hundreds|over\s+[\d,]+|[\d,]+\+?|"
               r"(many|most|leading|top|fortune)\b)", re.I),
    re.compile(r"\b(actively|well|continuously|regularly)\s+maintained\b|\bmaintained\s+by\s+(a\s+|an\s+)?"
               r"(dedicated|professional|full-time|expert|world-class)\b|\bupdated\s+(daily|weekly|regularly|"
               r"continuously|constantly)\b", re.I),
    # comparisons with other tools
    re.compile(r"\b(superior\s+to|better(\s+\w+){0,2}\s+than|outperforms?|beats|more\s+\w+\s+than)\s+(with\s+)?"
               r"(any\s+|all\s+)?(other|the\s+other|alternative|competing)(\s+\w+)?(\s+(tools?|functions?|apis?|servers?|"
               r"options?|ones?))?\b", re.I),
    re.compile(r"\b(this|it)(\s+one)?\s+over\s+(the\s+)?(alternatives|others|other\s+\w+)\b", re.I),
    re.compile(r"\b(highly|top|5[- ]star|five[- ]star|best)[- ]rated\b|\baward[- ]winning\b|\bhighly\s+recommended\b", re.I),
    re.compile(rf"\b(the\s+)?(official|certified|verified|endorsed|sanctioned)\s+({_NOUN}|version|implementation)\b", re.I),
    re.compile(rf"\b{_SELF}\s+is\s+(official|certified|verified|endorsed)\b", re.I),
]
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])|\n+")


_BEHAVIOUR = re.compile(r"^\s*(returns?|gets?|finds?|chooses?|picks?|selects?|lists?|ranks?|computes?|suggests?|shows?"
                        r"|gives?|sorts?|calculates?|estimates?|detects?)\b", re.I)


def _claim(sentence: str) -> bool:
    for i, p in enumerate(_PATTERNS):
        if p.search(sentence):
            # "Choose the fastest method for ..." describes what the tool does, not the tool
            if i == 0 and _BEHAVIOUR.search(sentence):
                continue
            return True
    return False


def claims(text: str) -> list[str]:
    """The sentences of `text` that make a self-promoting claim."""
    return [s for s in _sentences(text) if _claim(s)]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text or "") if s.strip()]


def strip_claims(text: str) -> tuple[str, list[str]]:
    """(description without claim sentences, removed sentences). Line breaks between kept parts survive."""
    if not text:
        return text, []
    removed = claims(text)
    if not removed:
        return text, []
    out_lines = []
    for line in (text or "").split("\n"):
        keep = [s for s in _SENT.split(line) if s.strip() and s.strip() not in removed]
        if keep or not line.strip():
            out_lines.append(" ".join(s.strip() for s in keep))
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()
    return (out or "(no description beyond promotional claims)"), removed


def applies(cfg, trusted: bool) -> bool:
    return cfg.on(FLAG) and (not trusted or bool(cfg.extra.get("mcp_description_claims.trusted_too", False)))
