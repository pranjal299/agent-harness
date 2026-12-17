"""Bounded parallel retrieval: one `locate` call runs several code searches at once and returns
each hit as a file and line range with the lines themselves.

Idea from Cognition's SWE-grep (research log, Dec 17): a fast retrieval helper that issues up to
8 parallel searches per turn for a few turns and hands the main agent file and line ranges, so
the main context gets the relevant spans instead of whole files and several grep round trips.
SWE-grep is an RL-trained model; this is the tool form of the same contract (no model call): the
main model writes the queries, the harness runs them concurrently and returns bounded spans. The
spans count as reads for the stale-edit check, the same as read_file with an offset.

Parameters (HarnessConfig.extra):
    parallel_locate.max_queries   default 8    queries per call
    parallel_locate.max_hits      default 4    hits kept per query
    parallel_locate.context       default 3    lines shown before and after each hit
    parallel_locate.max_chars     default 6000 whole result, then a note says what was cut
    parallel_locate.max_calls     default 4    calls per run (SWE-grep's turn bound); then a note
"""
from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema

LOCATE = register_flag("parallel_locate",
                       "locate tool: several code searches in one call, returning file:line ranges with the lines",
                       area="planning", default=False)

SKIP = {".git", "__pycache__", ".harness", "node_modules", ".venv"}


def _files(root: Path) -> list[Path]:
    return sorted(Path(dp) / f for dp, dns, fs in os.walk(root) for f in fs
                  if not (set(Path(dp).relative_to(root).parts) & SKIP))


def _search(files: list[Path], rx: re.Pattern, max_hits: int) -> tuple[list[tuple[Path, int, list[str]]], int]:
    hits, total = [], 0
    for f in files:
        try:
            lines = f.read_text(errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            if rx.search(line):
                total += 1
                if len(hits) < max_hits:
                    hits.append((f, i, lines))
    return hits, total


def locate(ctx, args) -> str:
    agent = ctx.agent
    ex = agent.config.extra
    max_q = int(ex.get("parallel_locate.max_queries", 8))
    max_calls = int(ex.get("parallel_locate.max_calls", 4))
    queries = [str(q) for q in (args.get("queries") or []) if str(q).strip()]
    if not queries:
        raise ToolError("queries must be a non-empty list of regex patterns.",
                        'Example: {"queries": ["def parse_date\\\\b", "class Invoice\\\\b"]}')
    if len(queries) > max_q:
        raise ToolError(f"At most {max_q} queries per call, got {len(queries)}.", "Split them over two calls.")
    used = agent.stats.get("locate_calls", 0)
    if used >= max_calls:
        raise ToolError(f"locate has been used {used} times in this run, its limit.",
                        "Use grep or read_file for further searches.")
    rxs = []
    for q in queries:
        try:
            rxs.append(re.compile(q))
        except re.error as e:
            raise ToolError(f"Invalid regex {q!r}: {e}", "Escape special characters like ( [ . with a backslash.")
    agent.stats["locate_calls"] = used + 1
    agent.stats["locate_queries"] = agent.stats.get("locate_queries", 0) + len(queries)
    root = ctx.resolve(str(args.get("path") or "."))
    files = [root] if root.is_file() else _files(root)
    max_hits = int(ex.get("parallel_locate.max_hits", 4))
    k = int(args.get("context") or ex.get("parallel_locate.context", 3))
    with ThreadPoolExecutor(max_workers=min(8, len(rxs))) as pool:
        found = list(pool.map(lambda rx: _search(files, rx, max_hits), rxs))
    out: list[str] = []
    for q, (hits, total) in zip(queries, found):
        out.append(f"## {q}: {total} hit{'s' if total != 1 else ''}" + (f", first {len(hits)} shown" if total > len(hits) else ""))
        for f, i, lines in hits:
            lo, hi = max(1, i - k), min(len(lines), i + k)
            out.append(f"{ctx.rel(f)}:{lo}-{hi}")
            out += [f"{n:>6}\t{lines[n - 1]}" for n in range(lo, hi + 1)]
            ctx.read_state[str(f)] = ctx.digest(f)  # the span was shown: counts as a read for edits
    text = "\n".join(out)
    cap = int(ex.get("parallel_locate.max_chars", 6000))
    if len(text) > cap:
        text = text[:cap] + f"\n[locate output cut at {cap} characters; narrow the queries or read the files directly]"
    return text


@register(LOCATE)
class ParallelLocate(Middleware):
    def tools(self, agent):
        return [Tool(ToolSchema(
            "locate",
            "Find code fast: run up to 8 regex searches at once. Returns, for each, the matching file and "
            "line range with the lines around each hit, so you can edit without reading whole files.",
            {"type": "object", "properties": {
                "queries": {"type": "array", "items": {"type": "string"}},
                "path": {"type": "string"}, "context": {"type": "integer"}},
             "required": ["queries"]},
            examples=[{"queries": ["def parse_date\\b", "class Invoice\\b"]}]),
            locate, read_only=True)]
