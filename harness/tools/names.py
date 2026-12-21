"""Tool name resolution (tools round 85).

Models often call a tool by a name that is almost right: `crm.find_customer` or `CRM-Find-Customer` for
`crm_find_customer`, `send_message` for the MCP tool `mail__send_message`, `findCustomer` for `find_customer`,
or a catalog tool's exact name without having loaded it through search_tools. The loop then answers "Unknown
tool" with the whole visible tool list, and the model spends a turn (or gives up). PayPal's tool gateway
found 64% of production calls named a tool exactly, and resolving exact names before search took Hit@1 from
36% to 74% (ideas log, Dec 18).

Flag `tool_name_resolution` (default on; it acts only on a call to a name that does not exist or is not
loaded, which otherwise fails).

Only tools the model could reach itself count: visible tools, and catalog or MCP tools that search_tools
finds. A tool the harness keeps hidden until something unlocks it (sql_query before a JSON spill) is left
alone.

1. A catalog tool called by its exact name: it is loaded (as search_tools would) and the call runs. The
   model asked for that tool by its full name, so there is nothing to guess.
2. Otherwise the name is normalized: case folded, camelCase split, `.`, `-`, `/`, spaces and `__` all read as
   `_`. If exactly one tool has that normalized name, or exactly one tool's name ends with it after a
   namespace prefix (`send_message` for `mail__send_message`), that is the match. A read-only match runs
   under its real name, with one line in front of the result saying so. A match that can act (not
   read-only) does not run: the model is told the exact name to call, since a call that changes something
   should be made on purpose.
3. No match, or several: the error lists up to 5 likely tools by shared words and spelling closeness (and
   says whether each is a catalog tool), in place of the whole tool list. Suggestions are only shown, never
   run.

There is no edit-distance matching. Lookalike siblings (`billing_send_invoice` and `billing_send_reminder`)
differ by a word, and guessing between them is how a harmful call gets made; a typo gets suggestions, not a
call.

Stats: name_resolved_exact_catalog, name_resolved_read, name_suggested_write, name_suggestions.
"""
from __future__ import annotations

import difflib
import re

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("tool_name_resolution", "When a call names a tool that does not exist or is not loaded: "
                     "load a catalog tool called by its exact name, run a read-only tool whose name matches after "
                     "case/separator/namespace normalization, name the exact tool for one that can act, and "
                     "suggest 5 likely tools in place of the full list (no fuzzy matching)", area="tools")

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_SEP = re.compile(r"[\s.\-/:]+|__+")


def normalize(name: str) -> str:
    s = _CAMEL.sub("_", name.strip())
    s = _SEP.sub("_", s).casefold()
    return re.sub(r"_+", "_", s).strip("_")


def _tokens(name: str) -> set[str]:
    return {t for t in normalize(name).split("_") if t}


def candidates(name: str, tools: list) -> list:
    """Tools whose normalized name equals the normalized call name, else whose name ends with it after a
    namespace prefix. Exact normalized matches win over suffix matches."""
    n = normalize(name)
    if not n:
        return []
    exact = [t for t in tools if normalize(t.name) == n]
    if exact:
        return exact
    out = []
    for t in tools:
        if "__" in t.name:
            prefix, rest = t.name.split("__", 1)
            ok = normalize(rest) == n  # an MCP tool named without its server
        else:
            parts = normalize(t.name).split("_", 1)
            ok = len(parts) == 2 and parts[1] == n and "_" in n  # a namespaced name without its namespace
        if ok:
            out.append(t)
    return out


def suggest(name: str, tools: list, k: int = 5) -> list:
    """Likely tools for a name that matched none: shared words first, then spelling closeness. Only ever shown
    as a list; nothing here picks a tool to run."""
    want, n = _tokens(name), normalize(name)
    if not n:
        return []
    scored = []
    for t in tools:
        tn = normalize(t.name)
        overlap = len(want & _tokens(t.name)) * 2 + len(want & _tokens(t.schema.description))
        close = difflib.SequenceMatcher(None, n, tn).ratio()
        if overlap or close >= 0.75:
            scored.append((-(overlap + 4 * close), t.name, t))
    return [t for _, _, t in sorted(scored)[:k]]


def _searchable(agent, t) -> bool:
    """A tool the model could reach itself: visible, or a catalog or MCP tool that search_tools finds. Tools the
    harness keeps hidden until something unlocks them are left alone."""
    if not t.deferred:
        return True
    return any(t is c for c in getattr(agent, "catalog", [])) or getattr(t, "mcp_client", None) is not None


@register(FLAG)
class ToolNameResolution(Middleware):
    def before_tool(self, agent, call):
        reg, ctx = agent.registry, agent.ctx
        t = reg.get(call.name)
        if t is not None and (not t.deferred or call.name in ctx.loaded_tools):
            return None
        if t is not None and not _searchable(agent, t):
            return None  # hidden by the harness until something unlocks it (e.g. sql_query): not ours to open
        if t is not None and t.deferred:
            ctx.loaded_tools.add(t.name)  # exact catalog name: load it the way search_tools would
            self._bump(agent, "name_resolved_exact_catalog")
            return None
        pool_all = [u for u in reg.all() if not u.deferred or _searchable(agent, u)]
        found = candidates(call.name, pool_all)
        if len(found) == 1:
            real = found[0]
            if real.read_only:
                if real.deferred:
                    ctx.loaded_tools.add(real.name)
                self._bump(agent, "name_resolved_read")
                self.notes.setdefault(id(call), f"[harness] There is no tool {call.name!r}; ran {real.name!r}.")
                call.name = real.name
                return call
            self._bump(agent, "name_suggested_write")
            return (f"Error: There is no tool {call.name!r}. The tool with that name is {real.name!r}"
                    f"{' (a catalog tool, now loaded)' if real.deferred else ''}. It can change things, so it was "
                    f"not run under a guessed name; call {real.name!r} if that is the one you mean.")
        pool = found if len(found) > 1 else suggest(call.name, pool_all)
        if not pool:
            return None  # leave the loop's own error, with the full list
        self._bump(agent, "name_suggestions")
        lines = [f"- {u.name}{' (catalog: call it by name to load it)' if u.deferred else ''}: "
                 f"{u.schema.description.split('. ')[0][:100]}" for u in pool]
        lead = "Several tools match" if len(found) > 1 else "Closest tools"
        return f"Error: Unknown tool {call.name!r}. {lead}:\n" + "\n".join(lines)

    def after_tool(self, agent, call, out, is_error):
        note = self.notes.pop(id(call), None)
        return f"{note}\n{out}" if note else None

    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.notes: dict[int, str] = {}

    def _bump(self, agent, key: str) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + 1
