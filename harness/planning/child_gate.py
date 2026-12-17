"""Sub-agent finish gate: a child may not finish before writing the files its task names.

A child has no verifier, todo gate or completion checklist (subagents.py turns the last two off),
so a premature "done" from a child goes straight back to the caller as a success. When the caller
asked the child to write a file and hand back only its path (the research-system pattern: workers
write artifacts, the lead keeps references), the caller can't see that the file is missing either.

This gate takes the output paths from the child's own task text: a path that follows a write verb
("write ... to config/part_0.txt", "save the table as out.csv", "create notes.md"). Paths the task
only reads are not targets. At finish, each target must have been written by a successful write
tool call, or be a file that did not exist when the child started and does now (a shell redirect).
It applies only to sub-agents (depth >= 1); a top-level run has the verifier and the todo gate.

Parameters (HarnessConfig.extra):
    subagent_finish_gate.max_refusals   default 3   consecutive refusals with no progress in between
"""
from __future__ import annotations

import re

from harness.config import register_flag
from harness.middleware import Middleware, register

from .request_checklist import WRITE_TOOLS

CHILD_GATE = register_flag("subagent_finish_gate",
                           "A sub-agent cannot finish before writing the files its task names",
                           area="planning", default=False)

_PATH = r"[`'\"]?((?:[\w.-]+/)*[\w-]+\.[A-Za-z0-9]{1,6})(?![\w/-])"
TARGET_RES = (
    re.compile(r"\b(?:write|save|store|put|output|append|dump|export)\b[^.\n]{0,120}?\b(?:to|into|in|as|at)\s+" + _PATH, re.I),
    re.compile(r"\b(?:write|create|save|produce|generate|update|edit)\s+(?:a\s+|the\s+|new\s+)?(?:file\s+)?" + _PATH, re.I),
)


def targets(task: str) -> list[str]:
    out: list[str] = []
    for rx in TARGET_RES:
        for m in rx.finditer(task or ""):
            p = m.group(1).lstrip("./")
            if p not in out:
                out.append(p)
    return out


@register(CHILD_GATE)
class SubagentFinishGate(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.targets: list[str] = []
        self.existed: set[str] = set()
        self.touched: set[str] = set()
        self.refusals = 0
        self.progress_mark = -1

    def on_start(self, agent):
        if agent.depth < 1:
            return
        task = (agent.task_prompt or "").split("\n\nWhen done, call finish")[0]
        self.targets = targets(task)
        self.existed = {p for p in self.targets if (agent.workspace / p).exists()}

    def after_tool(self, agent, call, out, is_error):
        if self.targets and call.name in WRITE_TOOLS and not is_error and (call.args or {}).get("path"):
            self.touched.add(str(call.args["path"]).lstrip("./"))
        return None

    def missing(self, agent) -> list[str]:
        return [p for p in self.targets
                if p not in self.touched and (p in self.existed or not (agent.workspace / p).is_file())]

    def on_finish(self, agent, summary):
        if not self.targets:
            return None
        miss = self.missing(agent)
        progress = agent.stats["tool_calls"] - agent.stats["tool_errors"]
        if progress != self.progress_mark:
            self.refusals = 0
        if miss and self.refusals < int(agent.config.extra.get("subagent_finish_gate.max_refusals", 3)):
            self.refusals += 1
            self.progress_mark = progress
            agent.stats["subagent_gate_refusals"] = agent.stats.get("subagent_gate_refusals", 0) + 1
            return (False, "[harness] Your task asks you to write " + ", ".join(miss) +
                    ", and it has not been written yet. Write it, then call finish again.")
        return None

    def state(self):
        return {"targets": self.targets, "existed": sorted(self.existed), "touched": sorted(self.touched),
                "refusals": self.refusals, "progress_mark": self.progress_mark}

    def load_state(self, data):
        self.__dict__.update({k: v for k, v in data.items() if k in self.state()})
        self.existed, self.touched = set(self.existed), set(self.touched)
