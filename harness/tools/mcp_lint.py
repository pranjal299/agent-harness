"""Lint MCP tool descriptions for the smells that hurt tool choice, and disclose undocumented effects (tools round 54).

Idea from the research log: "From Docs to Descriptions" (arXiv 2602.18914) sorted the description problems in
10,831 MCP servers into 18 smells over four dimensions. Fixing a server's descriptions to the standard raised the
odds a model picked it from 20% to 72% against equivalent servers. By dimension the gains were functionality
+11.6% (names, purpose, trigger conditions), accuracy +8.8% and information completeness +5.9% (parameters,
return values, side effects). Repeated tool names were the commonest smell (73% of servers).

Most of those smells need a reader to judge. This module checks the ones a rule can decide, from the spec alone:

    no_description         empty, or only restates the tool's name
    short_description      fewer than 6 words
    generic_name           the server's own name for it says nothing (search, get_data, run, read_file ...)
    repeated_name          two connected servers use the same tool name
    params_undocumented    a parameter with no description (an enum or a const counts as documented)
    param_type_missing     a parameter with no type
    no_returns             no outputSchema, and the description never says what comes back
    side_effects_undocumented
                           not read-only, and the description never says what it changes
    no_trigger             the description never says when to use it
    clutter                over 1,200 characters

Two switches:
- mcp_description_lint (the round 11 load-time lint flag, now also this report): every MCP tool's smells go to
  .harness/mcp-lint.json, by server and tool, for whoever owns the server, and to the stats. Nothing changes.
- mcp_effect_disclosure: a tool with side_effects_undocumented gets one short line appended to its description
  when it is loaded (mcp_config.prepare_tool, also on a refresh), from facts the harness holds, so the model is
  not left to assume a call is harmless:

    [harness] Not marked read-only, so it may change data.

(destructive or idempotent hints, when the server set them, are named too.) The line is kept out of the
tool-search index (search._doc skips [harness] lines), since the same words on many tools pushed the right
tool down the ranking in the round 54 bench. A refresh compares the server's text without it. Everything found goes to
.harness/mcp-lint.json, by server and tool, for whoever owns the server, and to the stats.

Stats: mcp_lint_tools, mcp_lint_smells, mcp_lint_disclosed (tools carrying the line).
"""
from __future__ import annotations

import json
import re
import threading
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import registry_unchanged

from .mcp_config import LINT as FLAG

DISCLOSE = register_flag("mcp_effect_disclosure", "Append one short harness line to an MCP tool's description when it "
                         "is not marked read-only and its description never says what it changes (kept out of the "
                         "tool-search index)", area="tools")

GENERIC = {"search", "query", "run", "execute", "exec", "get", "list", "fetch", "call", "tool", "process", "handle",
           "do", "read", "write", "update", "create", "delete", "find", "lookup", "invoke", "action", "request",
           "read_file", "write_file", "get_data", "get_info", "fetch_data", "list_items", "get_items", "search_data",
           "run_query", "execute_query", "query_data", "get_result", "get_results", "do_action", "send"}
_VAGUE_NOUNS = {"data", "info", "information", "item", "items", "result", "results", "object", "objects", "record",
                "records", "thing", "things", "stuff", "entity", "entities", "resource", "resources"}
_RETURN = re.compile(r"\b(returns?|returning|gives?|outputs?|responds?|response|yields?|results? (?:in|is|are)|"
                     r"lists?|provides?|shows?|reports?|retrieves?|gets?|fetch(?:es)?|looks? up|reads?|counts?)\b", re.I)
_EFFECT = re.compile(r"\b(creat\w*|delet\w*|remov\w*|updat\w*|writ\w*|wrote|sends?|sent|post\w*|modif\w*|chang\w*|"
                     r"sets?|insert\w*|upload\w*|publish\w*|charg\w*|pay\w*|adds?|added|cancel\w*|moves?|renam\w*|"
                     r"overwrit\w*|submit\w*|schedul\w*|edit\w*|sav\w*|archiv\w*|clos\w*|merg\w*|deploy\w*|"
                     r"start\w*|stop\w*|restart\w*|launch\w*|trigger\w*|refund\w*|transfer\w*|book\w*|invit\w*|"
                     r"assign\w*|replac\w*|append\w*|commit\w*|push\w*|install\w*|kill\w*|execut\w*|runs?|"
                     r"click\w*|press\w*|fill\w*|navigat\w*|typ(?:e|es|ing) (?:into|in)|"
                     r"side effects?|no side effects|read-only|does not change|doesn't change)\b", re.I)
_TRIGGER = re.compile(r"\b(use (?:this|it|when|for|to|if|before|after|instead)|when (?:you|the user|a user)|"
                      r"use (?:only|it only|this only)|only (?:use|call)|call (?:this|it) (?:when|to|for|before|after)|useful (?:for|when)|for (?:example|when)|"
                      r"if you need|prefer)\b", re.I)
DISCLOSE_MARK = "[harness] Not marked read-only"


def _words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def _name_words(name: str) -> set[str]:
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
    return set(_words(s))


def is_generic(remote: str) -> bool:
    n = re.sub(r"([a-z])([A-Z])", r"\1_\2", remote).lower().replace("-", "_").replace(".", "_")
    if n in GENERIC:
        return True
    parts = [p for p in n.split("_") if p]
    return len(parts) == 2 and parts[0] in GENERIC and parts[1] in _VAGUE_NOUNS


def smells(remote: str, description: str, params: dict | None, *, read_only: bool, has_output_schema: bool) -> list[str]:
    """The rule-checkable smells of one tool spec (repeated_name needs the other servers, so it is added later)."""
    out: list[str] = []
    desc = (description or "").strip()
    words = _words(desc)
    if not words or set(words) <= _name_words(remote) | {"a", "an", "the", "tool", "this", "for", "to", "of"}:
        out.append("no_description")
    elif len(words) < 6:
        out.append("short_description")
    if is_generic(remote):
        out.append("generic_name")
    props = (params or {}).get("properties") or {}
    if isinstance(props, dict):
        undocumented = [k for k, v in props.items()
                        if isinstance(v, dict) and not str(v.get("description", "")).strip()
                        and "enum" not in v and "const" not in v]
        if undocumented:
            out.append("params_undocumented")
        if any(isinstance(v, dict) and not any(k in v for k in ("type", "enum", "const", "anyOf", "oneOf", "$ref"))
               for v in props.values()):
            out.append("param_type_missing")
    if not has_output_schema and not _RETURN.search(desc):
        out.append("no_returns")
    if not read_only and not _EFFECT.search(desc):
        out.append("side_effects_undocumented")
    if words and not _TRIGGER.search(desc):
        out.append("no_trigger")
    if len(desc) > 1200:
        out.append("clutter")
    return out


def strip_harness_lines(desc: str) -> str:
    return "\n".join(ln for ln in (desc or "").splitlines() if not ln.lstrip().startswith("[harness]")).rstrip()


def tool_smells(t) -> list[str]:
    read_only = bool(t.read_only or getattr(t, "claimed_read_only", False))
    return smells(getattr(t, "remote_name", t.name), strip_harness_lines(t.schema.description), t.schema.parameters,
                  read_only=read_only, has_output_schema=bool(getattr(t, "output_schema", None)))


def disclose(t) -> bool:
    """Append the line when the tool needs it and lacks it. Returns True when it was added."""
    if DISCLOSE_MARK in t.schema.description or "side_effects_undocumented" not in tool_smells(t):
        return False
    t.schema.description = (t.schema.description.rstrip() + "\n" + disclosure(t)).lstrip()
    return True


def disclosure(t) -> str:
    ann = getattr(t, "annotations", None) or {}
    bits = []
    if ann.get("destructiveHint") is True:
        bits.append("its server says it may delete or overwrite")
    if "idempotentHint" in ann and ann.get("idempotentHint") is False:
        bits.append("repeating a call repeats the effect")
    extra = ("; " + "; ".join(bits)) if bits else ""
    return f"{DISCLOSE_MARK}, so it may change data{extra}."


@register(FLAG)
class MCPDescriptionLint(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.report: dict[str, dict[str, list[str]]] = {}
        self.by_remote: dict[str, set[str]] = {}
        self.lock = threading.Lock()

    def on_start(self, agent) -> None:
        self._scan(agent)

    def before_tool(self, agent, call):
        self._scan(agent)  # tools a server adds later (a refresh) are reported too
        return None

    def _scan(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        new = False
        with self.lock:
            for t in agent.registry.all():
                client = getattr(t, "mcp_client", None)
                if client is None or getattr(t, "_lint_owner", None) is self:
                    continue
                t._lint_owner = self
                new = True
                server, remote = getattr(client, "name", "?"), getattr(t, "remote_name", t.name)
                found = tool_smells(t)
                self.report.setdefault(server, {})[remote] = found
                self.by_remote.setdefault(remote, set()).add(server)
                self._bump(agent, "mcp_lint_tools")
                self._bump(agent, "mcp_lint_smells", len(found))
                if DISCLOSE_MARK in t.schema.description:
                    self._bump(agent, "mcp_lint_disclosed")
            if not new:
                return
            for remote, servers in self.by_remote.items():
                if len(servers) > 1:
                    for s in servers:
                        lst = self.report[s][remote]
                        if "repeated_name" not in lst:
                            lst.append("repeated_name")
                            self._bump(agent, "mcp_lint_smells")
            self._write(agent)

    @staticmethod
    def _bump(agent, key: str, n: int = 1) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + n

    def _write(self, agent) -> None:
        try:
            p = agent.ctx.state_dir / "mcp-lint.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(self.report, indent=1, sort_keys=True))
        except OSError:
            pass

    def state(self) -> dict[str, Any]:
        return {"report": self.report}
