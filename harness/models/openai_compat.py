"""OpenAI-compatible Chat Completions adapter (works with OpenAI, vLLM, Ollama, OpenRouter...)."""
from __future__ import annotations

import json
import os

from ..types import Message, ModelRequest, ModelResponse, ToolCall, Usage
from .http import post_json


class OpenAICompatModel:
    def __init__(self, model: str, api_key: str | None = None, base_url: str | None = None, extra: dict | None = None) -> None:
        self.name = model
        self.api_key = api_key or os.environ.get("HARNESS_OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.environ.get("HARNESS_OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        if not self.api_key and "api.openai.com" in self.base_url:
            raise RuntimeError("Set OPENAI_API_KEY (or HARNESS_OPENAI_API_KEY) to use the openai provider.")
        self.extra = extra or {}

    @staticmethod
    def _messages(system: str, msgs: list[Message]) -> list[dict]:
        out: list[dict] = [{"role": "system", "content": system}]
        for m in msgs:
            if m.role == "user":
                out.append({"role": "user", "content": m.content})
            elif m.role == "assistant":
                d: dict = {"role": "assistant", "content": m.content or None}
                if m.tool_calls:
                    d["tool_calls"] = [{"id": t.id, "type": "function", "function": {
                        "name": t.name, "arguments": json.dumps(t.args or {})}} for t in m.tool_calls]
                out.append(d)
            elif m.role == "tool":
                out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content})
        return out

    def complete(self, req: ModelRequest) -> ModelResponse:
        payload = {"model": self.name, "messages": self._messages(req.system, req.messages), **self.extra}
        if req.tools:
            payload["tools"] = [{"type": "function", "function": {
                "name": t.name, "description": t.render(req.tool_examples)["description"], "parameters": t.parameters}}
                for t in req.tools]
            payload["parallel_tool_calls"] = req.allow_parallel
        headers = {"authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        body, latency = post_json(f"{self.base_url}/chat/completions", payload, headers)
        choice = body["choices"][0]["message"]
        calls = []
        for tc in choice.get("tool_calls") or []:
            raw = tc["function"].get("arguments") or "{}"
            calls.append(ToolCall(tc["id"], tc["function"]["name"], {}, raw_args=raw))  # harness parses/repairs
        u = body.get("usage", {})
        cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0
        usage = Usage(input_tokens=u.get("prompt_tokens", 0) - cached, cache_read_tokens=cached,
                      output_tokens=u.get("completion_tokens", 0))
        return ModelResponse(choice.get("content") or "", calls, usage, body["choices"][0].get("finish_reason", ""), latency)
