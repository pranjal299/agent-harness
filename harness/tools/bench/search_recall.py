"""Retrieval quality of search_tools rankers on the 150-tool catalog (no model).

Two query sets per target tool:
  in_vocab   phrasings used in the tools_catalog task (some use words in the synonym table)
  held_out   phrasings written afterwards, avoiding the synonym table's words where possible,
             to check the synonym table does not just fit the eval
Reports recall@1 and recall@5 for word overlap (core), BM25 without synonyms, BM25 with synonyms.

    python -m harness.tools.bench.search_recall
"""
from __future__ import annotations

import re

from harness.tools import search as ts
from harness.tools.bench.catalog_task import STEPS, catalog_specs
from harness.tools.base import Tool
from harness.types import ToolSchema

HELD_OUT = {
    "crm_find_customer": ["retrieve the customer's details", "customer record for Dalia Haddad",
                          "who is the purchaser, I need their customer id", "locate customer"],
    "billing_create_invoice": ["new invoice", "issue an invoice of 400 dollars", "generate the invoice for the job",
                               "write up an invoice"],
    "billing_send_invoice": ["mail the invoice out", "get the invoice to them by email", "transmit invoice",
                             "invoice email to customer"],
    "calendar_create_event": ["schedule a meeting next Tuesday", "put an appointment in the calendar",
                              "book time with the team", "set up a call"],
    "tickets_close_ticket": ["mark the support ticket resolved", "close out this case", "finish the support request",
                             "ticket is done, close it"],
    "payroll_list_items": ["show payroll runs", "list salary payments", "payroll entries this month",
                           "what payroll items exist"],
}


# Written after looking at held_out failures, before any ranker change, and frozen: the
# test set for any ranker tuned on held_out.
FROZEN = {
    "crm_update_customer": ["change the client's phone number", "fix the customer's address on file"],
    "crm_merge_customers": ["combine two duplicate customer records", "dedupe customers"],
    "billing_create_quote": ["price estimate for a prospect", "draft a quote"],
    "billing_void_invoice": ["cancel an invoice that was sent by mistake", "invalidate invoice INV-9"],
    "calendar_find_free_slot": ["when is everyone available", "first open slot on Thursday"],
    "calendar_rsvp": ["accept the invitation", "decline tomorrow's meeting invite"],
    "tickets_assign_ticket": ["give this support ticket to Priya", "route the case to the on-call engineer"],
    "tickets_add_comment": ["leave a note on the ticket", "reply on the support case"],
    "inventory_list_items": ["what stock do we have", "show all inventory"],
    "shipping_update_item": ["change the delivery address of a shipment", "modify the shipment"],
    "hr_get_item": ["look up one HR record", "employee file for id 42"],
    "docs_export_items": ["download all documents as a spreadsheet", "export docs to csv"],
}


def overlap_rank(tools, query, k):
    q = set(re.findall(r"[a-z0-9]+", query.lower()))
    def score(t):
        text = re.findall(r"[a-z0-9]+", (t.name.replace("_", " ") + " " + t.schema.description).lower())
        return sum(1 for w in text if w in q)
    scored = sorted(((score(t), t.name, t) for t in tools), key=lambda x: (-x[0], x[1]))
    return [t for s, _, t in scored[:k] if s > 0]


def main():
    tools = [Tool(ToolSchema(n, d, p), lambda c, a: "") for n, ns, d, p in catalog_specs()]
    bm = ts.BM25Index(tools)
    saved = dict(ts._SYN)
    ts._SYN.clear()
    bm_nosyn = ts.BM25Index(tools)
    ts._SYN.update(saved)
    rankers = {
        "word overlap (core)": lambda q, k: overlap_rank(tools, q, k),
        "BM25, no synonyms": None,
        "BM25 + synonyms": lambda q, k: [t for _, t in bm.search(q, k)],
    }
    def fused(q, k):
        # reciprocal rank fusion of word overlap and BM25 (+synonyms)
        a = overlap_rank(tools, q, 30)
        b = [t for _, t in bm.search(q, 30)]
        sc = {}
        for lst in (a, b):
            for r, t in enumerate(lst):
                sc[t.name] = sc.get(t.name, 0) + 1 / (60 + r)
        return [n for n, _ in sorted(sc.items(), key=lambda x: (-x[1], x[0]))][:k]
    rankers["RRF(overlap, BM25+syn)"] = fused
    sets = {"in_vocab": STEPS, "held_out": HELD_OUT, "frozen": FROZEN}
    ns_size = {}
    for t in tools:
        ns_size.setdefault(ts.namespace_of(t), set()).add(t.name)

    def expand(names):  # what tool_search_namespaces loads: hits plus mates of namespaces <= 9 tools
        out = set(names)
        for n in names:
            mates = ns_size.get(n.split("_", 1)[0], set())
            if len(mates) <= 9:
                out |= mates
        return out
    lines = ["| ranker | query set | n | recall@1 | recall@5 | loaded with namespaces (avg tools) |",
             "|---|---|---|---|---|---|"]
    for rname in rankers:
        for sname, qs in sets.items():
            n = h1 = h5 = hn = loaded = 0
            for target, queries in qs.items():
                for q in queries:
                    if rname == "BM25, no synonyms":
                        ts._SYN.clear()
                        top = [t.name for _, t in bm_nosyn.search(q, 5)]
                        ts._SYN.update(saved)
                    else:
                        top = [getattr(t, "name", t) for t in rankers[rname](q, 5)]
                    n += 1
                    h1 += bool(top) and top[0] == target
                    h5 += target in top
                    ex = expand(top)
                    hn += target in ex
                    loaded += len(ex)
            lines.append(f"| {rname} | {sname} | {n} | {h1 / n:.2f} | {h5 / n:.2f} | {hn / n:.2f} ({loaded / n:.0f}) |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
