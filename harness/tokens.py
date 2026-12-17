"""Deterministic token estimate.

Hosted tokenizers differ by provider; evals need a stable, dependency-free count.
~4 characters per token is the usual English/code average for BPE tokenizers.
"""
from __future__ import annotations

import json
from typing import Any


def count(text: str) -> int:
    if not text:
        return 0
    return (len(text) + 3) // 4


def count_obj(obj: Any) -> int:
    return count(json.dumps(obj, sort_keys=True, separators=(",", ":")))
