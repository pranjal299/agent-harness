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


_FENCE = re.compile(r"```.*?(?:```|$)", re.S)


def normalize_text(text: str, mask: bool = True) -> str:
    """Assistant prose with code blocks removed, whitespace and case folded and, with `mask`, volatile parts
    (numbers, ids, timings) masked. Comparing whole replies masks; looking for a passage repeated inside one
    reply does not, so a numbered list whose lines share a template is not mistaken for a loop."""
    text = _FENCE.sub(" ", text or "")
    if mask:
        text = normalize_observation(text)
    return re.sub(r"\s+", " ", text).strip().lower()


def _positions(text: str, chunk: str) -> list[int]:
    out, i = [], text.find(chunk)
    while i != -1:
        out.append(i)
        i = text.find(chunk, i + 1)
    return out


def _tandem(text: str, pos: list[int]) -> int:
    """Longest run of back-to-back identical copies among the stretches between consecutive occurrences."""
    best = run = 1
    for a, b in zip(pos, pos[1:]):
        seg = text[a:b]
        nxt = text[b:b + len(seg)]
        run = run + 1 if nxt == seg else 1
        best = max(best, run)
    return best


def repeated_chunk(text: str, size: int = 60, times: int = 5) -> int:
    """How many back-to-back copies of one passage `text` holds (0 if fewer than `times`), found from its
    `size`-character chunks. Chunks start at every 10th character, so it stays cheap on long replies. A chunk with
    fewer than 10 distinct letters or digits (rules, table borders, padding) never counts, and the copies must
    follow each other exactly, so a reply that reuses a phrase, or a list whose lines share a template, is not a
    loop: degenerate output repeats the same span verbatim."""
    if len(text) < size + 10 * (times - 1):
        return 0
    best = 0
    seen: set[str] = set()
    for i in range(0, len(text) - size + 1, 10):
        c = text[i:i + size]
        if c in seen or len({ch for ch in c if ch.isalnum()}) < 10:
            continue
        seen.add(c)
        pos = _positions(text, c)
        if len(pos) >= times:
            best = max(best, _tandem(text, pos))
    return best if best >= times else 0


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
    text_repeat_threshold: int = 3  # same assistant prose in this many of the last text_window replies
    text_window: int = 4
    text_min_chars: int = 30
    chunk_size: int = 60
    chunk_times: int = 5  # one chunk this many times inside one reply = degenerate generation
    text_history: list[str] = field(default_factory=list)
    text_detections: int = 0

    def observe_text(self, text: str) -> str | None:
        """Text tier (after Gemini CLI's chunk check and Factory's repeated-output rule): one reply that repeats
        a chunk many times, or the same prose across replies. Called once per assistant reply."""
        norm = normalize_text(text)
        if len(norm) < self.text_min_chars:
            return None
        msg = None
        n = repeated_chunk(normalize_text(text, mask=False), self.chunk_size, self.chunk_times)
        if n:
            msg = (f"Your last reply repeated the same passage {n} times. Do not repeat text: say each thing once, "
                   "then continue with the next step.")
        else:
            self.text_history.append(hashlib.sha1(norm.encode()).hexdigest()[:10])
            recent = self.text_history[-self.text_window:]
            h = recent[-1]
            if recent.count(h) >= self.text_repeat_threshold:
                msg = (f"You have written the same reply {recent.count(h)} times in your last {len(recent)} turns. "
                       "Repeating it changes nothing. Re-read the last harness message and the latest output, "
                       "and take a different step.")
        if msg:
            self.text_detections += 1
            self.text_history.clear()
            return "[harness] Loop detected. " + msg
        return None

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
