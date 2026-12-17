"""Ranked code search over the workspace (flag code_search, tools round 80).

Finding where something lives in a large workspace takes the model a chain of calls: list_dir, a grep for a
guessed name, another grep when the guess was wrong, then reads. Each grep is an exact-text bet; a question in
words ("where are crashed MCP servers restarted") matches nothing until the model hits the identifier's exact
spelling. The Agency interposition study measured each of its techniques alone: a SQLite index over the file
system in place of search chains was the largest single cut, to 0.68 of the cost on OfficeQA (log: Agency
interposition layer). Cursor's dynamic context discovery and the context-mode project index outputs the same way.

This module adds one read-only tool, `search_code(query, path?, glob?, limit?)`:

- the workspace's text files are cut into overlapping windows of `code_search.window` (30) lines and kept in an
  in-memory SQLite FTS5 table, ranked by BM25; file paths are indexed too, with more weight;
- identifiers are split for the index and the query, so "restart crashed server" finds
  `_restart_after_crash` and `MCPServerProcess` (snake_case, camelCase, dotted and dashed names);
- the index is built on first use and brought up to date on every call from file sizes and modification times,
  so edits the agent made a moment ago are found;
- each hit shows `path:start-end`, then the lines of the window that hold the most query words.

It does not replace grep: grep is exact and complete, this is ranked and approximate, and the tool description
says so. To keep small workspaces' tool lists unchanged, the tool is hidden (deferred, found by tool search)
until the workspace holds `code_search.min_files` (150) files, or until two greps in a row find nothing;
after the second empty grep the result also names the tool once.
"""
from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError
from .fs import SKIP_DIRS

FLAG = register_flag("code_search", "Add search_code: BM25-ranked search over the workspace's text files in "
                     "30-line windows, with identifiers split into words, rebuilt incrementally on each call; "
                     "shown once the workspace has 150 files or after two empty greps (Agency: file-system "
                     "index in place of search chains, 0.68 of the cost)", area="tools")

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")
_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "be", "it", "this", "that",
         "with", "where", "what", "which", "how", "does", "do", "when", "by", "as", "at", "from", "i", "we",
         "find", "code", "file", "function", "def", "class", "self", "return", "import"}
_MAX_BYTES = 1_000_000
_EMPTY_GREP = re.compile(r"^No matches for ", re.M)


def words(text: str) -> list[str]:
    """Lower-case words of `text`, with each identifier also split at underscores and case changes."""
    out: list[str] = []
    for tok in _IDENT.findall(text):
        low = tok.lower()
        out.append(low)
        parts = [p.lower() for piece in tok.split("_") if piece for p in _CAMEL.findall(piece)]
        if len(parts) > 1:
            out.extend(parts)
    return out


def _stem(w: str) -> str:
    """A light plural/verb ending trim, applied to index and query alike ("restarts", "restarted" -> "restart")."""
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


_TOKEN_CACHE: dict[str, str] = {}


def _token_text(tok: str) -> str:
    """Index text for one identifier or number: its stemmed form plus its stemmed parts, cached."""
    got = _TOKEN_CACHE.get(tok)
    if got is None:
        got = " ".join(_stem(w) for w in words(tok))
        if len(_TOKEN_CACHE) < 500_000:
            _TOKEN_CACHE[tok] = got
    return got


def _index_text(text: str) -> str:
    return " ".join(_token_text(t) for t in _IDENT.findall(text))


class Index:
    def __init__(self, root: Path, window: int = 30, step: int = 20, max_files: int = 5000) -> None:
        self.root, self.window, self.step, self.max_files = root, window, step, max_files
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE VIRTUAL TABLE chunks USING fts5(path, body, rel UNINDEXED, start UNINDEXED, "
                        "stop UNINDEXED, tokenize='unicode61')")
        self.keys: dict[str, tuple[int, int]] = {}
        self.lines: dict[str, list[str]] = {}
        self.text_files = 0

    def close(self) -> None:
        try:
            self.db.close()
        except Exception:  # noqa: BLE001
            pass

    def __del__(self) -> None:  # an in-memory database: nothing to keep, but close it so Python does not warn
        self.close()

    def _files(self):
        n = 0
        for dp, dns, fs in os.walk(self.root):
            dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not d.startswith("."))
            for f in sorted(fs):
                p = os.path.join(dp, f)
                if os.path.islink(p):
                    continue
                n += 1
                if n > self.max_files:
                    return
                yield p

    def refresh(self) -> int:
        """Bring the index up to date; returns how many files were (re)indexed."""
        seen: set[str] = set()
        changed = 0
        for p in self._files():
            rel = os.path.relpath(p, self.root)
            try:
                st = os.stat(p)
            except OSError:
                continue
            seen.add(rel)
            key = (st.st_size, st.st_mtime_ns)
            if self.keys.get(rel) == key:
                continue
            self.keys[rel] = key
            self._drop(rel)
            if st.st_size > _MAX_BYTES:
                continue
            try:
                data = Path(p).read_bytes()
            except OSError:
                continue
            if b"\x00" in data[:8192]:
                continue
            lines = data.decode("utf-8", errors="replace").splitlines()
            self.lines[rel] = lines
            path_words = _index_text(rel.replace(os.sep, " "))
            line_text = [_index_text(line) for line in lines]  # each line once, though windows overlap
            rows = []
            for start in range(0, max(1, len(lines)), self.step):
                stop = min(len(lines), start + self.window)
                rows.append((path_words, " ".join(line_text[start:stop]), rel, start + 1, stop))
                if stop >= len(lines):
                    break
            self.db.executemany("INSERT INTO chunks(path, body, rel, start, stop) VALUES (?,?,?,?,?)", rows)
            changed += 1
        for rel in set(self.keys) - seen:
            self.keys.pop(rel, None)
            self._drop(rel)
        self.text_files = len(self.lines)
        return changed

    def _drop(self, rel: str) -> None:
        if rel in self.lines:
            self.db.execute("DELETE FROM chunks WHERE rel = ?", (rel,))
            del self.lines[rel]

    def search(self, query: str, limit: int = 8, prefix: str = "", glob: str | None = None) -> list[tuple]:
        terms = sorted({_stem(w) for w in words(query) if w not in _STOP and len(w) > 1})
        if not terms:
            return []
        match = " OR ".join('"' + t.replace('"', '') + '"' for t in terms)
        rows = self.db.execute(
            "SELECT rel, start, stop, bm25(chunks, 2.0, 1.0) AS score FROM chunks WHERE chunks MATCH ? "
            "ORDER BY score LIMIT ?", (match, max(limit * 6, 50))).fetchall()
        import fnmatch
        out: list[tuple] = []
        taken: dict[str, list[tuple[int, int]]] = {}
        for rel, start, stop, score in rows:
            if prefix and not (rel == prefix or rel.startswith(prefix.rstrip("/") + "/")):
                continue
            if glob and not fnmatch.fnmatch(os.path.basename(rel), glob):
                continue
            spans = taken.setdefault(rel, [])
            if any(start <= b and stop >= a for a, b in spans):  # overlapping window of a file already shown
                continue
            spans.append((start, stop))
            out.append((rel, start, stop, -score, terms))
            if len(out) >= limit:
                break
        return out

    def best_lines(self, rel: str, start: int, stop: int, terms: list[str], k: int = 3) -> list[tuple[int, str]]:
        lines = self.lines.get(rel, [])
        tset = set(terms)
        scored = []
        for i in range(start - 1, min(stop, len(lines))):
            hits = len(tset & {_stem(w) for w in words(lines[i])})
            if hits:
                scored.append((-hits, i))
        scored.sort()
        return sorted((i + 1, lines[i].strip()[:160]) for _, i in scored[:k])


def _index(ctx: ToolContext) -> Index:
    idx = getattr(ctx, "_code_index", None)
    if idx is None or idx.root != ctx.workspace:
        cfg = ctx.config
        idx = Index(ctx.workspace, int(cfg.extra.get("code_search.window", 30)),
                    int(cfg.extra.get("code_search.step", 20)), int(cfg.extra.get("code_search.max_files", 5000)))
        ctx._code_index = idx  # type: ignore[attr-defined]
    return idx


def search_code(ctx: ToolContext, args: dict[str, Any]) -> str:
    query = str(args.get("query", "")).strip()
    if not query:
        raise ToolError("search_code needs a query.", "Describe what you are looking for in a few words, "
                        "or give an identifier.")
    prefix = ""
    if args.get("path"):
        p = ctx.resolve(args["path"])
        prefix = "" if p == ctx.workspace else ctx.rel(p)
    limit = max(1, min(int(args.get("limit", 8)), 30))
    idx = _index(ctx)
    idx.refresh()
    hits = idx.search(query, limit, prefix, args.get("glob"))
    if not hits:
        return (f"No indexed text matches {query!r} ({idx.text_files} files searched). Try other words, a "
                "shorter query, or grep for an exact name.")
    out = [f"[{len(hits)} best matches for {query!r} in {idx.text_files} files, best first. Ranked by shared "
           "words, not exact: read the file before relying on a match; grep when you need every occurrence.]"]
    for rel, start, stop, _, terms in hits:
        out.append(f"{rel}:{start}-{stop}")
        for n, line in idx.best_lines(rel, start, stop, terms):
            out.append(f"  {n}: {line}")
    return "\n".join(out)


def make_tool() -> Tool:
    return Tool(ToolSchema(
        "search_code",
        "Find where something is in the workspace when you don't know the exact name: ranked search over file "
        "contents and paths, words or identifiers in any form (retry backoff finds retry_backoff and "
        "RetryBackoff). Returns file:line ranges with their best-matching lines. Use grep for an exact pattern "
        "or every occurrence.",
        {"type": "object", "properties": {
            "query": {"type": "string", "description": "What to find, in words or identifiers."},
            "path": {"type": "string", "description": "Directory or file to search under (default: whole "
                                                      "workspace)."},
            "glob": {"type": "string", "description": "Only files whose name matches, e.g. *.py"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 30}},
         "required": ["query"]},
        examples=[{"query": "where crashed MCP servers are restarted", "glob": "*.py"}]),
        search_code, read_only=True, deferred=True)


def count_text_files(root: Path, cap: int) -> int:
    n = 0
    for dp, dns, fs in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")]
        n += len(fs)
        if n >= cap:
            return n
    return n


@register(FLAG)
class CodeSearch(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.empty_greps = 0
        self.offered = False

    def tools(self, agent) -> list:
        self.tool = make_tool()
        min_files = int(agent.config.extra.get("code_search.min_files", 150))
        if count_text_files(agent.ctx.workspace, min_files) >= min_files:
            self.tool.deferred = False
        return [self.tool]

    def after_tool(self, agent, call, out, is_error):
        if call.name == "search_code" and not is_error:
            agent.stats["code_searches"] = agent.stats.get("code_searches", 0) + 1
            if agent.config.injection_guard and not out.startswith("<untrusted-data"):
                # file text, like read_file's: the core fences its own content tools, not this one
                return f"<untrusted-data source=\"search_code\">\n{out}\n</untrusted-data>"
            return None
        if call.name != "grep" or is_error or not isinstance(out, str):
            return None
        if not _EMPTY_GREP.search(out[:400]):  # the core may already have fenced the result
            self.empty_greps = 0
            return None
        self.empty_greps += 1
        if self.empty_greps < 2 or self.offered:
            return None
        self.offered = True
        self.tool.deferred = False
        agent.stats["code_search_offers"] = agent.stats.get("code_search_offers", 0) + 1
        return (out + "\n[harness] Two greps in a row found nothing. search_code(query=...) ranks files by the "
                "words you give, in any spelling (snake_case, CamelCase), when you don't know the exact name.]")
