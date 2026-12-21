"""Prompt-cache accounting.

Providers cache the longest *exact* prefix of a request that matches an earlier request
(Anthropic: tools -> system -> messages, with a breakpoint on the latest message;
OpenAI: automatic prefix caching). We serialize each request into ordered blocks and charge:

* cache_read  = tokens of the longest block-prefix shared with the previous request
* cache_write = remaining tokens (they become the new cached prefix)

Adapters that receive real usage numbers from the provider override this estimate.
"""
from __future__ import annotations

import hashlib
import json

from . import tokens
from .types import Message, ModelRequest, ToolSchema, Usage


def _msg_block(m: Message) -> str:
    return json.dumps(
        {
            "role": m.role,
            "content": m.content,
            "tool_calls": [
                {"id": t.id, "name": t.name, "args": t.raw_args if t.raw_args is not None else t.args}
                for t in m.tool_calls
            ],
            "tool_call_id": m.tool_call_id,
        },
        sort_keys=True,
    )


def request_blocks(req: ModelRequest) -> list[str]:
    blocks = [json.dumps(t.render(req.tool_examples), sort_keys=True) for t in req.tools]
    blocks.append("SYSTEM:" + req.system)
    blocks.extend(_msg_block(m) for m in req.messages)
    return blocks


def request_tokens(req: ModelRequest) -> int:
    return sum(tokens.count(b) for b in request_blocks(req))


def tool_tokens(tools: list[ToolSchema], with_examples: bool = True) -> int:
    return sum(tokens.count(json.dumps(t.render(with_examples), sort_keys=True)) for t in tools)


def block_labels(req: ModelRequest) -> list[str]:
    """A short label per block of request_blocks(req), for attributing cache breaks."""
    labels = ["tools"] * len(req.tools) + ["system"]
    labels.extend(f"{m.role}:{m.name}" if m.name else m.role for m in req.messages)
    return labels


class ThinkingBinding:
    """Counts reasoning a harness throws away by editing history, on models that bind each thinking block
    to the exact conversation that produced it (preserved thinking: Claude Opus 5.5, Fable 5.1/5.2 and
    others; MiniMax M2 asks for the same). A block stays valid only while everything before it is
    byte-identical to the request that generated it. Clearing or evicting an older tool result, rebuilding
    the system prompt or tool list, or keep-tail compaction invalidates every later block that is still in
    the transcript. Turns that are removed altogether are not counted: their reasoning left with them.

    Only main-loop requests (purpose "act") are observed. An assistant turn first seen in request n was
    produced by request n-1, so it is bound to request n-1's full digest. Counts are an upper bound for a
    client-side harness: provider-side context editing and compaction do not count as edits."""

    def __init__(self) -> None:
        self._bound: dict[tuple[str, int], str] = {}
        self._lost: set[tuple[str, int]] = set()
        self._prev_digest: str | None = None
        self.turns = 0          # assistant turns that carried a thinking block
        self.invalidated = 0    # of those, turns whose block a later request could no longer replay
        self.edit_requests = 0  # requests that invalidated at least one block
        # Per request, of the last RECENT assistant turns still in the transcript, how many can replay their
        # thinking. Old reasoning matters less than the reasoning behind the current step, so this says how
        # much of the loss the model would actually feel.
        self.recent_slots = 0
        self.recent_kept = 0

    RECENT = 3

    def observe(self, req: ModelRequest) -> None:
        if req.purpose != "act":
            return
        blocks = request_blocks(req)
        n_pre = len(req.tools) + 1
        h = hashlib.sha1()
        for b in blocks[:n_pre]:
            h.update(hashlib.sha1(b.encode()).digest())
        seen: dict[str, int] = {}
        new_here = 0
        order: list[tuple[str, int]] = []
        for m, b in zip(req.messages, blocks[n_pre:]):
            prefix = h.hexdigest()
            bh = hashlib.sha1(b.encode()).hexdigest()
            if m.role == "assistant":
                key = (bh, seen.get(bh, 0))
                seen[bh] = key[1] + 1
                order.append(key)
                if key not in self._lost:
                    bound = self._bound.get(key)
                    if bound is None:
                        # produced by the previous request; any other first sighting binds to what we see
                        self._bound[key] = self._prev_digest if self._prev_digest is not None else prefix
                        bound = self._bound[key]
                        self.turns += 1
                    if bound != prefix:
                        self._lost.add(key)
                        self.invalidated += 1
                        new_here += 1
            h.update(bytes.fromhex(bh))
        if new_here:
            self.edit_requests += 1
        tail = order[-self.RECENT:]
        self.recent_slots += len(tail)
        self.recent_kept += sum(k not in self._lost for k in tail)
        self._prev_digest = h.hexdigest()

    def stats(self) -> dict[str, int]:
        return {"thinking_turns": self.turns, "thinking_invalidated": self.invalidated,
                "thinking_edit_requests": self.edit_requests,
                "thinking_recent_slots": self.recent_slots, "thinking_recent_kept": self.recent_kept}


class CacheSimulator:
    """Prefix-cache estimate. `breaks` attributes re-written tokens (the new versions of blocks that
    sit where the previous request had cached blocks, paid at write price) to the first block that changed,
    e.g. {"system": 1200, "tool:read_file": 30000}. Appending new messages is not a break."""

    def __init__(self) -> None:
        self._prev: list[str] = []
        self._prev_tokens: int = 0
        self.breaks: dict[str, int] = {}
        self.last: dict = {}  # the most recent call: read, write, rewritten, and the first changed block or None
        self.thinking = ThinkingBinding()  # survives reset(): compaction is exactly what it watches

    def account(self, req: ModelRequest) -> Usage:
        self.thinking.observe(req)
        blocks = request_blocks(req)
        hashes = [hashlib.sha1(b.encode()).hexdigest() for b in blocks]
        shared = 0
        for a, b in zip(hashes, self._prev):
            if a != b:
                break
            shared += 1
        sizes = [tokens.count(b) for b in blocks]
        read = sum(sizes[:shared])
        write = sum(sizes[shared:])
        label, rewritten = None, 0
        if self._prev and shared < len(self._prev):
            label = block_labels(req)[shared] if shared < len(blocks) else "end"
            # what is paid again: the new versions of blocks that were already cached
            rewritten = sum(sizes[shared:len(self._prev)])
            self.breaks[label] = self.breaks.get(label, 0) + rewritten
        self.last = {"read": read, "write": write, "rewritten": rewritten, "break": label}
        self._prev = hashes
        self._prev_tokens = sum(sizes)
        return Usage(input_tokens=0, cache_read_tokens=read, cache_write_tokens=write)

    def reset(self) -> None:
        self._prev = []
        self._prev_tokens = 0
