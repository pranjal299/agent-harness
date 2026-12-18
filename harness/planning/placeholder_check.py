"""Placeholder check: a helper can't hand back a file with stand-in values without saying so.

Round 11 diagnosis (delegate bench, held-out seeds 100-129, weak profile): every loss with
`subagent_finish_gate` on was a part file a helper wrote with `TUNE-14=unknown` lines. The helper
had read the note, lost it to context rot, and wrote the placeholder instead of reading it again.
Its reply was the requested one line ("wrote config/part_2.txt"), so the lead could not see the
gap and joined the parts. Without the gate the same weak helpers more often stopped early, the
lead fell back to reading the notes itself, and that fallback sometimes filled the gaps, which is
why the gate's gain on seeds 0-29 did not replicate.

At finish, this check reads every file the run wrote and looks for placeholder values that the
run itself put there: a key followed by `=` or `:` and then `unknown`, `tbd`, `todo`, `???`,
`n/a`, `placeholder`, `xxx`, `<value>`-style angle brackets, or a bare `PLACEHOLDER` /
`<insert ...>`. Lines that were already in the file before the run's first write are left out,
so a pre-existing `# TODO` or a config that really says `mode: unknown` isn't flagged. The first
finish with such lines is refused once, naming the file and the lines, and asking the model to
read the source again or keep the placeholder and say which values are missing. If any remain
when the run ends, a one-line note naming them goes at the front of the summary, so the caller
sees the gap even when the helper's own reply hides it.

Parameters (HarnessConfig.extra):
    placeholder_check.scope          "children" (default) or "all" (the top-level run too)
    placeholder_check.max_refusals   default 1
    placeholder_check.max_lines      default 6   lines quoted in the refusal and the note
"""
from __future__ import annotations

import re

from harness.config import register_flag
from harness.middleware import Middleware, register

from .request_checklist import WRITE_TOOLS

PLACEHOLDER_CHECK = register_flag("placeholder_check",
                                  "Refuse once when a run's written files hold stand-in values like =unknown, and tell the caller",
                                  area="planning", default=False)

_VALUE = r"(?:unknown|tbd|todo|\?{2,}|n/?a|placeholder|xxx+|<[a-z _-]{1,30}>)"
PLACEHOLDER_RES = (
    re.compile(r"^\s*[\w.\-\[\]\"' ]{1,60}?\s*[=:]\s*[\"'`]?" + _VALUE + r"[\"'`]?\s*[,;]?\s*$", re.I),
    re.compile(r"\bPLACEHOLDER\b|<insert [^>]{1,40}>", re.I),
)
MAX_BYTES = 200_000


def placeholder_lines(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s and any(rx.search(s) for rx in PLACEHOLDER_RES):
            out.append(s)
    return out


@register(PLACEHOLDER_CHECK)
class PlaceholderCheck(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.before: dict[str, list[str]] = {}  # path -> placeholder lines present before the first write
        self.refusals = 0
        self.flagged: dict[str, list[str]] = {}

    def _active(self, agent) -> bool:
        return agent.depth >= 1 or agent.config.extra.get("placeholder_check.scope", "children") == "all"

    def _read(self, agent, path: str) -> str | None:
        p = agent.workspace / path
        try:
            if p.is_file() and p.stat().st_size <= MAX_BYTES:
                return p.read_text(errors="replace")
        except OSError:
            pass
        return None

    def before_tool(self, agent, call):
        if not self._active(agent) or call.name not in WRITE_TOOLS:
            return None
        path = str((call.args or {}).get("path") or "").lstrip("./")
        if path and path not in self.before:
            text = self._read(agent, path)
            self.before[path] = placeholder_lines(text) if text is not None else []
        return None

    def found(self, agent) -> dict[str, list[str]]:
        out = {}
        for path, old in self.before.items():
            text = self._read(agent, path)
            if text is None:
                continue
            old_set = set(old)
            new = [ln for ln in placeholder_lines(text) if ln not in old_set]
            if new:
                out[path] = new
        return out

    def _describe(self, found: dict[str, list[str]], limit: int) -> str:
        parts = []
        for path, lines in found.items():
            shown = ", ".join(f"`{ln[:80]}`" for ln in lines[:limit])
            more = f" and {len(lines) - limit} more" if len(lines) > limit else ""
            parts.append(f"{path}: {shown}{more}")
        return "; ".join(parts)

    def on_finish(self, agent, summary):
        if not self._active(agent):
            return None
        found = self.found(agent)
        self.flagged = found
        if not found or self.refusals >= int(agent.config.extra.get("placeholder_check.max_refusals", 1)):
            return None
        self.refusals += 1
        agent.stats["placeholder_refusals"] = agent.stats.get("placeholder_refusals", 0) + 1
        limit = int(agent.config.extra.get("placeholder_check.max_lines", 6))
        return (False, "[harness] A file you wrote has a placeholder where a value should be: " +
                self._describe(found, limit) + ". Read the source for those values again and fix the file. "
                "If you can't find a value, leave the placeholder and say in your reply which values are missing.")

    def on_end(self, agent, result):
        if not self._active(agent) or agent.depth < 1:
            return
        found = self.found(agent)
        if not found:
            return
        agent.stats["placeholder_notes"] = agent.stats.get("placeholder_notes", 0) + 1
        limit = int(agent.config.extra.get("placeholder_check.max_lines", 6))
        note = "[harness] Files from this helper still hold placeholder values: " + self._describe(found, limit) + "."
        result.summary = note + "\n" + (result.summary or "")

    def state(self):
        return {"before": self.before, "refusals": self.refusals}

    def load_state(self, data):
        self.before = dict(data.get("before", {}))
        self.refusals = int(data.get("refusals", 0))
