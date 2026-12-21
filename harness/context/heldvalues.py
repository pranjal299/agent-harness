"""held_value_check: tell the agent when a value it wrote into its notes has changed at the source.

Stale held state (a counter, a revision, a build number the agent noted earlier) caused about half of the
failures in arXiv 2612.11030. Notes outlive the read they came from, so after a clear, an eviction or a
compaction the note is all the agent has, and nothing says the file moved on.

When the agent writes a note, the harness links it to the file its values came from: a path named in the note,
or the recent read whose output holds the note's values. It keeps a digest of that file. When the file changes
(other than by the agent's own write or edit) and the agent has not read it since, one line is appended at the end of the
context, and stale lines are marked wherever the notes are shown again (read_notes, the first message after a
compaction or reset). Reading the file again clears the mark. Append-only, so the cache prefix is untouched.
"""
from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING

from harness.context.flags import HELD_VALUE_CHECK
from harness.middleware import Middleware, register

if TYPE_CHECKING:
    from harness.agent import Agent

VALUE = re.compile(r"[A-Za-z0-9_.:/-]*\d[A-Za-z0-9_.:/-]*")
RECENT_READS = 30


def _digest(agent: "Agent", path: str) -> str | None:
    try:
        p = (agent.ctx.workspace / path).resolve()
        p.relative_to(agent.ctx.workspace.resolve())
        return hashlib.sha1(p.read_bytes()).hexdigest()
    except (OSError, ValueError):
        return None


def _norm(path) -> str:
    path = str(path or "").strip()
    while path.startswith("./"):
        path = path[2:]
    return path


def _values(text: str) -> list[str]:
    """Value-like tokens of a note: they carry a digit (numbers, versions, ids, KEY=1234)."""
    out = []
    for t in VALUE.findall(text):
        t = t.strip(".:/-")
        v = t.split("=", 1)[-1].split(":", 1)[-1]
        if len(v) >= 2 and v not in out:
            out.append(v)
    return out


@register(HELD_VALUE_CHECK)
class HeldValues(Middleware):
    def __init__(self, agent: "Agent | None" = None) -> None:
        self.entries: list[dict] = []  # {"note", "path", "digest", "told"}

    # -------------------------------------------------------------- linking
    def _sources(self, agent: "Agent", text: str) -> list[str]:
        reads = [m for m in agent.messages if m.role == "tool" and m.name == "read_file"
                 and not m.meta.get("error") and isinstance(m.meta.get("args"), dict)][-RECENT_READS:]
        read_paths = [_norm(m.meta["args"].get("path")) for m in reads]
        named = [p for p in dict.fromkeys(read_paths) if p and p in text]
        if named:
            return named
        vals = _values(text)
        for m in reversed(reads):  # newest read holding one of the note's values
            if m.meta.get("cleared"):
                continue
            if any(re.search(rf"(?<![A-Za-z0-9]){re.escape(v)}(?![A-Za-z0-9])", m.content) for v in vals):
                return [_norm(m.meta["args"].get("path"))]
        return []

    def after_tool(self, agent: "Agent", call, out: str, is_error: bool):
        if is_error or not isinstance(call.args, dict):
            return None
        if call.name == "note":
            text = str(call.args.get("text", ""))
            for path in self._sources(agent, text):
                d = _digest(agent, path)
                if d:
                    self.entries.append({"note": text, "path": path, "digest": d, "told": False})
                    agent.stats["held_values_linked"] = agent.stats.get("held_values_linked", 0) + 1
        elif call.name in ("read_file", "write_file", "edit_file"):  # read: seen as it is; write/edit: its own change
            path = _norm(call.args.get("path"))
            d = _digest(agent, path)
            for e in self.entries:
                if e["path"] == path and d:
                    e["digest"], e["told"] = d, False  # the agent has seen the file as it is now
        elif call.name == "read_notes":
            return annotate(agent, out)
        return None

    def stale(self, agent: "Agent") -> list[dict]:
        return [e for e in self.entries if _digest(agent, e["path"]) not in (None, e["digest"])]

    def tail_notes(self, agent: "Agent") -> list[str]:
        out = []
        for e in self.stale(agent):
            if not e["told"]:
                e["told"] = True
                agent.stats["held_values_stale"] = agent.stats.get("held_values_stale", 0) + 1
                note = " ".join(e["note"].split())[:160]
                out.append(f"[harness] {e['path']} has changed since you noted \"{note}\". Read it again before you "
                           "use that value.")
        return out

    def state(self) -> dict:
        return {"entries": [dict(e) for e in self.entries]}

    def load_state(self, data: dict) -> None:
        self.entries = [dict(e) for e in data.get("entries", [])]


def annotate(agent: "Agent", notes: str) -> str:
    """Mark each note line whose source file changed since it was noted (unchanged text when the flag is off)."""
    mw = next((m for m in getattr(agent, "middleware", []) if isinstance(m, HeldValues)), None)
    if mw is None or not notes:
        return notes
    stale = mw.stale(agent)
    if not stale:
        return notes
    lines = notes.splitlines()
    for e in stale:
        key = " ".join(e["note"].split())
        for i, ln in enumerate(lines):
            if key and key in " ".join(ln.split()) and "[harness:" not in ln:
                lines[i] = ln + f" [harness: {e['path']} has changed since this was noted; read it again before using it]"
    return "\n".join(lines) + ("\n" if notes.endswith("\n") else "")


def notes_block(agent: "Agent") -> str:
    """'Your notes:' text for a rebuilt first message."""
    return annotate(agent, agent.ctx.notes_path.read_text())
