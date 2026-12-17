from __future__ import annotations

import os
from typing import Protocol

from ..types import ModelRequest, ModelResponse


class Model(Protocol):
    name: str

    def complete(self, req: ModelRequest) -> ModelResponse: ...


def make_model(provider: str, model: str | None = None, **kw) -> Model:
    if provider == "anthropic":
        from .anthropic import AnthropicModel

        return AnthropicModel(model or os.environ.get("HARNESS_MODEL", "claude-sonnet-5-5"), **kw)
    if provider in ("openai", "openai-compatible"):
        from .openai_compat import OpenAICompatModel

        return OpenAICompatModel(model or os.environ.get("HARNESS_MODEL", "gpt-5.2"), **kw)
    raise ValueError(f"unknown provider {provider!r}")
