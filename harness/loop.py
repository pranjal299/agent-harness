"""Stuck / doom-loop detection (after OpenHands' StuckDetector and LangChain's edit counter)."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

# Parts of a tool output that change between identical runs (test durations, timestamps, object
# addresses, temp paths). Hashing them made the detector miss repeated failing test runs and made
# eval episodes vary between runs (docs/proposals/tools-round7.md on ws/tools).
_VOLATILE = [
    (re.compile(r"\b\d+(?:\.\d+)?\s?(?:ms|s|sec|secs|seconds)\b"), "<dur>"),
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<time>"),
    (re.compile(r"\b0x[0-9a-fA-F]{6,}\b"), "<addr>"),
    (re.compile(r"/tmp/[\w.-]+"), "<tmp>"),
]


def normalize_observation(text: str) -> str:
    for pat, rep in _VOLATILE:
        text = pat.sub(rep, text)
    return text


def _sig(name: str, args: dict) -> str:
    return name + ":" + hashlib.sha1(json.dumps(args, sort_keys=True, default=str).encode()).hexdigest()[:10]


@dataclass
class LoopDetector:
    repeat_threshold: int = 3  # same action -> same observation
    error_threshold: int = 3  # same action -> error
    pingpong_cycles: int = 3  # A,B,A,B,A,B
    file_edit_threshold: int = 8
    history: list[tuple[str, str, bool]] = field(default_factory=list)
    nudged_files: set[str] = field(default_factory=set)
    detections: int = 0

    def observe(self, name: str, args: dict, observation: str, is_error: bool,
                edit_counts: dict[str, int] | None = None) -> str | None:
        a = _sig(name, args)
        o = hashlib.sha1(normalize_observation(observation).encode()).hexdigest()[:10]
        self.history.append((a, o, is_error))
        h = self.history
        msg = None
        n = self.error_threshold if is_error else self.repeat_threshold
        if len(h) >= n and all(x[0] == a and x[1] == o for x in h[-n:]):
            kind = "failed the same way" if is_error else "returned the same result"
            msg = (f"You have called {name} with the same arguments {n} times and it {kind} each time. "
                   "Stop repeating it. Re-read the last error or output, question your assumption, and try a different approach.")
        k = self.pingpong_cycles * 2
        if msg is None and len(h) >= k:
            tail = h[-k:]
            if tail[0][0] != tail[1][0] and all(tail[i][:2] == tail[i % 2][:2] for i in range(k)):
                msg = ("You are alternating between the same two actions without progress. "
                       "Step back, summarize what you know, and pick a different approach.")
        if msg is None and edit_counts:
            for path, c in edit_counts.items():
                if c >= self.file_edit_threshold and path not in self.nudged_files:
                    self.nudged_files.add(path)
                    msg = (f"You have edited {path} {c} times. Re-read the whole file and the failing output, "
                           "and reconsider the approach before editing again.")
        if msg:
            self.detections += 1
            self.history.clear()
            return "[harness] Loop detected. " + msg
        return None
