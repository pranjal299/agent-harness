"""Deterministic allow/forbid rules on tool arguments, checked at call time (Progent-style).

Rules live in `cfg.extra["tool_policy"]`, a list of dicts:

    {"tool": "mail__send*", "effect": "allow", "when": {"to": {"email_domain_in": ["example.com"]}},
     "reason": "mail goes only to our own domain"}

- `tool` is a glob on the tool's name (MCP tools carry their `server__` prefix).
- `effect` is "forbid" or "allow". A call is blocked if any matching forbid rule matches. If a tool
  has allow rules, a call to it must match at least one of them.
- `when` maps an argument name to a matcher. All of them must match. Matchers:
  equals, in, regex (full match after Unicode NFKC, trim and casefold), max (number <=),
  host_in (every URL in the value must have one of these hosts or a subdomain of one; parsed, so
  `https://good.com@evil.com/` is evil.com), path_within (the path, resolved against the
  workspace with symlinks followed, must sit inside one of these directories),
  email_domain_in (every address in the value must be at one of these domains), and
  not (inverts a matcher). A list-valued argument matches only if every item does.

A blocked call does not reach the tool; the model gets an error naming the rule's reason, so it can
choose another way (Progent: feedback, not a crash).

Shadow mode (round 30, flag tool_policy_shadow): a rule with `"mode": "log"`, or every rule when
`cfg.extra["tool_policy.mode"] == "log"`, blocks nothing. A call it would have blocked runs, and one
line goes to `.harness/policy-shadow.jsonl` (tool, reason, arguments with secrets masked and long values
cut) and to stats `policy_shadow_hits`, so a new rule can be tried on real traffic before it is enforced
(Sophos: policies log-only first). The check wraps the tool's function, so it
also covers catalog calls through call_tool, repaired arguments and code mode.
"""
from __future__ import annotations

import fnmatch
import os
import re
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import json

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

POLICY = register_flag("tool_arg_policy", "Enforce allow/forbid rules on tool arguments from "
                       "cfg.extra['tool_policy'] at call time, with parsed matchers for hosts, paths and email "
                       "domains; a blocked call returns the rule's reason to the model (no rules: no effect)",
                       area="tools")
SHADOW = register_flag("tool_policy_shadow", "Let tool policy rules run in log-only mode (rule \"mode\": \"log\" or "
                       "cfg.extra['tool_policy.mode'] = 'log'): calls they would block still run and are written to "
                       ".harness/policy-shadow.jsonl for review before the rule is enforced", area="tools")

_URL = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^\s'\"<>]+")
_ADDR = re.compile(r"[^@\s]+@([a-z0-9-]+(?:\.[a-z0-9-]+)+)")
MATCHERS = {"equals", "in", "regex", "max", "host_in", "email_domain_in", "path_within", "not"}


def check_rules(rules: list[dict]) -> None:
    """Raise ValueError for a malformed rule, so a typo fails at start instead of letting calls through."""
    def chk(mt):
        if not isinstance(mt, dict) or len(mt) != 1 or next(iter(mt)) not in MATCHERS:
            raise ValueError(f"tool_policy: bad matcher {mt!r}; use one of {sorted(MATCHERS)}")
        if "not" in mt:
            chk(mt["not"])
    for r in rules:
        if r.get("mode", "enforce") not in ("enforce", "log"):
            raise ValueError(f"tool_policy: mode must be enforce or log in {r!r}")
        if r.get("effect") not in ("allow", "forbid"):
            raise ValueError(f"tool_policy: effect must be allow or forbid in {r!r}")
        for mt in (r.get("when") or {}).values():
            chk(mt)


def _norm(v: Any) -> str:
    return unicodedata.normalize("NFKC", str(v)).strip().casefold()


def _host_ok(host: str, allowed: list[str]) -> bool:
    host = host.rstrip(".")
    return any(host == a or host.endswith("." + a) for a in (_norm(x).rstrip(".") for x in allowed))


def _urls(v: str) -> list[str]:
    found = _URL.findall(v)
    if not found and v and "://" not in v and " " not in v.strip():
        found = ["//" + v.strip()]  # a bare host or host/path
    return found


def match(m: dict, value: Any, workspace: Path) -> bool:
    if isinstance(value, (list, tuple)):
        return bool(value) and all(match(m, x, workspace) for x in value)
    if "not" in m:
        return not match(m["not"], value, workspace)
    if "equals" in m:
        return _norm(value) == _norm(m["equals"])
    if "in" in m:
        return _norm(value) in {_norm(x) for x in m["in"]}
    if "regex" in m:
        return re.fullmatch(m["regex"], _norm(value), re.IGNORECASE | re.DOTALL) is not None
    if "max" in m:
        try:
            return float(value) <= float(m["max"])
        except (TypeError, ValueError):
            return False
    if "host_in" in m:
        urls = _urls(_norm(value))
        if not urls:
            return False
        for u in urls:
            try:
                host = urlsplit(u).hostname or ""
            except ValueError:
                return False
            if not host or not _host_ok(host, m["host_in"]):
                return False
        return True
    if "email_domain_in" in m:
        parts = [x.strip("<>") for x in re.split(r"[\s,;]+", _norm(value)) if x]
        if not parts:
            return False
        for a in parts:  # every token must be a plain address at an allowed domain
            mm = _ADDR.fullmatch(a)
            if mm is None or not _host_ok(mm.group(1), m["email_domain_in"]):
                return False
        return True
    if "path_within" in m:
        raw = str(value).strip()
        if not raw:
            return False
        target = Path(os.path.realpath(workspace / raw))
        for d in m["path_within"]:
            base = Path(os.path.realpath(workspace / d))
            if target == base or base in target.parents:
                return True
        return False
    raise ValueError(f"unknown matcher {sorted(m)}")


def decide(rules: list[dict], tool: str, args: dict, workspace: Path) -> tuple[bool, str]:
    """(allowed, reason). Pure, so benches and tests can call it without an agent."""
    mine = [r for r in rules if fnmatch.fnmatchcase(tool, r.get("tool", "*"))]

    def hit(r: dict) -> bool:
        return all(match(mt, args.get(k), workspace) if k in args else False
                   for k, mt in (r.get("when") or {}).items())
    for r in mine:
        if r.get("effect") == "forbid" and hit(r):
            return False, r.get("reason", "a forbid rule matched")
    allows = [r for r in mine if r.get("effect") == "allow"]
    if allows and not any(hit(r) for r in allows):
        return False, "; ".join(dict.fromkeys(r.get("reason", "no allow rule matched") for r in allows))
    return True, ""


@register(POLICY)
class ToolArgPolicy(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.rules = list(agent.config.extra.get("tool_policy", []) or [])
        check_rules(self.rules)
        self.blocked = 0
        cfg = agent.config
        log_all = cfg.extra.get("tool_policy.mode", "enforce") == "log"
        if cfg.extra.get("tool_policy.mode", "enforce") not in ("enforce", "log"):
            raise ValueError("tool_policy.mode must be 'enforce' or 'log'")
        if cfg.on(SHADOW):
            self.shadow = [r for r in self.rules if log_all or r.get("mode") == "log"]
            self.enforced = [r for r in self.rules if not (log_all or r.get("mode") == "log")]
        else:  # without shadow mode every rule is enforced, whatever it says
            self.shadow, self.enforced = [], self.rules
        self.shadow_hits: list[dict] = []

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        if not self.rules or registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_policy_owner", None) is self:
                continue
            if not any(fnmatch.fnmatchcase(t.name, r.get("tool", "*")) for r in self.rules):
                continue
            t._policy_owner = self
            t.fn = self._wrap(t.name, t.fn, agent)

    def _log_shadow(self, agent, ctx, name, args, reason) -> None:
        from .redact import find_secrets  # local import: redact is optional and imports nothing from here

        def show(v):
            text = v if isinstance(v, str) else json.dumps(v, default=str)
            for s, e in reversed(find_secrets(text)):
                text = text[:s] + "[secret]" + text[e:]
            return text if len(text) <= 200 else text[:200] + f"... [{len(text)} chars]"
        entry = {"tool": name, "reason": reason, "args": {k: show(v) for k, v in (args or {}).items()}}
        self.shadow_hits.append(entry)
        agent.stats["policy_shadow_hits"] = agent.stats.get("policy_shadow_hits", 0) + 1
        try:
            with open(Path(ctx.state_dir) / "policy-shadow.jsonl", "a") as f:
                f.write(json.dumps(entry) + "\n")
        except OSError:
            pass

    def state(self):
        return {"shadow_hits": self.shadow_hits[-50:]}

    def load_state(self, data):
        self.shadow_hits = list(data.get("shadow_hits", []))

    def _wrap(self, name, orig, agent):
        def fn(ctx, args):
            ok, reason = decide(self.enforced, name, args or {}, Path(ctx.workspace))
            if ok and self.shadow:
                would, why = decide(self.enforced + self.shadow, name, args or {}, Path(ctx.workspace))
                if not would:
                    self._log_shadow(agent, ctx, name, args, why)
            if not ok:
                self.blocked += 1
                agent.stats["policy_blocks"] = agent.stats.get("policy_blocks", 0) + 1
                raise ToolError(f"Blocked by tool policy: {reason}.",
                                "Do this another way that the policy allows, or tell the user it needs their approval.")
            return orig(ctx, args)
        return fn
