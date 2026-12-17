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


class CacheSimulator:
    """Prefix-cache estimate. `breaks` attributes re-written tokens (the new versions of blocks that
    sit where the previous request had cached blocks, paid at write price) to the first block that changed,
    e.g. {"system": 1200, "tool:read_file": 30000}. Appending new messages is not a break."""

    def __init__(self) -> None:
        self._prev: list[str] = []
        self._prev_tokens: int = 0
        self.breaks: dict[str, int] = {}

    def account(self, req: ModelRequest) -> Usage:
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
        if self._prev and shared < len(self._prev):
            label = block_labels(req)[shared] if shared < len(blocks) else "end"
            # what is paid again: the new versions of blocks that were already cached
            rewritten = sum(sizes[shared:len(self._prev)])
            self.breaks[label] = self.breaks.get(label, 0) + rewritten
        self._prev = hashes
        self._prev_tokens = sum(sizes)
        return Usage(input_tokens=0, cache_read_tokens=read, cache_write_tokens=write)

    def reset(self) -> None:
        self._prev = []
        self._prev_tokens = 0
