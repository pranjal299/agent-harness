"""A model that replays a fixed script of responses. Used in unit tests and cost benchmarks."""
from __future__ import annotations

import json
from typing import Callable, Iterable

from .. import tokens
from ..types import ModelRequest, ModelResponse, ToolCall, Usage


def call(_tool: str, _id: str | None = None, **args) -> ToolCall:
    name = _tool
    return ToolCall(_id or f"c_{name}_{abs(hash(json.dumps(args, sort_keys=True, default=str))) % 10**8}", name, args,
                    raw_args=json.dumps(args))


class ScriptedModel:
    name = "scripted"

    def __init__(self, script: Iterable[ModelResponse | list[ToolCall] | str | Callable[[ModelRequest], ModelResponse]],
                 compact_text: str = "summary") -> None:
        self.script = list(script)
        self.i = 0
        self.requests: list[ModelRequest] = []
        self.compact_text = compact_text

    def complete(self, req: ModelRequest) -> ModelResponse:
        self.requests.append(req)
        if req.purpose == "compact":
            return ModelResponse(self.compact_text, usage=Usage(output_tokens=tokens.count(self.compact_text)))
        if self.i >= len(self.script):
            return ModelResponse("done")
        item = self.script[self.i]
        self.i += 1
        if callable(item):
            item = item(req)
        if isinstance(item, ModelResponse):
            return item
        if isinstance(item, str):
            return ModelResponse(item, usage=Usage(output_tokens=tokens.count(item)))
        if isinstance(item, ToolCall):
            item = [item]
        out = sum(tokens.count(t.raw_args or "") for t in item) + 20
        return ModelResponse("", list(item), Usage(output_tokens=out))
