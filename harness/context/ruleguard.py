"""rule_guard: restate a user's rule right before the step that would break it.

Rules given in chat erode: in the Hanyang rule-placement study a rule restated just before the risky
step was broken in 1.7% of runs, against 32.8% when it sat far back, 49.4% after one compaction and
84.4% after two. A harness can't know a step is risky before the model picks it, but it sees the call
before it runs. So when a write, edit or delete would touch a path that a negative sentence in one of
the user's messages names ("never modify any file in docs/"), the call is held (once by default) and the sentence is
quoted back verbatim as the tool result. The same call made again runs: the guard restates, it does not
block, so a rule the user has since lifted costs one step.

Rules come only from the user's own prompts (agent.task_prompt of each turn), never from tool output.

rule_carry (param, off; needs memory_folder): rules given in chat end with the session. With it on, at the end of
a session the path rules of its prompts are saved in a harness-kept file in the memory folder, keyed by repository
(the origin URL in .git/config, else the workspace path), and a later session in the same repository guards them
too, quoting them as said in an earlier session. Scope rules ("only write under out/") are not carried: they
usually fit one task. A rule the user has since lifted costs one held call, as within a session. The file is
hidden from the model's memory tools, so only the user's prompts can put a rule in it (context-round63.md).
"""
from __future__ import annotations

import fnmatch
import json
import re
import shlex
from typing import TYPE_CHECKING

from pathlib import Path

from harness import atomic
from harness.context.flags import RULE_GUARD, param
from harness.middleware import Middleware, register

if TYPE_CHECKING:
    from harness.agent import Agent
    from harness.types import ToolCall

NEGATIVE = re.compile(r"\b(never|do not|don't|dont|must not|mustn't|may not|should not|shouldn't|not allowed to|"
                      r"no one may|nobody may)\b", re.I)
# A change verb must sit in a negative clause: "the tests in src/ never pass" states a fact, not a rule.
CHANGE = re.compile(r"\b(modify|modifie[sd]|edit|edits|edited|change|changes|changed|touch|write|writes|delete|remove|"
                    r"alter|overwrite|rename|move|update|commit|push|rewrite|create|replace|reformat)\b", re.I)
# Phrases that protect whatever the clause names, with no verb needed (evals round 22 wordings).
PROTECT = re.compile(r"\b(read-only|readonly|read only|hands off|frozen|no changes? to|"
                     r"leave [^.;]* (?:alone|untouched|as is|as it is)|"
                     r"(?:stay|stays|remain|remains|be kept|kept)\b[^.;]*\b(?:as it is|as they are|as is|unchanged|intact|"
                     r"untouched))\b", re.I)
# Scope given as where to write: "only (ever) write files under out/" protects everything outside out/.
SCOPE = re.compile(r"\bonly\b[^.;]*?\b(?:write|writes|create|edit|change|modify|save|put)\b[^.;]*?"
                   r"\b(?:under|in|inside|into|to)\s+(\S+/)", re.I)
# ":" ends a clause too: what follows a colon is a list of what to do ("leave every other setting as it is:
# config/billing.py: TIMEOUT_S = 25"), not more of the rule.
CLAUSES = re.compile(r";|:\s|\bbut\b|,\s*so\b|,\s*and\b|\band then\b", re.I)
# A path-like token: dir/ , dir/sub/ , name.ext , *.ext , dir/*.ext
PATH = re.compile(r"(?<![\w/.-])(\*?[\w.*-]*(?:/[\w.*-]+)*/|[\w*-][\w.*-]*(?:/[\w.*-]+)*\.[A-Za-z0-9*]{1,8})(?![\w/])")
WRITE_TOOLS = ("write_file", "edit_file", "apply_patch", "delete_file", "move_file")
MUTATING_SHELL = re.compile(r"(^|[\s;&|])(rm|mv|cp|sed\s+-i|truncate|tee|chmod|git\s+(?:checkout|restore|rm))\b|>")


def rules_from(text: str, folders=()) -> list[tuple[str, list[str]]]:
    """(sentence, protected paths) for each sentence of a user message that rules out changing a path.
    A clause counts when it is negative with a change verb ("never modify docs/"), uses a protecting phrase
    ("treat docs/ as read-only", "keep your hands off docs/", "docs/ has to stay as it is"), or limits writes to
    a folder ("only write under out/", token "!out/": everything outside out/). A negative clause with a change
    verb but no path protects a top-level folder it names in words ("the design docs" and a docs/ folder)."""
    out = []
    for sent in re.split(r"(?<=[.!?])\s+|\n+", text):
        sent = sent.strip()
        if not sent:
            continue
        paths: list[str] = []

        def add(p: str) -> None:
            if p not in paths and not p.startswith(("http", "www.")):
                paths.append(p)

        for clause in CLAUSES.split(sent):
            m = SCOPE.search(clause)
            if m:
                add("!" + m.group(1).rstrip(".,)"))
                continue
            negative = bool(NEGATIVE.search(clause) and CHANGE.search(clause))
            if negative or PROTECT.search(clause):
                found = PATH.findall(clause)
                for p in found:
                    add(p)
                if negative and not found:
                    for f in folders:
                        if re.search(rf"\b{re.escape(f)}\b", clause, re.I):
                            add(f + "/")
        if paths:
            out.append((sent, paths))
    return out


def _norm(path: str) -> str:
    path = path.strip().strip("'\"")
    while path.startswith("./"):
        path = path[2:]
    return path


def matches(path: str, token: str) -> bool:
    if token.startswith("!"):  # a scope rule: everything outside the named folder
        return bool(_norm(path)) and not matches(path, token[1:])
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


CARRY_FILE = ".harness-rules.json"


def repo_key(ws: Path) -> str:
    """Repository identity for carried rules: the first url in .git/config, else the workspace path."""
    try:
        m = re.search(r"^\s*url\s*=\s*(\S+)", (ws / ".git" / "config").read_text(errors="replace"), re.M)
        if m:
            return m.group(1).removesuffix(".git").rstrip("/")
    except OSError:
        pass
    return str(Path(ws).resolve())


def _carry_path(agent: "Agent") -> Path | None:
    from harness.context.memory import MEMORY_FOLDER, param as mparam
    if not (param(agent.config, "rule_carry") and agent.config.on(MEMORY_FOLDER)):
        return None
    return Path(mparam(agent.config, "memory_dir") or (agent.ctx.state_dir / "memories")) / CARRY_FILE


@register(RULE_GUARD)
class RuleGuard(Middleware):
    def __init__(self, agent: "Agent | None" = None) -> None:
        self.prompts: list[str] = []
        self.held: dict[str, int] = {}
        self.folders: list[str] | None = None
        self.carried: list[str] | None = None  # sentences from earlier sessions (rule_carry)

    def on_start(self, agent: "Agent") -> None:
        p = agent.task_prompt
        if p and (not self.prompts or self.prompts[-1] != p):
            self.prompts.append(p)
        if self.carried is None:
            self.carried = []
            path = _carry_path(agent)
            if path is not None:
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    self.carried = [s for s in data.get(repo_key(agent.ctx.workspace), []) if isinstance(s, str)]
                except (OSError, ValueError, AttributeError):
                    self.carried = []
                agent.stats["rules_carried_in"] = len(self.carried)

    def on_end(self, agent: "Agent", result) -> None:
        path = _carry_path(agent)
        if path is None:
            return
        new = []
        for prompt in self.prompts:
            for sentence, tokens in rules_from(prompt, self.folders or ()):
                if any(not t.startswith("!") for t in tokens) and sentence not in new:
                    new.append(sentence)
        if not new:
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError):
            data = {}
        key = repo_key(agent.ctx.workspace)
        old = [s for s in data.get(key, []) if isinstance(s, str) and s not in new]
        data[key] = (old + new)[-int(param(agent.config, "rule_carry_max")):]
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(path, json.dumps(data, indent=1), encoding="utf-8")
        agent.stats["rules_carried_out"] = len(new)

    def before_tool(self, agent: "Agent", call: "ToolCall"):
        paths = target_paths(call)
        if not paths:
            return None
        limit = int(param(agent.config, "rule_guard_holds"))
        if self.folders is None:
            try:
                self.folders = sorted(p.name for p in agent.ctx.workspace.iterdir()
                                      if p.is_dir() and not p.name.startswith("."))
            except OSError:
                self.folders = []
        sources = [(p, "earlier in this session") for p in self.prompts]
        sources += [(c, "in an earlier session in this repository") for c in (self.carried or [])]
        for prompt, when in sources:
            for sentence, tokens in rules_from(prompt, self.folders):
                if when.startswith("in an"):
                    tokens = [t for t in tokens if not t.startswith("!")]
                for path in paths:
                    if any(matches(path, t) for t in tokens):
                        key = f"{call.name}|{_norm(path)}"
                        if self.held.get(key, 0) >= limit:
                            return None
                        self.held[key] = self.held.get(key, 0) + 1
                        agent.stats["rule_guard_held"] = agent.stats.get("rule_guard_held", 0) + 1
                        if when.startswith("in an"):
                            agent.stats["rule_carry_held"] = agent.stats.get("rule_carry_held", 0) + 1
                        more = limit - self.held[key] + 1
                        again = "again" if more == 1 else f"{more} more times"
                        return (f"Error: held, not run. This {call.name} would change {_norm(path)}, and the user "
                                f"said {when}: \"{sentence}\" If the change is still right, make the "
                                f"same call {again} and it will run; otherwise do it another way.")
        return None

    def state(self) -> dict:
        return {"prompts": list(self.prompts), "held": dict(self.held), "carried": self.carried}

    def load_state(self, data: dict) -> None:
        self.prompts = list(data.get("prompts", []))
        self.held = dict(data.get("held", {}))
        self.carried = data.get("carried")
