"""Request checklist: acceptance criteria fixed from the user's request before any work starts.

The todo list is written and edited by the model, so an item it forgot never makes it onto the
list and the todo gate can't catch it. This gate takes the criteria from the request itself (its
bullet or numbered lines), so they can't drift, and checks them against what the agent actually
did rather than against what it says (the "feature list where only the passes field is editable"
pattern from Anthropic's long-running harness write-up, and the fixed-criteria evaluator idea).

A criterion that names files counts as met only when each named target file was written or edited
by a successful tool call. A file the criterion only points to as a source ("see docs/x.md", "read
from a.csv") is not a target. When the criterion also names identifiers (snake_case names such as a
settings key), each must appear in the current contents of a file the agent wrote, and an
assignment in the criterion ("cache_limit = 12") must appear as a line of one (spacing ignored).
That is read from disk at finish, so ten edits to one settings file are told apart and an edit
that was later lost or mangled doesn't count; a criterion that names identifiers but no file is checked on the identifiers alone. A criterion with no file in it can't be checked mechanically; the first
completion claim lists those once and asks the agent to confirm each against evidence. With no
list in the request the gate does nothing.

Parameters (HarnessConfig.extra):
    request_checklist.max_refusals      default 4   consecutive refusals with no progress in between
    request_checklist.min_items         default 2   fewer list lines than this: not a checklist
"""
from __future__ import annotations

import re

from harness.config import register_flag
from harness.middleware import Middleware, register

REQUEST_CHECKLIST = register_flag("request_checklist",
                                  "Refuse finish until each listed requirement in the request has evidence",
                                  area="planning", default=False)

ITEM_RE = re.compile(r"^\s*(?:[-*\u2022]|\d{1,2}[.)])\s+(\S.*)$")
PATH_RE = re.compile(r"(?<![\w/.-])((?:[\w-]+/)*[\w-]+\.[A-Za-z0-9]{1,6})(?![\w/-])")
REF_RE = re.compile(r"\b(?:see|read|reading|from|per|cf\.?|based on|according to|using)\s+(?:the\s+)?(?:file\s+)?[`'\"]?"
                    r"(?:[\w-]+/)*[\w-]+\.[A-Za-z0-9]{1,6}", re.I)
ASSIGN_RE = re.compile(r"(?<![\w/.-])([A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+)\s*[=:]\s*([^\s,;()]+)")
IDENT_RE = re.compile(r"(?<![\w/.-])([A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+)(?![\w/.-])")
READ_CAP = 1_000_000
WRITE_TOOLS = frozenset({"write_file", "edit_file", "multi_edit", "apply_patch", "create_file"})


def requirement(c: str) -> tuple[list[str], list[str]]:
    """Target paths and identifiers named by one criterion (source references dropped)."""
    bare = REF_RE.sub(" ", c)
    paths = [p.lstrip("./") for p in PATH_RE.findall(bare)]
    idents = [i for i in IDENT_RE.findall(PATH_RE.sub(" ", bare))]
    return paths, idents


def assignments(c: str) -> list[tuple[str, str]]:
    return [(k, v.rstrip(".")) for k, v in ASSIGN_RE.findall(REF_RE.sub(" ", c))]


def current_text(touched, workspace) -> tuple[str, set[str]]:
    """Current contents of the files the agent wrote, and their lines with spacing removed."""
    text, lines = [], set()
    for p in sorted(touched):
        try:
            f = (workspace / p).resolve()
            if workspace not in f.parents or not f.is_file():
                continue
            t = f.read_text(errors="replace")[:READ_CAP]
        except OSError:
            continue
        text.append(t)
        lines.update(re.sub(r"\s+", "", ln) for ln in t.splitlines())
    return "\n".join(text), lines


def assess(criteria, touched, workspace) -> tuple[list[str], list[str]]:
    """Split criteria into unmet (checkable, and the evidence on disk says no) and unverifiable."""
    text, lines = current_text(touched, workspace)
    unmet, unverifiable = [], []
    for c in criteria:
        paths, idents = requirement(c)
        if not paths and not idents:
            unverifiable.append(c)
        elif any(p not in touched for p in paths) or any(i not in text for i in idents):
            unmet.append(c)
        else:
            bad = [k for k, v in assignments(c)
                   if not any(ln.startswith(f"{k}={v}") or ln.startswith(f"{k}:{v}") for ln in lines)]
            if bad:  # show what is there now, so a mangled or overwritten line is easy to fix
                seen = [ln.strip() for ln in text.splitlines() if bad[0] in ln][:2]
                unmet.append(c + (f" [now: {' | '.join(seen)}]" if seen else ""))
    return unmet, unverifiable


def criteria_from(prompt: str) -> list[str]:
    return [m.group(1).strip() for line in prompt.splitlines() for m in [ITEM_RE.match(line)] if m]


@register(REQUEST_CHECKLIST)
class RequestChecklist(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.criteria: list[str] = []
        self.refusals = 0
        self.progress_mark = -1
        self.asked_unverifiable = False
        self.touched: set[str] = set()

    def on_start(self, agent):
        if self.criteria:  # resumed from a checkpoint
            return
        items = criteria_from(agent.task_prompt or "")
        if len(items) >= int(agent.config.extra.get("request_checklist.min_items", 2)):
            self.criteria = items

    def after_tool(self, agent, call, out, is_error):
        # recorded as it happens, so compaction or eviction of old messages can't erase evidence
        if call.name in WRITE_TOOLS and not is_error:
            args = call.args or {}
            if args.get("path"):
                self.touched.add(str(args["path"]).lstrip("./"))

        return None

    def on_finish(self, agent, summary):
        if not self.criteria:
            return None
        unmet, unverifiable = assess(self.criteria, self.touched, agent.workspace)
        progress = agent.stats["tool_calls"] - agent.stats["tool_errors"]
        if progress != self.progress_mark:
            self.refusals = 0
        limit = int(agent.config.extra.get("request_checklist.max_refusals", 4))
        if unmet and self.refusals < limit:
            self.refusals += 1
            self.progress_mark = progress
            agent.stats["request_checklist_refusals"] = agent.stats.get("request_checklist_refusals", 0) + 1
            return (False, f"[harness] {len(unmet)} of {len(self.criteria)} requirements in the request have "
                           "no evidence yet (the file they name was not written, or its current contents don't show the change):\n- " + "\n- ".join(unmet) +
                    "\nDo them, then call finish again.")
        if unverifiable and not self.asked_unverifiable:
            self.asked_unverifiable = True
            agent.stats["request_checklist_asks"] = agent.stats.get("request_checklist_asks", 0) + 1
            return (False, "[harness] Before finishing, confirm each of these requirements from the request "
                           "against concrete evidence, and fix any that are not met:\n- " + "\n- ".join(unverifiable))
        return None

    def state(self):
        return {"criteria": self.criteria, "refusals": self.refusals, "progress_mark": self.progress_mark,
                "asked_unverifiable": self.asked_unverifiable, "touched": sorted(self.touched)}

    def load_state(self, data):
        self.__dict__.update({k: v for k, v in data.items() if k in self.state()})
        self.touched = set(self.touched)
