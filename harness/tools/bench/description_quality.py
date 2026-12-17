"""How much tool description quality matters to tool search (no model).

Rebuilds the 150-tool catalog with weaker descriptions and measures search recall with the
same query sets as search_recall (in_vocab, held_out, frozen). Variants:
  full        the catalog's own descriptions
  vague       "Tool for the <namespace> service." (a common pattern in real MCP servers)
  empty       no description; only the name, namespace and parameter names are indexed
  no_names    full descriptions but opaque names (tool_001 ...), to see what the name carries

Rankers: BM25 + synonyms (the default), and BM25 + synonyms with namespace expansion
(what tool_search_namespaces loads). The sim model's wrong-tool rate does not read
descriptions, so this bench, not an episode eval, is the evidence for description work.

    python -m harness.tools.bench.description_quality
"""
from __future__ import annotations

from harness.tools import search as ts
from harness.tools.base import Tool
from harness.tools.bench.catalog_task import STEPS, catalog_specs
from harness.tools.bench.search_recall import FROZEN, HELD_OUT
from harness.types import ToolSchema

VARIANTS = ("full", "vague", "empty", "no_names")


def build(variant: str):
    tools, rename = [], {}
    for i, (n, ns, d, p) in enumerate(catalog_specs()):
        name = n
        if variant == "vague":
            d = f"Tool for the {ns} service."
        elif variant == "empty":
            d = ""
        elif variant == "no_names":
            name = f"tool_{i:03d}"
        rename[n] = name
        tools.append(Tool(ToolSchema(name, d, p), lambda c, a: ""))
    return tools, rename


def recall(variant: str) -> dict[str, tuple[int, float, float, float, float]]:
    tools, rename = build(variant)
    idx = ts.BM25Index(tools)
    ns_of = {t.name: ts.namespace_of(t) for t in tools}
    groups: dict[str, set[str]] = {}
    for t in tools:
        groups.setdefault(ns_of[t.name], set()).add(t.name)
    out = {}
    for sname, qs in {"in_vocab": STEPS, "held_out": HELD_OUT, "frozen": FROZEN}.items():
        n = h1 = h5 = hn = loaded = 0
        for target, queries in qs.items():
            tgt = rename[target]
            for q in queries:
                top = [t.name for _, t in idx.search(q, 5)]
                ex = set(top)
                for name in top:
                    mates = groups.get(ns_of[name], set())
                    if len(mates) <= 9:
                        ex |= mates
                n += 1
                h1 += bool(top) and top[0] == tgt
                h5 += tgt in top
                hn += tgt in ex
                loaded += len(ex)
        out[sname] = (n, h1 / n, h5 / n, hn / n, loaded / n)
    return out


def main() -> str:
    lines = ["| descriptions | query set | n | recall@1 | recall@5 | with namespaces (avg tools loaded) |",
             "|---|---|---|---|---|---|"]
    for v in VARIANTS:
        for sname, (n, r1, r5, rn, ld) in recall(v).items():
            lines.append(f"| {v} | {sname} | {n} | {r1:.2f} | {r5:.2f} | {rn:.2f} ({ld:.0f}) |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
