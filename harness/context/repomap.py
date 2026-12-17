"""Repo map (Aider's ranked repo map, adapted to an append-only context).

Two parts, both under the `repo_map` flag:

1. A start-of-session map: files and the symbols they define, with line numbers, capped at
   `context.repo_map_tokens`. It is appended to the first user message before any request is sent, so it
   costs one cached block and never edits history.
2. A live map: after each turn, the definition sites of known symbols that the newest tool results mention
   (a failing test that calls `units_f12` gets `pkg/units.py:46: def units_f12(x):`). This is Aider's
   "rank by what the chat mentions", done as a tail note so it is appended once and never rewritten.

Lines use grep's `path:line: text` form so a model reads them as it reads a search hit. The index is
rebuilt for a file when its modification time changes, so line numbers follow edits.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from harness import tokens
from harness.context.fences import wrap
from harness.context.flags import REPO_MAP, param
from harness.middleware import Middleware, register

if TYPE_CHECKING:  # pragma: no cover
    from harness.agent import Agent

_DEF = re.compile(r"^\s*(?:async\s+)?(def|class)\s+([A-Za-z_]\w*)")
_JS_DEF = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?(?:function\s+([A-Za-z_$][\w$]*)|class\s+([A-Za-z_$][\w$]*))")
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
_SKIP_DIRS = {".harness", ".git", "__pycache__", "node_modules", ".venv", "venv"}
_MAX_FILES = 400
_MAX_BYTES = 400_000


def _source_files(root: Path) -> list[Path]:
    out = []
    for p in sorted(root.rglob("*")):
        if len(out) >= _MAX_FILES:
            break
        if not p.is_file() or _SKIP_DIRS.intersection(p.relative_to(root).parts):
            continue
        if p.suffix in (".py", ".js", ".ts") and p.stat().st_size <= _MAX_BYTES:
            out.append(p)
    return out


def _defs(path: Path) -> list[tuple[int, str, str]]:
    """(line number, name, the line) for each top-level or nested def/class in one file."""
    found = []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return found
    pat = _DEF if path.suffix == ".py" else _JS_DEF
    for i, line in enumerate(lines, 1):
        m = pat.match(line)
        if m:
            name = m.group(2) if path.suffix == ".py" else (m.group(1) or m.group(2))
            found.append((i, name, line.strip()))
    return found


class Index:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files: dict[str, tuple[float, list[tuple[int, str, str]]]] = {}

    def refresh(self) -> None:
        seen = set()
        for p in _source_files(self.root):
            rel = p.relative_to(self.root).as_posix()
            seen.add(rel)
            mtime = p.stat().st_mtime_ns
            if rel not in self.files or self.files[rel][0] != mtime:
                self.files[rel] = (mtime, _defs(p))
        for rel in list(self.files):
            if rel not in seen:
                del self.files[rel]

    def by_name(self) -> dict[str, list[tuple[str, int, str]]]:
        out: dict[str, list[tuple[str, int, str]]] = {}
        for rel, (_, defs) in self.files.items():
            for line_no, name, text in defs:
                out.setdefault(name, []).append((rel, line_no, text))
        return out


def static_map(index: Index, budget: int, agent: "Agent | None" = None) -> str:
    """Files in path order, tests last; each with its symbols, until the token budget runs out."""
    rels = sorted(index.files, key=lambda r: (("test" in r.split("/")[-1]) or r.startswith("tests/"), r))
    lines: list[str] = []
    used = 0
    omitted = 0
    for rel in rels:
        defs = index.files[rel][1]
        for line_no, _name, text in defs or [(0, "", "")]:
            line = f"{rel}:{line_no}: {text}" if line_no else rel
            cost = tokens.count(line) + 1
            if used + cost > budget:
                omitted += 1
                continue
            lines.append(line)
            used += cost
    if not lines:
        return ""
    tail = f"\n... {omitted} more definitions not shown; search for them by name" if omitted else ""
    body = "\n".join(lines) + tail
    return wrap(agent, "repo-map", body) if agent is not None else f"<repo-map>\n{body}\n</repo-map>"


@register(REPO_MAP)
class RepoMap(Middleware):
    def __init__(self, agent: "Agent | None" = None) -> None:
        self.index: Index | None = None
        self.shown: set[str] = set()   # path:line already given in a live note
        self.scanned: set[str] = set()  # tool_call_ids of results already scanned for mentions

    def on_start(self, agent: "Agent") -> None:
        self.index = Index(agent.workspace)
        self.index.refresh()
        budget = int(param(agent.config, "repo_map_tokens"))
        if budget > 0 and agent.messages and agent.messages[0].role == "user" and agent.step == 0:
            text = static_map(self.index, budget, agent)
            if text and "<repo-map>" not in agent.messages[0].content:
                agent.messages[0].content += "\n\n" + text
                agent.stats["repo_map_tokens"] = tokens.count(text)
                for line in text.splitlines():
                    m = re.match(r"^(\S+:\d+):", line)
                    if m:
                        self.shown.add(m.group(1))
        self.scanned.update(m.tool_call_id for m in agent.messages if m.role == "tool" and m.tool_call_id)

    def tail_notes(self, agent: "Agent") -> list[str]:
        if self.index is None or not param(agent.config, "repo_map_live"):
            return []
        fresh = [m for m in agent.messages if m.role == "tool" and m.content and m.tool_call_id
                 and m.tool_call_id not in self.scanned]
        self.scanned.update(m.tool_call_id for m in fresh)
        if not fresh:
            return []
        self.index.refresh()
        names = self.index.by_name()
        cap = int(param(agent.config, "repo_map_live_max"))
        out: list[str] = []
        for msg in fresh:
            for word in dict.fromkeys(_WORD.findall(msg.content)):
                for rel, line_no, text in names.get(word, []):
                    key = f"{rel}:{line_no}"
                    if key in self.shown or key in msg.content:
                        continue
                    self.shown.add(key)
                    out.append(f"{key}: {text}")
                    if len(out) >= cap:
                        break
                if len(out) >= cap:
                    break
            if len(out) >= cap:
                break
        if not out:
            return []
        agent.stats["repo_map_notes"] = agent.stats.get("repo_map_notes", 0) + 1
        return ["[map] Definitions named above:\n" + "\n".join(out)]

    def state(self) -> dict:
        return {"shown": sorted(self.shown), "scanned": sorted(self.scanned)}

    def load_state(self, data: dict) -> None:
        self.shown = set(data.get("shown", []))
        self.scanned = set(data.get("scanned", []))
