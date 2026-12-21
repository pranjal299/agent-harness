"""Tool search variants for large catalogs.

Baseline (core `tool_search` flag): search_tools ranks catalog tools by counting query words in
the name and description, returns up to 5 schemas into the conversation, and the model calls
them through the fixed call_tool dispatcher, so the tool list never changes.

Variants here, each a switch:
    tool_search_bm25        BM25 ranking over name, description, parameter names and
                            namespace, with case splitting, light stemming and a small synonym
                            table (create~add~new, list~search~find, remove~delete, ...)
    tool_search_namespaces  a hit also loads its namespace-mates (namespaces of <10 tools,
                            OpenAI tool search guide); namespaces are listed in search_tools
    tool_search_direct      loaded tools are appended to the end of the tool list and called
                            directly by name instead of through call_tool

Params (HarnessConfig.extra):
    tool_search.max_namespace  (default 9)  only load whole namespaces up to this size
"""
from __future__ import annotations

import math
import re
from collections import Counter

from ..config import register_flag
from ..middleware import Middleware, register

BM25 = register_flag("tool_search_bm25", "Rank catalog tools for search_tools with BM25 plus synonyms and stemming "
                     "instead of raw word overlap", area="tools")
NAMESPACES = register_flag("tool_search_namespaces", "search_tools also loads the namespace-mates of each hit "
                           "(namespaces under 10 tools) and lists namespaces", area="tools", default=True)
DIRECT = register_flag("tool_search_direct", "Append loaded catalog schemas to the tool list and call them by name, "
                       "instead of the fixed call_tool dispatcher", area="tools", default=False)

CHAINING = register_flag("code_chaining_hint", "search_tools results suggest chaining several catalog tools in "
                         "one run_code script (needs code_mode)", area="tools", default=False)

_STOP = set("a an the of to for in on and or with by from is are be this that it as at your you "
            "use using can will get all any my me".split())
# Words agents and tool authors use for the same action. Each word maps to a canonical token.
_SYN = {}
for group in (["create", "add", "new", "make", "insert", "open", "register"],
              ["list", "search", "find", "query", "lookup", "browse", "filter", "show"],
              ["get", "fetch", "retrieve", "read", "view", "describe", "detail", "info"],
              ["update", "edit", "modify", "change", "patch", "set", "rename"],
              ["delete", "remove", "cancel", "archive", "drop", "void", "destroy"],
              ["send", "email", "mail", "notify", "message", "post", "deliver"],
              ["customer", "client", "account", "buyer"],
              ["invoice", "bill", "billing"],
              ["payment", "charge", "pay", "refund"],
              ["user", "member", "person", "people", "employee"],
              ["ticket", "issue", "case", "bug"],
              ["event", "meeting", "appointment", "calendar"],
              ["file", "document", "doc", "attachment"],
              ["repo", "repository"], ["pr", "pull", "merge"]):
    for w in group:
        _SYN.setdefault(w, group[0])


def _stem(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxz":
        return w[:-2]
    if len(w) > 3 and w.endswith("ed") and not w.endswith("eed"):
        return w[:-2] if w[-3] != w[-4] else w[:-3]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokenize(text: str, synonyms: bool = True) -> list[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text or "")
    out = []
    for w in re.split(r"[^A-Za-z0-9]+", text.lower()):
        if not w or w in _STOP:
            continue
        w = _stem(w)
        out.append(_SYN.get(w, w) if synonyms else w)
    return out


def namespace_of(tool) -> str:
    ns = getattr(tool, "namespace", "")
    if ns:
        return ns
    name = tool.name
    if "__" in name:
        return name.split("__", 1)[0]
    return name.split("_", 1)[0] if "_" in name else ""


def _doc(tool) -> str:
    s = tool.schema
    props = " ".join((s.parameters or {}).get("properties", {}).keys())
    readable = s.name.replace("__", " ").replace("_", " ")
    # lines the harness appended (mcp_description_lint's warning) say nothing about what the tool is for, and the
    # same words on many tools pull the right one down the ranking (tools round 54), so they are not indexed
    desc = "\n".join(ln for ln in s.description.splitlines() if not ln.lstrip().startswith("[harness]"))
    return " ".join([readable, readable, namespace_of(tool), desc, props])


class BM25Index:
    def __init__(self, tools, k1: float = 1.2, b: float = 0.75) -> None:
        self.tools = list(tools)
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(_doc(t))) for t in self.tools]
        from .names import normalize  # tools round 90: names written as dashes, dots, camelCase or spaced
        self._norm = normalize
        self.nnames = ["_" + normalize(t.name) + "_" for t in self.tools]
        self.lens = [sum(d.values()) or 1 for d in self.docs]
        self.avg = sum(self.lens) / len(self.lens) if self.lens else 1.0
        df: Counter = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}

    def search(self, query: str, k: int = 5) -> list[tuple[float, object]]:
        q = tokenize(query)
        nq = "_" + self._norm(query) + "_"
        suffix = nq.count("_") >= 3  # two words or more: one word ("invoice") is not a name
        out = []
        for t, d, ln, nn in zip(self.tools, self.docs, self.lens, self.nnames):
            s = 0.0
            for w in set(q):
                f = d.get(w, 0)
                if f:
                    s += self.idf.get(w, 0.0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            if t.name.lower() in query.lower() or nn in nq:
                s += 3.0  # the query names the tool, in any spelling (round 90)
            elif suffix and nn.endswith(nq):
                s += 1.5  # the tool's name without its namespace, e.g. create_invoice
            if s > 0:
                out.append((s, t))
        out.sort(key=lambda x: (-x[0], x[1].name))
        return out[:k]


def index_for(registry) -> BM25Index:
    """BM25 index of the registry's deferred tools, kept on the registry itself.

    (An earlier cache keyed on id(registry) could hand a new registry the index of a freed one
    that had reused its id and had the same number of tools.)"""
    deferred = registry.deferred()
    key = tuple(t.name for t in deferred)
    hit = getattr(registry, "_bm25_index", None)
    if hit is None or hit[0] != key:
        hit = (key, BM25Index(deferred))
        registry._bm25_index = hit
    return hit[1]


def namespaces(registry) -> dict[str, int]:
    return dict(sorted(Counter(namespace_of(t) for t in registry.deferred()).items()))


def expand_namespaces(registry, hits: list, cfg) -> list:
    max_ns = int((cfg.extra or {}).get("tool_search.max_namespace", 9))
    sizes = namespaces(registry)
    out = list(hits)
    for t in hits:
        ns = namespace_of(t)
        if ns and sizes.get(ns, 99) <= max_ns:
            out += [u for u in registry.deferred() if namespace_of(u) == ns and u not in out]
    return out


@register(DIRECT)
class DirectCatalogCalls(Middleware):
    """Loaded catalog tools are appended to the end of the tool list, in load order, so the
    model calls them by name. The tool list grows, which changes the cached prefix."""

    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.order: list[str] = []

    def before_model(self, agent, req):
        for n in sorted(agent.ctx.loaded_tools - set(self.order)):
            self.order.append(n)
        extra = [agent.registry.get(n).schema for n in self.order if agent.registry.get(n) is not None]
        if extra:
            req.tools = list(req.tools) + extra
        return req

    def state(self):
        return {"order": self.order}

    def load_state(self, data):
        self.order = list(data.get("order", []))
