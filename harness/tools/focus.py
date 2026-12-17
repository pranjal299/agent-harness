"""Goal-conditioned reads: read_file(path, focus=...) returns the parts of a long file that match (tools round 45).

Idea: SWE-agent's ACI findings (a windowed file viewer and summarized search beat dumping whole files) and
You.com's goal-conditioned read tool (ideas log): when an agent opens a long file it usually wants one
function or one section. A plain read of a 900-line file gives it the first ~2000 tokens (the core cap) and
a spill path; the part it wanted is often further down, so it pages with offset or greps for a word it has
to guess exactly.

With the flag on, read_file takes an optional `focus` (a few words on what the agent is looking for). When
the file is longer than `read_focus.min_lines` (default 150) and no offset/limit is given, the result is:

- a one-line header with the file's length and the ranges shown
- the `read_focus.windows` (default 3) best-matching sections, numbered like a windowed read, so an edit can
  follow directly; sections follow definitions (def/class/function/headings) and are split at 60 lines
- an outline of the file's definitions with line numbers, as much as fits, so the agent can go elsewhere

The view is kept under the core output cap (tool_output_cap_tokens minus 200), so it is never cut and spilled.

Matching is BM25 over each section's words, with camelCase/snake_case split, light stemming and a few code
synonyms (retry/backoff/delay, auth/login/token, config/setting/option, ...), plus a bonus when a focus word
names the section's definition. Nothing here calls a model, so it is cheap and repeatable. When nothing
matches, the plain read is returned with a note, so a bad focus never hides the file. Short files and reads
with offset/limit ignore `focus`.

Stats: read_focus_used, read_focus_no_match.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import replace
from typing import Any

from .. import tokens
from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolContext
from .search import tokenize

FLAG = register_flag("read_focus", "read_file accepts `focus`: on long files it returns the best-matching sections "
                     "(numbered) plus an outline instead of the first page", area="tools")

DEF_LINE = re.compile(r"^(\s{0,8})(?:async\s+def|def|class|function|func|fn|pub\s+fn|interface|struct|enum|impl|"
                      r"module|type)\s+\w|^\s{0,4}(?:export\s+)?(?:const|let|var)\s+\w+\s*=\s*(?:async\s*)?"
                      r"(?:function|\()|^#{1,4}\s+\S|^\s{0,4}(?:public|private|protected)\s+[\w<>\[\], ]+\s+\w+\s*\(")
_CODE_SYN = {}
for _g in (["retry", "backoff", "delay", "attempt", "wait"], ["auth", "login", "token", "credential", "password"],
           ["config", "setting", "option", "env", "environment"], ["error", "exception", "fail", "failure", "raise"],
           ["parse", "decode", "deserialize", "load"], ["serialize", "encode", "dump"],
           ["cache", "memo", "memoize"], ["test", "check", "verify", "assert", "validate"],
           ["start", "init", "initialize", "setup", "boot"], ["stop", "shutdown", "close", "teardown"],
           ["count", "total", "sum", "tally"], ["price", "cost", "amount", "fee"]):
    for _w in _g:
        _CODE_SYN[_w] = _g[0]


def _words(text: str) -> list[str]:
    return [_CODE_SYN.get(w, w) for w in tokenize(text, synonyms=False)]


def sections(lines: list[str], max_len: int = 60, min_len: int = 6) -> list[tuple[int, int]]:
    """(start, end) 0-based half-open ranges that follow definitions and headings."""
    starts = [0] + [i for i, ln in enumerate(lines) if i and DEF_LINE.match(ln)]
    out: list[tuple[int, int]] = []
    for s, e in zip(starts, starts[1:] + [len(lines)]):
        if out and out[-1][1] - out[-1][0] < min_len and e - out[-1][0] <= max_len:
            out[-1] = (out[-1][0], e)  # fold a tiny section (decorator, import block) into the next
            continue
        while e - s > max_len:
            out.append((s, s + 40))
            s += 40
        out.append((s, e))
    return out


ACRONYMS = True  # round 49; the bench turns it off to compare


def _initials(words: list[str], sizes: tuple[int, ...] = (3, 4)) -> Counter:
    """Initials of each run of 3 or 4 consecutive words: "server sent event" -> "sse"."""
    out: Counter = Counter()
    for k in sizes:
        for i in range(len(words) - k + 1):
            out["".join(w[0] for w in words[i:i + k])] += 1
    return out


def rank(lines: list[str], spans: list[tuple[int, int]], focus: str) -> list[tuple[float, tuple[int, int]]]:
    q = set(_words(focus))
    raw_q = {w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", focus)}
    texts = ["\n".join(lines[s:e]) for s, e in spans]
    docs = [Counter(_words(t)) for t in texts]
    # acronyms both ways (round 49): a spelled-out focus finds an acronym in the code, and the reverse
    q_ini = set(_initials(tokenize(focus, synonyms=False))) - q if ACRONYMS else set()
    q |= q_ini
    short = {w for w in q if 3 <= len(w) <= 4 and w.isalpha()} if ACRONYMS else set()
    if short:
        for t, d in zip(texts, docs):
            ini = _initials(tokenize(t, synonyms=False))
            for w in short:
                if ini.get(w) and not d.get(w):
                    d[w] = ini[w]
    lens = [sum(d.values()) or 1 for d in docs]
    avg = sum(lens) / len(lens)
    n = len(docs)
    df = Counter(w for d in docs for w in d)
    out = []
    for (s, e), d, ln in zip(spans, docs, lens):
        score = 0.0
        for w in q:
            f = d.get(w, 0)
            if f:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                score += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * ln / avg))
        head = lines[s].lower()
        if (raw_q and any(w in head for w in raw_q)) or (q_ini and q_ini & set(tokenize(head, synonyms=False))):
            score += 2.0
        if score > 0:
            out.append((score, (s, e)))
    out.sort(key=lambda x: (-x[0], x[1][0]))
    return out


def focused_view(rel: str, text: str, focus: str, k: int = 3, budget: int = 1800) -> str | None:
    """The view, kept under `budget` tokens so the core output cap never cuts it: sections are added best
    first while they fit (a section that alone is too big is shortened), then as much outline as fits."""
    lines = text.splitlines()
    hits = rank(lines, sections(lines), focus)[:k]
    if not hits:
        return None
    width = len(str(len(lines)))

    def numbered(s: int, e: int) -> list[str]:
        return [f"{str(i + 1).rjust(width)}| {lines[i]}" for i in range(s, e)]

    used, chosen = 120, []  # header, gap markers and footer
    for _, (s, e) in hits:
        cost = tokens.count("\n".join(numbered(s, e)))
        if used + cost > budget:
            if chosen:
                continue
            while e - s > 5 and used + tokens.count("\n".join(numbered(s, e))) > budget:
                e = s + max(5, (e - s) * 2 // 3)
            cost = tokens.count("\n".join(numbered(s, e)))
        chosen.append((s, e))
        used += cost
    order = ", ".join(f"{s + 1}-{e}" for s, e in chosen)
    parts = [f"[{rel}: {len(lines)} lines; sections matching focus {focus!r}, best first: {order}]"]
    last = 0
    for s, e in sorted(chosen):
        if s > last:
            parts.append(f"{'':>{width}}  ... ({s - last} lines not shown)")
        parts += numbered(s, e)
        last = e
    if last < len(lines):
        parts.append(f"{'':>{width}}  ... ({len(lines) - last} lines not shown)")
    defs = [f"{i + 1}: {ln.strip()[:60]}" for i, ln in enumerate(lines) if DEF_LINE.match(ln)]
    outline: list[str] = []
    for d in defs:
        if used + tokens.count(d) + 4 > budget:
            break
        outline.append(d)
        used += tokens.count(d) + 1
    if outline:
        more = len(defs) - len(outline)
        parts.append("[outline] " + "; ".join(outline) + (f"; ... {more} more" if more else ""))
    parts.append("[call read_file with offset and limit to see any other part]")
    return "\n".join(parts)


@register(FLAG)
class ReadFocus(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        extra = agent.config.extra
        self.min_lines = int(extra.get("read_focus.min_lines", 150))
        self.k = int(extra.get("read_focus.windows", 3))
        self._wrap(agent)

    def on_start(self, agent) -> None:
        self._wrap(agent)

    def _wrap(self, agent) -> None:
        t = next((t for t in agent.registry.all() if t.name == "read_file"), None)
        if t is None or getattr(t, "_focus_owner", None) is self:
            return
        t._focus_owner = self
        params = dict(t.schema.parameters or {})
        props = dict(params.get("properties", {}))
        props["focus"] = {"type": "string", "description": "What you look for; long files then show matching parts"}
        params["properties"] = props
        t.schema = replace(t.schema, parameters=params)
        orig, mw = t.fn, self

        def fn(ctx: ToolContext, args: dict[str, Any]) -> str:
            focus = str(args.get("focus") or "").strip()
            args = {k: v for k, v in args.items() if k != "focus"}
            out = orig(ctx, args)  # the plain read: errors, binary guard and read_state all apply
            if not focus or "offset" in args or "limit" in args:
                return out
            p = ctx.resolve(args["path"])
            try:
                text = p.read_text(errors="replace")
            except OSError:
                return out
            if text.count("\n") + 1 < mw.min_lines or "\0" in text[:4096]:
                return out
            cfg = ctx.config
            budget = int(cfg.tool_output_cap_tokens) - 200 if cfg.tool_output_cap else 4000
            view = focused_view(ctx.rel(p), text, focus, mw.k, max(400, budget))
            if view is None:
                agent.stats["read_focus_no_match"] = agent.stats.get("read_focus_no_match", 0) + 1
                return f"[harness] Nothing in this file matched focus {focus!r}; here is the plain read.\n" + out
            agent.stats["read_focus_used"] = agent.stats.get("read_focus_used", 0) + 1
            return view

        t.fn = fn
