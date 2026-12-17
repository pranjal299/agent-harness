"""Core data types shared by the harness, model adapters and evals."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    # Raw argument text as produced by the model (may be malformed JSON).
    raw_args: str | None = None


@dataclass
class Message:
    role: str  # "user" | "assistant" | "tool"
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None  # tool name for role == "tool"
    meta: dict[str, Any] = field(default_factory=dict)  # harness-only, never sent

    def text(self) -> str:
        parts = [self.content]
        for tc in self.tool_calls:
            parts.append(f"{tc.name}({tc.raw_args if tc.raw_args is not None else tc.args})")
        return "\n".join(p for p in parts if p)


@dataclass
class ToolSchema:
    name: str
    description: str
    parameters: dict[str, Any]
    examples: list[dict[str, Any]] = field(default_factory=list)

    def render(self, with_examples: bool = True) -> dict[str, Any]:
        desc = self.description
        if with_examples and self.examples:
            import json

            ex = "\n".join("  " + json.dumps(e, sort_keys=True) for e in self.examples)
            desc = f"{desc}\nExamples of valid input:\n{ex}"
        return {"name": self.name, "description": desc, "input_schema": self.parameters}


@dataclass
class Usage:
    input_tokens: int = 0  # uncached input
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_write_tokens += other.cache_write_tokens
        self.output_tokens += other.output_tokens

    @property
    def total_input(self) -> int:
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens

    def cost(self, price_in: float = 3.0, price_out: float = 15.0) -> float:
        """Dollar cost per Anthropic-style pricing (per million tokens).

        Cache reads cost 10% of base input, cache writes 125% (5-minute TTL)."""
        return (
            self.input_tokens * price_in
            + self.cache_read_tokens * price_in * 0.1
            + self.cache_write_tokens * price_in * 1.25
            + self.output_tokens * price_out
        ) / 1e6


@dataclass
class ModelRequest:
    system: str
    messages: list[Message]
    tools: list[ToolSchema]
    max_tokens: int = 4096
    purpose: str = "act"  # "act" | "compact" | "subagent"
    tool_examples: bool = True
    allow_parallel: bool = True


@dataclass
class ModelResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    stop_reason: str = "end_turn"
    latency_s: float = 0.0
    raw: dict | None = None  # provider-specific turn data the adapter wants back (e.g. signed thinking blocks)


class TransientModelError(Exception):
    """Rate limit / overload / network blip: safe to retry."""


class ContextOverflowError(Exception):
    """The request exceeded the model's context window."""
