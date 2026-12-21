"""search_tools recall when the query is a tool name in another spelling (tools round 90).

For 60 targets from the 150-tool catalog per seed: the exact name, dashes, camelCase, upper case with
spaces, a dotted namespace, the name inside a sentence; and, for the targets whose name without its
namespace is unique in the catalog, that short name. Reports BM25 (+ synonyms) recall@1 and @5.
Seed 0 was looked at while writing the change; seed 1 was not.

Run: PYTHONPATH=. python3 -m harness.tools.bench.search_names
"""
from __future__ import annotations

import random
from collections import Counter

from harness.tools import search as ts
from harness.tools.base import Tool
from harness.tools.bench.catalog_task import catalog_specs
from harness.types import ToolSchema


def forms(n: str) -> dict[str, str]:
    parts = n.split("_")
    return {"exact": n, "dashes": n.replace("_", "-"), "camel": parts[0] + "".join(p.capitalize() for p in parts[1:]),
            "upper_spaces": n.replace("_", " ").upper(), "dotted": parts[0] + "." + "_".join(parts[1:]),
            "in_sentence": f"I need the {n} tool please"}


def run(seed: int = 0, n_targets: int = 60) -> dict:
    specs = catalog_specs()
    names = [s[0] for s in specs]
    idx = ts.BM25Index([Tool(ToolSchema(n, d, p), lambda c, a: "ok") for n, _, d, p in specs])
    suffix = Counter("_".join(n.split("_")[1:]) for n in names)
    r = random.Random(seed)
    out: dict[str, list[int]] = {}
    for t in r.sample(names, n_targets):
        f = forms(t)
        short = "_".join(t.split("_")[1:])
        if suffix[short] == 1 and short.count("_") >= 1:
            f["no_namespace_unique"] = short
        for k, q in f.items():
            top = [x.name for _, x in idx.search(q, 5)]
            a = out.setdefault(k, [0, 0, 0])
            a[0] += 1
            a[1] += bool(top) and top[0] == t
            a[2] += t in top
    return out


if __name__ == "__main__":
    for seed in (0, 1):
        print(f"seed {seed}")
        for k, (n, h1, h5) in run(seed).items():
            print(f"  {k:20s} recall@1 {h1}/{n}  recall@5 {h5}/{n}")
