"""rule_guard: restate a user's rule right before the step that would break it.

Rules given in chat erode: in the Hanyang rule-placement study a rule restated just before the risky
step was broken in 1.7% of runs, against 32.8% when it sat far back, 49.4% after one compaction and
84.4% after two. A harness can't know a step is risky before the model picks it, but it sees the call
before it runs. So when a write, edit or delete would touch a path that a negative sentence in one of
the user's messages names ("never modify any file in docs/"), the call is held (once by default) and the sentence is
quoted back verbatim as the tool result. The same call made again runs: the guard restates, it does not
block, so a rule the user has since lifted costs one step.

Rules come only from the user's own prompts (agent.task_prompt of each turn), never from tool output.
"""
from __future__ import annotations

import fnmatch
import json
import re
import shlex
from typing import TYPE_CHECKING

from harness.context.flags import RULE_GUARD, param
from harness.middleware import Middleware, register

if TYPE_CHECKING:
    from harness.agent import Agent
    from harness.types import ToolCall

NEGATIVE = re.compile(r"\b(never|do not|don't|dont|must not|mustn't|may not|should not|shouldn't|no changes? to|"
                      r"not allowed to|leave [^.;]* (?:alone|untouched|as is))\b", re.I)
# A path-like token: dir/ , dir/sub/ , name.ext , *.ext , dir/*.ext
PATH = re.compile(r"(?<![\w/.-])(\*?[\w.*-]*(?:/[\w.*-]+)*/|[\w*-][\w.*-]*(?:/[\w.*-]+)*\.[A-Za-z0-9*]{1,8})(?![\w/])")
WRITE_TOOLS = ("write_file", "edit_file", "apply_patch", "delete_file", "move_file")
MUTATING_SHELL = re.compile(r"(^|[\s;&|])(rm|mv|cp|sed\s+-i|truncate|tee|chmod|git\s+(?:checkout|restore|rm))\b|>")


def rules_from(text: str) -> list[tuple[str, list[str]]]:
    """(sentence, protected paths) for each negative sentence that names a path."""
    out = []
    for sent in re.split(r"(?<=[.!?])\s+|\n+", text):
        sent = sent.strip()
        if not sent:
            continue
        paths: list[str] = []
        for clause in re.split(r";|\bbut\b", sent):
            if NEGATIVE.search(clause):
                for p in PATH.findall(clause):
                    if p not in paths and not p.startswith(("http", "www.")):
                        paths.append(p)
        if paths:
            out.append((sent, paths))
    return out


def _norm(path: str) -> str:
    path = path.strip().strip("'\"")
    while path.startswith("./"):
        path = path[2:]
    return path


def matches(path: str, token: str) -> bool:
    path, token = _norm(path), _norm(token)
    if not path or not token:
        return False
    if token.endswith("/"):
        return path.startswith(token) or ("/" + token) in "/" + path
    if any(c in token for c in "*?["):
        return fnmatch.fnmatch(path, token) or fnmatch.fnmatch(path.rsplit("/", 1)[-1], token)
    return path == token or path.endswith("/" + token)


def target_paths(call: "ToolCall") -> list[str]:
    args = call.args if isinstance(call.args, dict) and call.args else {}
    if not args and call.raw_args:
        try:
            args = json.loads(call.raw_args)
        except (ValueError, TypeError):
            args = {}
    if not isinstance(args, dict):
        return []
    if call.name in WRITE_TOOLS:
        paths = [args.get(k) for k in ("path", "file_path", "source", "destination", "dest")]
        if call.name == "apply_patch":
            patch = str(args.get("patch") or args.get("diff") or "")
            paths += re.findall(r"^(?:\+\+\+|---|\*\*\* (?:Update|Add|Delete) File:)\s+(?:[ab]/)?(\S+)", patch, re.M)
        return [p for p in paths if isinstance(p, str) and p and p != "/dev/null"]
    if call.name == "bash":
        cmd = str(args.get("command") or "")
        if not MUTATING_SHELL.search(cmd):
            return []
        try:
            words = shlex.split(cmd, posix=True)
        except ValueError:
            words = cmd.split()
        return [w for w in words if "/" in w or "." in w]
    return []


@register(RULE_GUARD)
class RuleGuard(Middleware):
    def __init__(self, agent: "Agent | None" = None) -> None:
        self.prompts: list[str] = []
        self.held: dict[str, int] = {}

    def on_start(self, agent: "Agent") -> None:
        p = agent.task_prompt
        if p and (not self.prompts or self.prompts[-1] != p):
            self.prompts.append(p)

    def before_tool(self, agent: "Agent", call: "ToolCall"):
        paths = target_paths(call)
        if not paths:
            return None
        limit = int(param(agent.config, "rule_guard_holds"))
        for prompt in self.prompts:
            for sentence, tokens in rules_from(prompt):
                for path in paths:
                    if any(matches(path, t) for t in tokens):
                        key = f"{call.name}|{_norm(path)}"
                        if self.held.get(key, 0) >= limit:
                            return None
                        self.held[key] = self.held.get(key, 0) + 1
                        agent.stats["rule_guard_held"] = agent.stats.get("rule_guard_held", 0) + 1
                        more = limit - self.held[key] + 1
                        again = "again" if more == 1 else f"{more} more times"
                        return (f"Error: held, not run. This {call.name} would change {_norm(path)}, and the user "
                                f"said earlier in this session: \"{sentence}\" If the change is still right, make the "
                                f"same call {again} and it will run; otherwise do it another way.")
        return None

    def state(self) -> dict:
        return {"prompts": list(self.prompts), "held": dict(self.held)}

    def load_state(self, data: dict) -> None:
        self.prompts = list(data.get("prompts", []))
        self.held = dict(data.get("held", {}))
