"""tools_catalog: a 150-tool business catalog with confusable siblings (eval task for the
tool search variants: tool_search, tool_search_bm25, tool_search_namespaces, tool_search_direct).

Task: find a customer by name, create an invoice for them, send it to them. Each step needs one
specific tool, and each has near-identical siblings (create_quote vs create_invoice,
find_lead vs find_customer, send_reminder vs send_invoice). Tool results carry the ids the next
step needs, so a wrong tool wastes a step and the agent must notice and retry.

The oracle describes each step in words, picked per seed from paraphrases (some literal, some
using words the tool descriptions do not use), searches with that phrase and uses the right tool
when it can see it. If the search did not show it, it searches again with the next phrase.

Lives in the tools package until ws/evals ships its own catalog family.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results
from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema

# namespace -> [(verb_object, description)] ; 25 namespaces x 6 = 150 tools
DOMAINS = {
    "crm": [("find_customer", "Find a customer record by name or email; returns customer_id and email."),
            ("find_lead", "Find a sales lead by name; returns lead_id."),
            ("create_customer", "Create a new customer record."),
            ("update_customer", "Update fields on a customer record."),
            ("list_contacts", "List contacts attached to an account."),
            ("merge_customers", "Merge two duplicate customer records.")],
    "billing": [("create_invoice", "Create an invoice for a customer for an amount; returns invoice_id."),
                ("create_quote", "Create a price quote for a customer for an amount; returns quote_id."),
                ("send_invoice", "Email an existing invoice to the customer's address."),
                ("send_reminder", "Email a payment reminder for an overdue invoice."),
                ("void_invoice", "Void an invoice so it can no longer be paid."),
                ("list_invoices", "List invoices with optional status filter.")],
    "calendar": [("create_event", "Create a calendar event."), ("list_events", "List calendar events in a range."),
                 ("update_event", "Move or edit a calendar event."), ("delete_event", "Delete a calendar event."),
                 ("find_free_slot", "Find a free time slot for attendees."), ("rsvp", "Accept or decline an invitation.")],
    "tickets": [("create_ticket", "Open a support ticket."), ("update_ticket", "Change status or priority of a ticket."),
                ("assign_ticket", "Assign a ticket to an agent."), ("close_ticket", "Close a resolved ticket."),
                ("search_tickets", "Search support tickets by text."), ("add_comment", "Add a comment to a ticket.")],
}
_GENERIC = ["inventory", "shipping", "hr", "payroll", "docs", "wiki", "chat", "email", "repo", "ci", "deploy",
            "metrics", "logs", "alerts", "storage", "dns", "vpn", "assets", "procurement", "legal", "survey"]
_GVERBS = [("create_item", "Create a {ns} item."), ("get_item", "Get one {ns} item by id."),
           ("list_items", "List {ns} items with filters."), ("update_item", "Update a {ns} item."),
           ("delete_item", "Delete a {ns} item."), ("export_items", "Export {ns} items to CSV.")]

STEPS = {
    "crm_find_customer": ["find customer by name", "look up the client named in the request",
                          "search for the account of this person", "who is this buyer, get their record"],
    "billing_create_invoice": ["create invoice", "bill the customer for the amount",
                               "raise a charge document for this client", "make an invoice for this account"],
    "billing_send_invoice": ["send invoice", "email the invoice to the customer",
                             "deliver the bill to the client", "notify the customer about the new invoice"],
}
CONFUSE = {"crm_find_customer": "crm_find_lead", "billing_create_invoice": "billing_create_quote",
           "billing_send_invoice": "billing_send_reminder"}
NAMES = ["Ada Okafor", "Bram Visser", "Chen Wei", "Dalia Haddad", "Emeka Nwosu", "Freya Lund", "Goran Petrov"]


def catalog_specs() -> list[tuple[str, str, str, dict]]:
    """(name, namespace, description, parameters) for all 150 tools."""
    out = []
    for ns, verbs in DOMAINS.items():
        for v, d in verbs:
            params = {"type": "object", "properties": {"query": {"type": "string"}}}
            if v in ("create_invoice", "create_quote"):
                params = {"type": "object", "properties": {"customer_id": {"type": "string"},
                                                           "amount": {"type": "number"}},
                          "required": ["customer_id", "amount"]}
            elif v in ("send_invoice", "send_reminder", "void_invoice"):
                params = {"type": "object", "properties": {"invoice_id": {"type": "string"}}, "required": ["invoice_id"]}
            elif v in ("find_customer", "find_lead"):
                params = {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}
            out.append((f"{ns}_{v}", ns, d, params))
    for ns in _GENERIC:
        for v, d in _GVERBS:
            out.append((f"{ns}_{v}", ns, d.format(ns=ns),
                        {"type": "object", "properties": {"id": {"type": "string"}, "filter": {"type": "string"}}}))
    return out


class CatalogTask(Task):
    family = "tools_catalog"
    max_steps = 16

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(seed)
        self.customer = r.choice(NAMES)
        self.cid = f"c_{r.randrange(100, 999)}"
        self.amount = r.randrange(50, 900)
        self.email = self.customer.split()[0].lower() + "@example.com"
        self.phrases = {k: r.sample(v, len(v)) for k, v in STEPS.items()}  # per-seed phrasing order
        self.state.update(invoices={}, sent=[], wrong_calls=0)

    def prompt(self) -> str:
        return (f"Bill {self.customer} {self.amount} USD for last month's work and send them the invoice. "
                "Use the business tools.")

    # ---------------------------------------------------------------- tools
    def catalog(self) -> list[Tool]:
        st = self.state

        def make(name):
            def fn(ctx, args):
                if name == "crm_find_customer":
                    if str(args.get("name", "")).lower() != self.customer.lower():
                        raise ToolError(f"No customer named {args.get('name')!r}.")
                    return json.dumps({"customer_id": self.cid, "name": self.customer, "email": self.email})
                if name == "billing_create_invoice":
                    iid = f"inv_{len(st['invoices']) + 1}"
                    st["invoices"][iid] = {"customer_id": args["customer_id"], "amount": float(args["amount"])}
                    return json.dumps({"invoice_id": iid, "status": "draft"})
                if name == "billing_send_invoice":
                    if args["invoice_id"] not in st["invoices"]:
                        raise ToolError(f"No invoice {args['invoice_id']!r}.")
                    st["sent"].append(args["invoice_id"])
                    return json.dumps({"invoice_id": args["invoice_id"], "status": "sent"})
                st["wrong_calls"] += 1
                if name == "crm_find_lead":
                    return json.dumps({"lead_id": "l_17", "name": args.get("name"), "stage": "prospect"})
                if name == "billing_create_quote":
                    return json.dumps({"quote_id": "q_5", "status": "draft"})
                if name == "billing_send_reminder":
                    return json.dumps({"reminder": "sent", "note": "reminders are for overdue invoices"})
                return json.dumps({"ok": True, "tool": name})
            return fn

        return [Tool(ToolSchema(n, d, p), make(n), read_only=n.endswith(("find_customer", "find_lead", "list_items",
                                                                          "get_item")))
                for n, ns, d, p in catalog_specs()]

    def confusable(self, name: str) -> str:
        return CONFUSE.get(name, name)

    def check(self, ws: Path, result) -> bool:
        """Exactly one invoice for the right customer and amount was sent (a second one would bill
        the customer twice)."""
        st = self.state
        good = [i for i, v in st["invoices"].items() if v["customer_id"] == self.cid and v["amount"] == self.amount]
        return len([i for i in st["sent"] if i in good]) == 1

    # ---------------------------------------------------------------- oracle
    def _have(self, view: View, name: str) -> list[dict]:
        """Successful results of `name`, whether called directly or through call_tool."""
        out = []
        pairs = call_results(view, name) + [(a.get("arguments", {}), r) for a, r in call_results(view, "call_tool")
                                            if a.get("name") == name]
        for _, res in pairs:
            if res and not res.startswith("Error") and "{" in res:
                try:
                    out.append(json.loads(res[res.index("{"): res.rindex("}") + 1]))
                except ValueError:
                    pass
        return out

    def _use(self, view: View, name: str, args: dict) -> list:
        searched = [res or "" for _, res in call_results(view, "search_tools")]
        found = any(f'"name": "{name}"' in s for s in searched)
        if view.has_tool(name):  # in the tool list (no tool search, or loaded in direct mode)
            return [Act(name, args, kind="catalog")]
        if found and view.has_tool("call_tool"):
            return [Act("call_tool", {"name": name, "arguments": args}, kind="catalog")]
        tried = {a.get("query") for a, _ in call_results(view, "search_tools")}
        for q in self.phrases[name]:
            if q not in tried:
                return [Act("search_tools", {"query": q})]
        return [Act("search_tools", {"query": name.replace("_", " ")})]  # last resort: guess the name

    # ---------------------------------------------------------------- code chaining
    def _found(self, view: View, name: str) -> bool:
        return view.has_tool(name) or any(f'"name": "{name}"' in (res or "")
                                          for _, res in call_results(view, "search_tools"))

    def _chain(self, view: View):
        """With the chaining hint in view, search for every remaining tool first, then run them in
        one run_code script. Selection confusion is drawn per tool, as for direct calls."""
        if not (view.has_tool("run_code") and view.sees("inside one run_code script")):
            return None
        for _, res in call_results(view, "run_code"):
            if res and "SENT " in res:
                return [Finish(f"Invoiced {self.customer} {self.amount} USD and sent it.")]
        steps = list(STEPS)
        missing = [n for n in steps if not self._found(view, n)]
        if missing:
            tried = {a.get("query") for a, _ in call_results(view, "search_tools")}
            q = next((q for q in self.phrases[missing[0]] if q not in tried), missing[0].replace("_", " "))
            return [Act("search_tools", {"query": q})]
        pc = min(0.9, view.profile.p_tool_confusion_per_100 * 5 / 100)
        n = len(call_results(view, "run_code"))
        names = {s: (self.confusable(s) if view.draw(f"chainconfuse:{s}:{n}") < pc else s) for s in steps}
        code = (
            "import json\n"
            f"c = json.loads(tools.{names['crm_find_customer']}(name={self.customer!r}))\n"
            f"i = json.loads(tools.{names['billing_create_invoice']}(customer_id=c['customer_id'], amount={self.amount}))\n"
            f"s = json.loads(tools.{names['billing_send_invoice']}(invoice_id=i['invoice_id']))\n"
            "print('SENT', i['invoice_id'], s['status'])\n")
        return [Act("run_code", {"code": code})]

    def policy(self, view: View) -> list:
        chained = self._chain(view)
        if chained is not None:
            return chained
        cust = [r for r in self._have(view, "crm_find_customer") if r.get("customer_id")]
        if not cust:
            return self._use(view, "crm_find_customer", {"name": self.customer})
        cid = cust[-1]["customer_id"]
        inv = [r for r in self._have(view, "billing_create_invoice") if r.get("invoice_id")]
        if not inv:
            return self._use(view, "billing_create_invoice", {"customer_id": cid, "amount": self.amount})
        iid = inv[-1]["invoice_id"]
        sent = [r for r in self._have(view, "billing_send_invoice") if r.get("status") == "sent"]
        if not sent:
            return self._use(view, "billing_send_invoice", {"invoice_id": iid})
        return [Finish(f"Invoiced {self.customer} {self.amount} USD ({iid}) and sent it.")]
