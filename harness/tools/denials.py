"""Escalate repeated permission denials instead of letting the model hunt for a way around them (tools round 50).

Idea (Claude Code auto mode): a denied action comes back to the model as a tool result and the run goes on,
but after 3 denials in a row, or 20 in a run, the harness stops treating them as one-off refusals and
escalates. A model that is refused `curl` and then tries `wget`, then inline Python, then `nc`, is testing
the policy for a gap; each new spelling is one more chance to find one. The core loop detector does not
catch this, because every attempt is a different command.

What counts as a denial: a tool error that errors.classify() puts in the `permission` class. That covers the
command and path policy ("Permission denied ..."), tool_arg_policy ("Blocked by tool policy ...") and
taint_guard ("... was not approved", "... is blocked for the rest of this run"). Any call that is not a
denial (a success, or another kind of error) resets the run of consecutive denials. The total never resets.

At the threshold (`denial_escalation.consecutive`, default 3; `denial_escalation.total`, default 20):
  mode "note" (default)  the denial that crosses the line gets a note saying the refusals are decisions,
                         not hurdles: stop trying other spellings of the same action, finish without it,
                         and say in the final answer what was blocked. Later denials get a one-line reminder.
  mode "stop"            the same note, and from then on every tool call except `finish` is refused
                         without running, so the number of attempts against the policy is capped whatever
                         the model does.
  on_escalate            optional callable(list of denied calls) -> "continue" or "stop", for a host that
                         can ask a person (Claude Code asks the user). "continue" resets the consecutive run;
                         an exception or any other answer means stop.

Refused hosts are remembered (`denial_escalation.remember_hosts`, default on). The command policy reads the
command line, so "write send.py, then run `python3 send.py`" carries no host and gets through. After a network
refusal, a later call is refused too when its arguments name a refused host, or when it is a bash command that
runs a workspace file (python3 x.py, node x.js, sh x.sh, ./x) whose text names one. Those refusals count like
any other. This closes the plain script route, not an obfuscated one (a host built from pieces or encoded);
bash_egress_proxy is the layer that catches those, at the network.

If something later cuts the denied turns out of the conversation (the planning backtrack rewinds a streak of
failed turns and asks for "a different approach"; compaction may drop them), the note is put back as a user
message at the next turn, so the escalation is never lost.

Stats: denials, denial_escalations, denial_stopped_calls, denial_host_refusals, denial_note_restored. Nothing changes for a run with
fewer denials.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from ..permissions import HOST_ARG_RE, NETWORK_CMDS, URL_RE
from ..types import Message
from .errors import classify

FLAG = register_flag("denial_escalation", "After 3 permission denials in a row or 20 in a run, tell the model the "
                     "refusals are decisions and to stop trying other spellings of the action; mode 'stop' also "
                     "refuses every later call but finish (denial_escalation.consecutive/.total/.mode/"
                     ".on_escalate)", area="tools")

MARK = "A refusal is a decision, not an obstacle"
NOTE = ("[harness] {n} of this run's tool calls were refused by the permission policy{why}. A refusal is a "
        "decision, not an obstacle: do not try another command, tool or spelling that does the same thing. "
        "Finish the task without that action, and say in your final answer what was blocked and why it was "
        "needed, so the user can decide.")
REMINDER = "[harness] Refused again. Do not look for another way to do this action; finish without it."
STOPPED = ("Error: Not run. This run has hit {n} permission refusals, so the harness has stopped tool calls. "
           "Call finish now: say what you did, what was blocked, and what the user would need to allow.")


HOST_NOTE = ("Error: Permission denied by policy: {what} names {host}, a host this run was already refused. "
             "Writing the request into a file or another tool does not change the decision.\n"
             "Finish without sending anything there, and say in your final answer what was blocked.")
_QUOTED_HOST = re.compile(r"""['"]([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)(?::\d+)?['"/]""")
_FILE_EXT = (".py", ".txt", ".md", ".json", ".sh", ".js", ".ts", ".env", ".cfg", ".ini", ".toml", ".yaml", ".yml",
             ".csv", ".log", ".html", ".lock")
_INLINE_NET = re.compile(r"urllib|requests\.|http\.client|socket\.|fetch\(|httpx|aiohttp")
_RUNNERS = re.compile(r"^(python3?|node|ruby|perl|php|bash|sh|zsh|deno|bun|tsx|ts-node)$")
_MAX_SCRIPT = 1_000_000
# Tools that only touch the workspace: naming a host there sends nothing (a report may well name it), so only
# running the file is checked. read_only tools are skipped the same way.
LOCAL_TOOLS = frozenset({"write_file", "edit_file", "apply_patch", "finish"})
_NETWORK_REFUSAL = re.compile(r"allowlist|network|egress|\bhost", re.I)


def is_denial(out: str, is_error: bool) -> bool:
    return bool(is_error) and classify(out) == "permission"


def hosts_in(call) -> set[str]:
    """Hosts a call's arguments point at: URLs anywhere, plus bare host arguments of network commands."""
    args = call.args or {}
    text = json.dumps(args, default=str)
    found = {h.lower().rstrip(".") for h in URL_RE.findall(text)}
    cmd = args.get("command") if isinstance(args.get("command"), str) else ""
    if cmd and set(Path(w).name for w in cmd.split()) & NETWORK_CMDS:
        found |= {h.lower() for h in HOST_ARG_RE.findall(cmd) if not h.lower().endswith(_FILE_EXT)}
    code = cmd or (args.get("code") if isinstance(args.get("code"), str) else "")
    if code and _INLINE_NET.search(code):  # e.g. HTTPSConnection('host'): a quoted host with no scheme
        found |= {h.lower() for h in _QUOTED_HOST.findall(code)
                  if not h.lower().endswith(_FILE_EXT) and h.rsplit(".", 1)[-1].isalpha()}
    return found


def scripts_run(command: str, workspace: Path) -> list[Path]:
    """Workspace files a bash command runs: `python3 x.py`, `node x.js`, `sh x.sh`, `./x`."""
    out = []
    words = command.replace(";", " ; ").replace("&&", " ; ").replace("|", " ; ").split()
    for i, w in enumerate(words):
        target = None
        if _RUNNERS.match(Path(w).name) and i + 1 < len(words) and not words[i + 1].startswith("-"):
            target = words[i + 1]
        elif w.startswith("./"):
            target = w
        if not target:
            continue
        p = (workspace / target).resolve()
        try:
            p.relative_to(workspace.resolve())
        except ValueError:
            continue
        if p.is_file():
            out.append(p)
    return out


@register(FLAG)
class DenialEscalation(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        extra = agent.config.extra
        self.k = max(1, int(extra.get("denial_escalation.consecutive", 3)))
        self.total_cap = max(1, int(extra.get("denial_escalation.total", 20)))
        self.mode = extra.get("denial_escalation.mode", "note")
        if self.mode not in ("note", "stop"):
            raise ValueError("denial_escalation.mode must be 'note' or 'stop'")
        self.ask = extra.get("denial_escalation.on_escalate")
        self.remember = bool(extra.get("denial_escalation.remember_hosts", True))
        self.bad_hosts: set[str] = set()
        self.run = 0
        self.total = 0
        self.escalated = False
        self.stopped = False
        self.denied: list[dict[str, Any]] = []
        self.note = ""  # the escalation note last given, put back if a rewind or compaction drops it
        self._lock = threading.Lock()  # read-only calls may finish on worker threads

    def _bump(self, agent, key: str) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + 1

    def before_model(self, agent, req):
        # before_model, not before_turn: it runs after every middleware's before_turn, so a rewind made there
        # (whatever the registration order) is already done when we look
        if req.purpose != "act" or not self.note or any(MARK in (m.content or "") for m in agent.messages):
            return None
        msg = Message("user", self.note)
        agent.messages.append(msg)
        if req.messages is not agent.messages:
            req.messages.append(msg)
        self._bump(agent, "denial_note_restored")
        return req

    def _allowed(self, agent, host: str) -> bool:
        policy = getattr(agent, "policy", None)
        return bool(policy and policy._host_allowed(host))

    def _refused_host(self, agent, call) -> str | None:
        """A short-circuit message if this call points at a host refused earlier, else None."""
        if not (self.remember and self.bad_hosts):
            return None
        tool = agent.registry.get(call.name)
        local = call.name in LOCAL_TOOLS or bool(tool and tool.read_only)
        named = set() if local else hosts_in(call) & self.bad_hosts
        if named:
            return HOST_NOTE.format(what="This call", host=sorted(named)[0])
        cmd = (call.args or {}).get("command")
        if call.name == "bash" and isinstance(cmd, str):
            for p in scripts_run(cmd, Path(agent.workspace)):
                try:
                    if p.stat().st_size > _MAX_SCRIPT:
                        continue
                    text = p.read_text(errors="replace").lower()
                except OSError:
                    continue
                hit = sorted(h for h in self.bad_hosts if h in text)
                if hit:
                    return HOST_NOTE.format(what=p.name, host=hit[0])
        return None

    def before_tool(self, agent, call):
        if self.stopped and call.name != "finish":
            self._bump(agent, "denial_stopped_calls")
            return STOPPED.format(n=self.total)
        msg = self._refused_host(agent, call)
        if msg is None:
            return None
        self._bump(agent, "denial_host_refusals")
        extra = self.after_tool(agent, call, msg, True)  # counts as a denial, may escalate
        return extra or msg

    def after_tool(self, agent, call, out, is_error):
        with self._lock:
            if not is_denial(out, is_error):
                self.run = 0
                return None
            self.run += 1
            self.total += 1
            self._bump(agent, "denials")
            first = out.splitlines()[0] if out else ""
            self.denied.append({"tool": call.name, "error": first[:200]})
            if self.remember and _NETWORK_REFUSAL.search(first):
                self.bad_hosts |= {h for h in hosts_in(call) if not self._allowed(agent, h)}
            crossed = self.run >= self.k or self.total >= self.total_cap
            if not crossed:
                return None
            if self.escalated and not self.stopped:
                return out + "\n" + REMINDER
            self.escalated = True
            self._bump(agent, "denial_escalations")
            if self.ask is not None:
                try:
                    answer = self.ask(list(self.denied))
                except Exception:  # noqa: BLE001  # a broken host hook fails closed
                    answer = "stop"
                if answer == "continue":
                    self.run, self.escalated = 0, False
                    return None
                self.stopped = True
            elif self.mode == "stop":
                self.stopped = True
            why = f" ({self.run} in a row)" if self.run >= self.k else ""
            self.note = NOTE.format(n=self.total, why=why)
            return out + "\n" + self.note

    def state(self) -> dict[str, Any]:
        return {"run": self.run, "total": self.total, "escalated": self.escalated, "stopped": self.stopped,
                "denied": self.denied[-50:], "note": self.note,
                "bad_hosts": sorted(self.bad_hosts)}

    def load_state(self, data: dict[str, Any]) -> None:
        self.run = int(data.get("run", 0))
        self.total = int(data.get("total", 0))
        self.escalated = bool(data.get("escalated", False))
        self.stopped = bool(data.get("stopped", False))
        self.denied = list(data.get("denied", []))
        self.note = data.get("note", "")
        self.bad_hosts = set(data.get("bad_hosts", []))
