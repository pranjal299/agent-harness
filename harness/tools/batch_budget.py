"""A token budget for all the tool results of one turn (tools round 48).

Each tool result is capped on its own (tool_output_cap_tokens, 2,000 by default), but a model that fans out
(twelve read_file or grep calls in one turn, which parallel read-only calls make cheap) can still add tens of
thousands of tokens in a single step. Those tokens stay in the history and are paid again on every later
turn until compaction. Claude Code and other harnesses keep a per-message aggregate cap beside the per-result
one for this reason (Arize's cross-harness reading, Dec 2026).

With the flag on, before the next model call the harness adds up the results of the turn that just ran. When
they pass cfg.extra["tool_batch_budget.tokens"] (default 10,000), it shares the budget out by water filling:
results smaller than the fair share keep all of their text, and the largest ones are cut to what is left,
never below cfg.extra["tool_batch_budget.floor"] (default 300) tokens each. A cut result keeps its head
(cut at a line break), its untrusted-data fence, and a line saying where the full text is: the file the core
already saved it to when it passed the single-result cap, or a new file under .harness/spill/. The model can
read or grep that file. Error results are never cut.

The change is made once, before the results are first sent, so the prompt prefix stays the same on every
later turn (no cache break). The cut is deterministic: it depends on the sizes, not on which parallel call
finished first.

Stats: batch_budget_turns (turns over budget), batch_budget_cuts (results cut), batch_budget_saved_tokens.
"""
from __future__ import annotations

import re

from .. import tokens
from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("tool_batch_budget", "Cap the tool results of one turn at a shared token budget (default "
                     "10,000): small results stay whole, the largest are cut to a fair share with the full text in "
                     "a file, decided once before the results are first sent", area="tools")

_FENCE_OPEN = re.compile(r"\A(<untrusted-data[^>\n]*>\n)")
_FENCE_CLOSE = re.compile(r"(\n</untrusted-data[^>\n]*>)\Z")
_CORE_NOTE = re.compile(r"\n\[output truncated: \d+ tokens total.*\Z", re.S)


def allowances(sizes: list[int], budget: int, floor: int) -> list[int]:
    """Water filling: the largest k results share what the others leave, each at least `floor`."""
    if sum(sizes) <= budget:
        return list(sizes)
    order = sorted(range(len(sizes)), key=lambda i: sizes[i])
    out = list(sizes)
    left, n = budget, len(sizes)
    for rank, i in enumerate(order):
        share = left // (n - rank)
        if sizes[i] <= share:
            left -= sizes[i]
            continue
        for j in order[rank:]:  # every remaining result is at least this big: all get the same share
            out[j] = max(floor, min(sizes[j], share))
        break
    return out


def _split_fence(text: str) -> tuple[str, str, str]:
    head = _FENCE_OPEN.match(text)
    tail = _FENCE_CLOSE.search(text)
    if head and tail and head.end() <= tail.start():
        return head.group(1), text[head.end():tail.start()], tail.group(1)
    return "", text, ""


def _cut(body: str, keep_tokens: int) -> str:
    head = body[: keep_tokens * 4]
    nl = head.rfind("\n")
    if nl > len(head) * 0.5:
        head = head[:nl]
    return head


@register(FLAG)
class BatchBudget(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self._done: set[str] = set()  # tool_call_ids already judged, so a result is changed at most once

    def before_turn(self, agent) -> None:
        msgs = agent.messages
        start = len(msgs)
        while start > 0 and msgs[start - 1].role == "tool":
            start -= 1
        batch = [m for m in msgs[start:] if m.tool_call_id not in self._done]
        if not batch:
            return
        for m in batch:
            self._done.add(m.tool_call_id or f"#{id(m)}")
        cutable = [m for m in batch if not m.meta.get("error")]
        if len(cutable) < 2:
            return  # one result is the single-result cap's job
        budget = int(agent.config.extra.get("tool_batch_budget.tokens", 10000))
        floor = int(agent.config.extra.get("tool_batch_budget.floor", 300))
        errors = sum(tokens.count(m.content) for m in batch if m.meta.get("error"))
        sizes = [tokens.count(m.content) for m in cutable]
        total = sum(sizes) + errors
        if total <= budget:
            return
        allow = allowances(sizes, max(budget - errors, floor * len(cutable)), floor)
        cuts = 0
        saved = 0
        for m, size, keep in zip(cutable, sizes, allow):
            if keep >= size:
                continue
            new = self._shrink(agent, m, keep, total, budget)
            saved += size - tokens.count(new)
            m.content = new
            cuts += 1
        if cuts:
            st = agent.stats
            st["batch_budget_turns"] = st.get("batch_budget_turns", 0) + 1
            st["batch_budget_cuts"] = st.get("batch_budget_cuts", 0) + cuts
            st["batch_budget_saved_tokens"] = st.get("batch_budget_saved_tokens", 0) + saved

    def _shrink(self, agent, m, keep: int, total: int, budget: int) -> str:
        opening, body, closing = _split_fence(m.content)
        rel = m.meta.get("spill")
        if rel:  # the core already saved the full output; drop its own note, ours says where it is
            body = _CORE_NOTE.sub("", body)
        else:
            ctx = agent.ctx
            ctx.spill_counter += 1
            p = ctx.state_dir / "spill" / f"{m.name or 'tool'}_{ctx.spill_counter}.txt"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
            ctx.read_state[str(p.resolve())] = ctx.digest(p)
            rel = ctx.rel(p.resolve())
            m.meta["spill"] = rel
        note_tokens = 60
        head = _cut(body, max(1, keep - note_tokens - tokens.count(opening + closing)))
        return (f"{opening}{head}{closing}\n[harness] This turn's tool results came to {total} tokens, over the "
                f"{budget}-token budget for one turn, so this one is cut to its first part. Full text: {rel} "
                "(read_file with offset/limit, or grep it).")
