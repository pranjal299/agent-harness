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


class CacheSimulator:
    def __init__(self) -> None:
        self._prev: list[str] = []

    def account(self, req: ModelRequest) -> Usage:
        blocks = request_blocks(req)
        hashes = [hashlib.sha1(b.encode()).hexdigest() for b in blocks]
        shared = 0
        for a, b in zip(hashes, self._prev):
            if a != b:
                break
            shared += 1
        read = sum(tokens.count(b) for b in blocks[:shared])
        write = sum(tokens.count(b) for b in blocks[shared:])
        self._prev = hashes
        return Usage(input_tokens=0, cache_read_tokens=read, cache_write_tokens=write)

    def reset(self) -> None:
        self._prev = []
