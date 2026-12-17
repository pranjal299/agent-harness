"""Anthropic Messages API adapter (stdlib only).

Cache breakpoints: end of system prompt and the latest message, so each turn reads the
previous turn's prefix from cache (append-only context makes this hit almost every time)."""
from __future__ import annotations

import json
import os

from ..types import Message, ModelRequest, ModelResponse, ToolCall, Usage
from .http import post_json


class AnthropicModel:
    def __init__(self, model: str, api_key: str | None = None, base_url: str | None = None,
                 max_tokens: int = 8192, extra: dict | None = None) -> None:
        self.name = model
        self.api_key = api_key or os.environ.get("HARNESS_ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise RuntimeError("Set ANTHROPIC_API_KEY (or HARNESS_ANTHROPIC_API_KEY) to use the anthropic provider.")
        self.base_url = (base_url or os.environ.get("HARNESS_ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/")
        self.max_tokens = max_tokens
        self.extra = extra or {}

    @staticmethod
    def _messages(msgs: list[Message]) -> list[dict]:
        out: list[dict] = []
        for m in msgs:
            if m.role == "user":
                block = {"type": "text", "text": m.content or "(empty)"}
                if out and out[-1]["role"] == "user":
                    out[-1]["content"].append(block)  # roles must alternate
                else:
                    out.append({"role": "user", "content": [block]})
            elif m.role == "assistant":
                blocks: list[dict] = []
                if m.content:
                    blocks.append({"type": "text", "text": m.content})
                for t in m.tool_calls:
                    blocks.append({"type": "tool_use", "id": t.id, "name": t.name, "input": t.args or {}})
                out.append({"role": "assistant", "content": blocks or [{"type": "text", "text": "(no content)"}]})
            elif m.role == "tool":
                block = {"type": "tool_result", "tool_use_id": m.tool_call_id, "content": m.content,
                         "is_error": bool(m.meta.get("error"))}
                if out and out[-1]["role"] == "user":
                    out[-1]["content"].append(block)
                else:
                    out.append({"role": "user", "content": [block]})
        if out:
            last = out[-1]["content"][-1]
            last["cache_control"] = {"type": "ephemeral"}
        return out

    def complete(self, req: ModelRequest) -> ModelResponse:
        payload = {
            "model": self.name,
            "max_tokens": min(req.max_tokens, self.max_tokens) if req.purpose == "compact" else self.max_tokens,
            "system": [{"type": "text", "text": req.system, "cache_control": {"type": "ephemeral"}}],
            "messages": self._messages(req.messages),
            **self.extra,
        }
        if req.tools:
            payload["tools"] = [t.render(req.tool_examples) for t in req.tools]
            if not req.allow_parallel:
                payload["tool_choice"] = {"type": "auto", "disable_parallel_tool_use": True}
        body, latency = post_json(f"{self.base_url}/v1/messages", payload,
                                  {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"})
        text, calls = [], []
        for b in body.get("content", []):
            if b.get("type") == "text":
                text.append(b["text"])
            elif b.get("type") == "tool_use":
                calls.append(ToolCall(b["id"], b["name"], b.get("input") or {}, raw_args=json.dumps(b.get("input") or {})))
        u = body.get("usage", {})
        usage = Usage(input_tokens=u.get("input_tokens", 0), cache_read_tokens=u.get("cache_read_input_tokens", 0) or 0,
                      cache_write_tokens=u.get("cache_creation_input_tokens", 0) or 0, output_tokens=u.get("output_tokens", 0))
        return ModelResponse("\n".join(text), calls, usage, body.get("stop_reason", ""), latency)
