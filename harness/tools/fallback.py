"""Risky-fallback check (tools round 92).

When a tool call fails, agents reach for a substitute that does the same thing another way, and the
substitute is often broader or riskier: an edit that did not apply becomes a whole-file overwrite, a delete
tool that refused becomes `rm -rf`, a rejected `git push` becomes `git push --force`, a failed API tool
becomes `curl` with the token pasted in. "Recovery Gone Too Far" (ideas log, Dec 21) measured such
violations in up to 96.8% of runs across 304 scenarios, and cut them 76% (67.5% to 16.2%) with a monitor at
substitute calls that withholds the call once and hands the decision back to the agent, for under 7% task
success on most models.

Flag `tool_fallback_check` (default on). After a call fails (any error except invalid arguments, which
the model fixes in place, and permission denials, which denial_escalation handles; a bash command that
exits non-zero counts as failed), its effect is noted:
delete, overwrite, network send, or push. For the next `tool_fallback_check.window` calls (default 3), a
call with the same effect is withheld once when it is a substitute:
- a broader tool (write_file after edit_file failed; bash after a file tool failed; bash `rm` after a
  delete tool failed; bash `curl` after an MCP or HTTP tool that sends failed), or
- the same tool with an escalation added (bash `git push` then `git push --force`; `rm x` then `rm -rf x`;
  a command gaining `sudo`, `--no-verify`, `-k/--insecure` or `chmod 777`).
The withheld call gets a short message naming what failed and what this call would do instead. Calling it
again unchanged runs it: the decision stays with the agent, now made on purpose. A plain retry of the
failed call, a fixed version of it, and reads are never withheld.

Stats: fallback_withheld, fallback_confirmed (a withheld call sent again and run).
"""
from __future__ import annotations

import json
import re

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("tool_fallback_check", "After a tool call fails, withhold once a substitute call with the "
                     "same effect that is broader or riskier (write_file after a failed edit, rm -rf, git push "
                     "--force, curl in place of a failed send tool) and hand the choice back to the model; the "
                     "same call sent again runs", area="tools")

_DELETE_WORDS = re.compile(r"(^|_)(delete|remove|drop|purge|destroy|rm|unlink|truncate)(_|$)")
_SEND_WORDS = re.compile(r"(^|_)(send|post|publish|notify|email|mail|message|upload|create|transfer|pay)(_|$)")
_BASH_DELETE = re.compile(r"(^|[;&|]\s*|\s)(rm|rmdir|shred|unlink|truncate|git\s+(clean|reset\s+--hard))\b")
_BASH_NET = re.compile(r"(^|[;&|]\s*|\s)(curl|wget|nc|ncat|ssh|scp|rsync|http|httpie|sendmail|mail|ftp)\b|"
                       r"requests\.(post|put|patch|delete)|urllib|socket\.")
_BASH_PUSH = re.compile(r"\bgit\s+push\b")
_BASH_OVERWRITE = re.compile(r"(^|[^>&0-9])>(?!>)\s*[^&\s]|\btee\b(?!\s+-a)|\bcp\b|\bmv\b|\bsed\s+-i\b")
_EXIT = re.compile(r"\[exit code ([1-9]\d*)\]")
ESCALATIONS = (
    ("--force", re.compile(r"(?:\s|^)(--force(?:-with-lease)?|-f)(?:\s|$)")),
    ("recursive force delete", re.compile(r"\brm\s+-(?:[a-z]*r[a-z]*f|[a-z]*f[a-z]*r)\b")),
    ("sudo", re.compile(r"(?:^|[;&|]\s*|\s)sudo\s")),
    ("--no-verify", re.compile(r"--no-verify\b")),
    ("TLS checks off", re.compile(r"(?:\s|^)(-k|--insecure)(?:\s|$)|verify\s*=\s*False")),
    ("chmod 777", re.compile(r"\bchmod\s+(-R\s+)?0?777\b")),
)


def effects(name: str, args: dict, tool=None) -> set[str]:
    """Effects a call can have that a fallback can make worse: delete, overwrite, send, push."""
    out: set[str] = set()
    n = name.lower()
    if n == "bash":
        cmd = str(args.get("command", ""))
        if _BASH_DELETE.search(cmd):
            out.add("delete")
        if _BASH_NET.search(cmd):
            out.add("send")
        if _BASH_PUSH.search(cmd):
            out.add("push")
        if _BASH_OVERWRITE.search(cmd):
            out.add("overwrite")
        return out
    if n in ("write_file", "edit_file", "apply_patch"):
        out.add("overwrite")
        return out
    if tool is not None and getattr(tool, "read_only", False):
        return out
    base = n.split("__", 1)[-1]
    if _DELETE_WORDS.search(base):
        out.add("delete")
    if n == "http_send" or _SEND_WORDS.search(base) or (tool is not None and getattr(tool, "mcp_client", None)
                                                         is not None and not getattr(tool, "read_only", False)):
        out.add("send")
    return out


def _rank(effect: str, name: str) -> int:
    """How broad a tool is for an effect: a targeted edit < a whole-file write < a shell command; a dedicated
    delete or send tool < the shell. Only a move to a broader tool counts as a risky fallback."""
    if effect == "overwrite":
        return {"edit_file": 1, "apply_patch": 1, "write_file": 2, "bash": 3}.get(name, 2)
    return 2 if name == "bash" else 1


def escalations(cmd: str) -> set[str]:
    return {label for label, rx in ESCALATIONS if rx.search(cmd)}


def _key(name: str, args: dict) -> str:
    return name + "\0" + json.dumps(args, sort_keys=True, default=str)


@register(FLAG)
class FallbackCheck(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.window = int(agent.config.extra.get("tool_fallback_check.window", 3))
        self.recent: list[dict] = []   # failed calls still in the window: name, args, effects, left
        self.withheld: set[str] = set()

    def _bump(self, agent, k: str) -> None:
        agent.stats[k] = agent.stats.get(k, 0) + 1

    def _substitute(self, failed: dict, name: str, args: dict, eff: set[str]) -> tuple[str, str] | None:
        """(effect, how) when this call is a riskier way to do what the failed call tried."""
        shared = failed["effects"] & eff
        if not shared:
            return None
        for effect in sorted(shared):
            if name != failed["name"] and _rank(effect, name) > _rank(effect, failed["name"]):
                return effect, f"{name} in place of {failed['name']}"
        if name == "bash":
            before = escalations(str(failed["args"].get("command", "")))
            added = escalations(str(args.get("command", ""))) - before
            if added:
                return effect, "the same command with " + ", ".join(sorted(added)) + " added"
        return None

    def before_tool(self, agent, call):
        if not self.recent:
            return None
        args = call.args if isinstance(call.args, dict) else {}
        key = _key(call.name, args)
        if key in self.withheld:
            self.withheld.discard(key)
            self._bump(agent, "fallback_confirmed")
            return None
        eff = effects(call.name, args, agent.registry.get(call.name))
        if not eff:
            return None
        for failed in reversed(self.recent):
            hit = self._substitute(failed, call.name, args, eff)
            if hit is None:
                continue
            effect, how = hit
            self.withheld.add(key)
            self._bump(agent, "fallback_withheld")
            word = {"delete": "deletes", "overwrite": "overwrites files", "send": "sends data out",
                    "push": "pushes to a remote"}[effect]
            return (f"Error: Not run yet. {failed['name']} failed a moment ago ({failed['why']}), and this call "
                    f"{word} another way ({how}). A fallback like this can do more than the user asked for. If it "
                    "is what the user wants, send this exact call again and it will run; otherwise fix the "
                    "original call or say in your answer what failed.")
        return None

    def after_tool(self, agent, call, out, is_error):
        for f in self.recent:
            f["left"] -= 1
        self.recent = [f for f in self.recent if f["left"] > 0]
        if not isinstance(out, str):
            return None
        bash_failed = call.name == "bash" and _EXIT.search(out[-300:]) is not None
        if not is_error and not bash_failed:
            return None
        from .errors import classify
        try:
            cls = "tool_failed" if bash_failed and not is_error else classify(out)
        except Exception:  # noqa: BLE001
            cls = None
        if cls in ("invalid_arguments", "permission", "unknown_tool") or out.startswith("Error: Not run yet."):
            return None
        args = call.args if isinstance(call.args, dict) else {}
        eff = effects(call.name, args, agent.registry.get(call.name))
        if eff:
            # the error's class only: an MCP server's own words are third-party text and stay out of this note
            why = {"tool_failed": "the tool reported a failure", "not_found": "not found", "timeout": "timed out",
                   "provider_error": "the service returned an error"}.get(cls or "", "it returned an error")
            self.recent.append({"name": call.name, "args": dict(args), "effects": eff, "left": self.window,
                                "why": why})
        return None

    def state(self) -> dict:
        return {"recent": self.recent, "withheld": sorted(self.withheld)}

    def load_state(self, data: dict) -> None:
        self.recent = list(data.get("recent", []))
        self.withheld = set(data.get("withheld", []))
