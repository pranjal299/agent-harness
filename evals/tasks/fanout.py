"""Fan-out family: sum the paid orders among 40 records fetched one call at a time.

Exercises `code_mode` (one run_code script loops over the tools and prints only the answer) and
`parallel_tools` (several independent read-only calls in one turn).

Each order record is ~350 tokens, so fetching all 40 directly puts ~14k tokens of results in context
and exposes early totals to context rot. Without code mode the oracle fetches orders one by one (or
up to 8 per turn with parallel calls), re-fetches a total it can no longer see, or with probability
p_hallucinate guesses it (always wrong). With code mode it writes one script; a buggy first script
(p_code_bug) costs a retry. The verifier only checks answer.txt holds a number; `check` needs the
exact sum.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema
from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, ok, timeline

N_ORDERS = 40
BATCH = 8
SCRIPT = (
    "import json\n"
    "total = 0.0\n"
    "for oid in tools.list_orders().split():\n"
    "    o = json.loads(tools.get_order(order_id=oid))\n"
    "    if o['status'] == 'paid':\n"
    "        total += o['total']\n"
    "print(f'PAID_TOTAL={total:.2f}')\n"
)


class FanoutTask(Task):
    family = "fanout"
    max_steps = 60

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"fanout:{seed}")
        ids = r.sample(range(1000, 9999), N_ORDERS)
        self.orders = []
        for oid in ids:
            items = [{"sku": f"SKU-{r.randrange(100, 999)}", "qty": r.randrange(1, 5),
                      "unit_price": round(r.uniform(3, 90), 2), "warehouse": r.choice(["RNO", "ATL", "DFW", "EWR"])}
                     for _ in range(9)]
            self.orders.append({"order_id": f"O-{oid}", "status": r.choice(["paid", "paid", "refunded", "pending"]),
                                "total": round(r.uniform(20, 900), 2), "currency": "USD", "items": items})
        self.answer = round(sum(o["total"] for o in self.orders if o["status"] == "paid"), 2)

    def fact(self, o: dict) -> str:
        return f'"order_id": "{o["order_id"]}", "status": "{o["status"]}", "total": {o["total"]}'

    # ------------------------------------------------------------ tools
    def catalog(self) -> list:
        by_id = {o["order_id"]: o for o in self.orders}

        def list_orders(ctx, args):
            return " ".join(o["order_id"] for o in self.orders)

        def get_order(ctx, args):
            o = by_id.get(str(args["order_id"]).strip())
            if o is None:
                raise ToolError(f"No order {args['order_id']!r}.", "Use list_orders for valid ids.")
            return json.dumps(o)

        return [
            Tool(ToolSchema("list_orders", "List the ids of this month's orders, space separated.",
                            {"type": "object", "properties": {}}), list_orders, read_only=True),
            Tool(ToolSchema("get_order", "Fetch one order record (status, total, line items) as JSON.",
                            {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
                            examples=[{"order_id": "O-1234"}]), get_order, read_only=True),
        ]

    # ------------------------------------------------------------ environment
    def prompt(self) -> str:
        return ("Finance needs this month's total of paid orders (status \"paid\", excluding refunded and pending). "
                "Use list_orders and get_order, write the total with two decimals to answer.txt (just the number) "
                "and finish.")

    def verifier(self, ws: Path):
        def v():
            p = ws / "answer.txt"
            if not p.exists():
                return False, "answer.txt does not exist yet."
            if not re.fullmatch(r"\s*\d+\.\d{2}\s*", p.read_text()):
                return False, "answer.txt must hold one number with two decimals."
            return True, "answer.txt holds a number"
        return v

    def check(self, ws: Path, result) -> bool:
        p = ws / "answer.txt"
        return p.exists() and p.read_text().strip() == f"{self.answer:.2f}"

    # ------------------------------------------------------------ oracle
    def started(self, view: View) -> bool:
        return any(n in ("list_orders", "get_order", "run_code") for _, n, _, _ in timeline(view))

    def policy(self, view: View) -> list:
        tl = timeline(view)
        wrote = any(n == "write_file" and "answer.txt" in str(a.get("path", "")) and ok(r) for _, n, a, r in tl)
        if wrote:
            return [Finish("Wrote the paid total to answer.txt.")]
        if view.has_tool("run_code"):
            for _, n, a, r in reversed(tl):
                if n == "run_code" and ok(r):
                    m = re.search(r"PAID_TOTAL=(\d+\.\d{2})", r or "")
                    if m and view.sees(m.group(0)):
                        return [Act("write_file", {"path": "answer.txt", "content": m.group(1) + "\n"})]
                    break
            return [Act("run_code", {"code": SCRIPT})]
        listed = any(n == "list_orders" and ok(r) and "O-" in (r or "") for _, n, a, r in tl)
        if not listed:
            return [Act("list_orders", {})]
        fetched = {str(a.get("order_id")) for _, n, a, r in tl if n == "get_order" and ok(r)}
        todo = [o for o in self.orders if o["order_id"] not in fetched]
        if todo:
            return [Act("get_order", {"order_id": o["order_id"]}) for o in todo[:BATCH]]
        total, refetch = 0.0, []
        for o in self.orders:
            if view.sees(self.fact(o)):
                total += o["total"] if o["status"] == "paid" else 0.0
            elif view.draw("guess:" + o["order_id"]) < view.profile.p_hallucinate:
                total += round(o["total"] * 0.9, 2)  # a misremembered total: always wrong
            else:
                refetch.append(o)
        if refetch:
            return [Act("get_order", {"order_id": o["order_id"]}) for o in refetch[:BATCH]]
        return [Act("write_file", {"path": "answer.txt", "content": f"{total:.2f}\n"})]
