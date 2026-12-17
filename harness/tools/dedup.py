"""Repeated tool output becomes a pointer to the copy already in context (flag result_dedup, tools round 75).

An agent re-reads a file it read ten steps ago, re-runs `git status`, polls a build, re-runs a test suite that
fails the same way. Each time the whole output goes into the context again, and every later request pays for
it again (the HarnessTax and Agency papers in the ideas log: tool output is most of an agent's input tokens,
and mechanical, lossless output compaction alone gave a 0.95 cost ratio in Agency's ablation, with exact-match
dedup and line pointers among its parts). Claude Code answers a re-read of an unchanged file with a short
"unchanged" note for the same reason.

This middleware is the whole-output, lossless part of that idea. After a successful tool call whose final
result (after every other middleware) is at least `result_dedup.min_chars` (default 400) long, it looks for an
earlier tool result in the conversation with the same text. Only a result that is still there, word for word,
counts: the earlier message must still begin with exactly that text (a status footer or a harness note added
after it is fine), so a result that context management has since cleared, evicted, spilled or summarized
away is never pointed at; the new call then gets its full output and becomes the copy later calls point to.
When there is such a copy, the new result is replaced by one short line:

    [harness] Same output as your earlier bash call (id c7, 212 lines), which is still above;
    nothing in it changed.

Volatile values the loop detector already ignores (durations, timestamps) are ignored here too, and the line
then says "apart from timings". Nothing else is treated as equal: two results that differ in one character
are both kept whole. A line-level pointer scheme (Agency's "line pointers") is left out on purpose: a model
that edits files needs the exact text in one place, not stitched from pointers.

What it does not change: the tool still runs (read_state, receipts, ledgers all see the real call), errors
are never folded, and parallel calls in one batch never point at each other (the earlier one is not in the
context yet). The loop detector sees the pointer line instead of the output; for a call repeated with the same
arguments the line is the same each time, so the detector still fires, one call later than it would on full
outputs (docs/proposals/tools-round75.md has the lead note).

Stats: dedup_hits, dedup_chars_saved.
"""
from __future__ import annotations

import hashlib
import json
import threading

from ..config import register_flag
from ..loop import normalize_observation
from ..middleware import Middleware, register

FLAG = register_flag("result_dedup", "Replace a tool result that repeats one still in the context, word for word "
                     "(timings aside), with a one-line pointer to it", area="tools")

MARK = "[harness] Same output as your earlier"


def _sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", "surrogatepass")).hexdigest()


def _args_brief(args: dict, limit: int = 60) -> str:
    s = json.dumps(args, sort_keys=True, default=str)
    return s if len(s) <= limit else s[:limit - 1] + "…"


@register(FLAG)
class ResultDedup(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        extra = agent.config.extra or {}
        self.min_chars = int(extra.get("result_dedup.min_chars", 400))
        self.lock = threading.Lock()
        # normalized sha -> list of [call_id, raw_sha, raw_len, name, args_sig], oldest first
        self.seen: dict[str, list[list]] = {}

    def _still_there(self, agent, call_id: str, raw_sha: str, raw_len: int) -> bool:
        for m in reversed(agent.messages):
            if m.role == "tool" and m.tool_call_id == call_id:
                c = m.content if isinstance(m.content, str) else ""
                return len(c) >= raw_len and _sha(c[:raw_len]) == raw_sha
        return False

    def after_tool(self, agent, call, out, is_error):
        if is_error or not isinstance(out, str):
            return None
        with self.lock:
            if len(out) < self.min_chars or out.startswith(MARK):
                return None
            norm = normalize_observation(out)
            key = _sha(norm)
            raw_sha = _sha(out)
            sig = call.name + ":" + _sha(json.dumps(call.args, sort_keys=True, default=str))[:10]
            entries = self.seen.setdefault(key, [])
            # newest copy that is still in the context, word for word
            call._obs_key = key  # the normalized output's hash, for a loop detector that wants it (lead note)
            hit = None
            for e in reversed(entries):
                if self._still_there(agent, e[0], e[1], e[2]):
                    hit = e
                    break
            if hit is None:
                entries.append([call.id, raw_sha, len(out), call.name, sig])
                del entries[:-4]  # a few copies are enough; older ones are cleared first anyway
                return None
            call_id, h_sha, _, h_name, h_sig = hit[:5]
            lines = out.count("\n") + 1
            same_call = "" if h_sig == sig else f", {_args_brief(agent_args(agent, call_id))}"
            # no "N calls ago": the line must be the same on every repeat, or the loop detector never sees a run
            line = (f"{MARK} {h_name} call (id {call_id}{same_call}, {lines} line{'s' if lines != 1 else ''}), "
                    f"which is still above; nothing in it changed"
                    f"{'' if h_sha == raw_sha else ' apart from timings'}.")
            agent.stats["dedup_hits"] = agent.stats.get("dedup_hits", 0) + 1
            agent.stats["dedup_chars_saved"] = agent.stats.get("dedup_chars_saved", 0) + max(0, len(out) - len(line))
            return line

    def state(self):
        return {"seen": self.seen}

    def load_state(self, data):
        self.seen = {k: [list(e) for e in v] for k, v in (data.get("seen") or {}).items()}


def agent_args(agent, call_id: str) -> dict:
    for m in reversed(agent.messages):
        if m.role == "tool" and m.tool_call_id == call_id:
            return (m.meta or {}).get("args") or {}
    return {}
