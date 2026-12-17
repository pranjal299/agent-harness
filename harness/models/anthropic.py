"""Anthropic Messages API adapter (stdlib only).

Cache breakpoints: end of system prompt and the latest message, so each turn reads the
previous turn's prefix from cache (append-only context makes this hit almost every time).

Preserved thinking. On current Claude models (Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.1/5.2) each
thinking block is bound to the exact conversation that produced it: the system prompt, the tool list and
every earlier message must be unchanged when the block is sent back, and each block also chains to the one
before it, so an edit invalidates every later block. Keeping the blocks is worth a lot (MiniMax M2 reports
Tau2 87 vs 64, kept vs dropped); sending an invalid one is a 400 on Fable 5.2 and may be one on the others.

So the adapter keeps each turn's full content (thinking blocks with their signatures) and a digest of the
request prefix that produced it, in Message.meta["provider_raw"]. When it renders the history it replays a
turn's blocks unchanged only while the prefix before that turn has the same digest and no earlier turn was
broken; from the first edited point on it sends the turns without thinking. That is the API's own rule,
checked locally, so a harness edit (tool-result clearing, eviction, compaction) costs only the reasoning it
really invalidates, and never a failed request.

binding="drop_block" instead sends every block and lets the API drop the invalid ones
(thinking.block_binding.prefix_mismatch_behavior, beta thinking-binding-controls-2026-08-01); the count of
input_transformations drops goes to stats. Use it to audit the local check against the API."""
from __future__ import annotations

import copy
import hashlib
import json
import os

from ..types import Message, ModelRequest, ModelResponse, ToolCall, Usage
from .http import post_json

BINDING_BETA = "thinking-binding-controls-2026-08-01"
_THINKING = ("thinking", "redacted_thinking")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _bound_view(messages: list[dict]) -> list[dict]:
    """The messages as the binding sees them: cache_control moves every turn and is not part of the prefix."""
    return [dict(m, content=[{k: v for k, v in b.items() if k != "cache_control"} for b in m["content"]])
            for m in messages]


def _turn_key(content: str, calls: list[ToolCall]) -> str:
    """What the harness sees of an assistant turn; if it changes, the stored blocks no longer match it."""
    return _digest([content, [[t.id, t.name, t.args] for t in calls]])


def render(msgs: list[Message], head: list | None = None, check: bool = True) -> tuple[list[dict], dict]:
    """API messages for the history, with stored thinking replayed where still valid. `head` is the system
    and tools part of the prefix. check=False replays every stored block (the API decides). Returns the
    messages and counts of assistant turns whose thinking was replayed / stripped."""
    out: list[dict] = []
    counts = {"replayed": 0, "stripped": 0}
    broken = False

    def add_user(block: dict) -> None:
        if out and out[-1]["role"] == "user":
            out[-1]["content"].append(block)  # roles must alternate
        else:
            out.append({"role": "user", "content": [block]})

    for m in msgs:
        if m.role == "user":
            add_user({"type": "text", "text": m.content or "(empty)"})
        elif m.role == "assistant":
            raw = m.meta.get("provider_raw") or {}
            stored = raw.get("content") if raw.get("provider") == "anthropic" else None
            has_thinking = bool(stored) and any(b.get("type") in _THINKING for b in stored)
            intact = bool(stored) and raw.get("turn") == _turn_key(m.content, m.tool_calls)
            keep = intact
            if intact and has_thinking and check:
                keep = not broken and _digest([head or [], _bound_view(out)]) == raw.get("prefix")
            if has_thinking:
                counts["replayed" if keep else "stripped"] += 1
                broken = broken or not keep
            if intact:
                blocks = [copy.deepcopy(b) for b in stored if keep or b.get("type") not in _THINKING]
            else:  # no stored turn, or the harness rewrote it: rebuild from what the harness holds
                blocks = []
                if m.content:
                    blocks.append({"type": "text", "text": m.content})
                for t in m.tool_calls:
                    blocks.append({"type": "tool_use", "id": t.id, "name": t.name, "input": t.args or {}})
            out.append({"role": "assistant", "content": blocks or [{"type": "text", "text": "(no content)"}]})
        elif m.role == "tool":
            add_user({"type": "tool_result", "tool_use_id": m.tool_call_id, "content": m.content,
                      "is_error": bool(m.meta.get("error"))})
    return out, counts


class AnthropicModel:
    def __init__(self, model: str, api_key: str | None = None, base_url: str | None = None,
                 max_tokens: int = 8192, extra: dict | None = None, thinking: str | None = "adaptive",
                 effort: str | None = None, binding: str = "local", betas: list[str] | None = None) -> None:
        self.name = model
        self.api_key = api_key or os.environ.get("HARNESS_ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise RuntimeError("Set ANTHROPIC_API_KEY (or HARNESS_ANTHROPIC_API_KEY) to use the anthropic provider.")
        self.base_url = (base_url or os.environ.get("HARNESS_ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/")
        self.max_tokens = max_tokens
        self.extra = extra or {}
        if binding not in ("local", "drop_block"):
            raise ValueError("binding must be 'local' or 'drop_block'")
        # thinking=None sends no thinking field (older models that take budget_tokens; pass it in extra)
        self.thinking, self.effort, self.binding = thinking, effort, binding
        self.betas = list(betas or [])
        self.stats = {"thinking_turns_replayed": 0, "thinking_turns_stripped": 0, "thinking_blocks_dropped_by_api": 0}

    @staticmethod
    def _messages(msgs: list[Message]) -> list[dict]:
        out, _ = render(msgs, check=False)
        if out:
            out[-1]["content"][-1]["cache_control"] = {"type": "ephemeral"}
        return out

    def complete(self, req: ModelRequest) -> ModelResponse:
        system = [{"type": "text", "text": req.system}]
        tools = [t.render(req.tool_examples) for t in req.tools] if req.tools else []
        head = [system, tools]
        messages, counts = render(req.messages, head, check=self.binding == "local")
        self.stats["thinking_turns_replayed"] += counts["replayed"]
        self.stats["thinking_turns_stripped"] += counts["stripped"]
        prefix = _digest([head, _bound_view(messages)])  # what this turn's thinking will be bound to
        if messages:
            messages[-1]["content"][-1]["cache_control"] = {"type": "ephemeral"}
        payload = {
            "model": self.name,
            "max_tokens": min(req.max_tokens, self.max_tokens) if req.purpose == "compact" else self.max_tokens,
            "system": [dict(system[0], cache_control={"type": "ephemeral"})],
            "messages": messages,
        }
        betas = list(self.betas)
        if self.thinking:
            payload["thinking"] = {"type": self.thinking}
            if self.binding == "drop_block":
                payload["thinking"]["block_binding"] = {"prefix_mismatch_behavior": "drop_block"}
                betas.append(BINDING_BETA)
        if self.effort:
            payload["output_config"] = {"effort": self.effort}
        payload.update(self.extra)
        if tools:
            payload["tools"] = tools
            if not req.allow_parallel:  # forced tool_choice (any/tool) is a 400 on current models; auto is fine
                payload["tool_choice"] = {"type": "auto", "disable_parallel_tool_use": True}
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}
        if betas:
            headers["anthropic-beta"] = ",".join(dict.fromkeys(betas))
        body, latency = post_json(f"{self.base_url}/v1/messages", payload, headers)
        content = body.get("content") or []
        text, calls = [], []
        for b in content:
            if b.get("type") == "text":
                text.append(b["text"])
            elif b.get("type") == "tool_use":
                calls.append(ToolCall(b["id"], b["name"], b.get("input") or {}, raw_args=json.dumps(b.get("input") or {})))
        self.stats["thinking_blocks_dropped_by_api"] += sum(
            1 for t in body.get("input_transformations") or [] if t.get("type") == "thinking_dropped")
        u = body.get("usage", {})
        usage = Usage(input_tokens=u.get("input_tokens", 0), cache_read_tokens=u.get("cache_read_input_tokens", 0) or 0,
                      cache_write_tokens=u.get("cache_creation_input_tokens", 0) or 0, output_tokens=u.get("output_tokens", 0))
        raw = None
        if any(b.get("type") in _THINKING for b in content):
            raw = {"provider": "anthropic", "content": content, "prefix": prefix,
                   "turn": _turn_key("\n".join(text), calls)}
        return ModelResponse("\n".join(text), calls, usage, body.get("stop_reason", ""), latency, raw=raw)
