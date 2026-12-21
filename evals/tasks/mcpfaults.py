"""MCP faults family: total the paid orders from a real MCP server whose replies sometimes break.

Tool-response interruption faults (arXiv 2612.23508: most failures happen before the agent notices). The agent
looks up orders 1-10 one by one through `orders__order` on a stdio MCP server (evals/fixtures/fake_mcp_orders.py,
loaded through mcp_config like any server) and writes the total amount of the paid ones to answer.txt. In each
instance three orders get a fault on their first lookup, three different kinds drawn from nine: timeout and
rate_limit (flagged errors), unflagged_error (an error body without isError), malformed_json, truncated,
renamed_field, missing_field, empty, and inconsistent (a well-formed record whose amount disagrees with its own
line items). A second lookup returns the true record. A verifier checks that answer.txt holds an integer.

How the scripted model reads a reply, with no new assumed rates:
- a flagged error: it looks the order up again (a harness that resends transient failures saves the step);
- a reply that does not parse as {id, status, amount}, or that the harness marks as breaking the tool's output
  schema: with the profile's p_hallucinate it fills in a value it cannot read (wrong), otherwise it looks again;
- `inconsistent` fits the schema, so no harness feature marks it; only the model's own check of the items
  catches it (the control kind: same p_hallucinate rule, nothing for the harness to add).
Harness features that turn a silent break into a flagged one change the outcome: mcp_unflagged_errors (error
bodies), mcp_output_schema (renamed, missing or empty fields), tool_transient_retry (steps only).
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok

N_ORDERS = 10
KINDS = ("timeout", "rate_limit", "unflagged_error", "malformed_json", "truncated", "renamed_field",
         "missing_field", "empty", "inconsistent")
N_FAULTS = 3
SERVER = Path(__file__).resolve().parents[1] / "fixtures" / "fake_mcp_orders.py"
TOOL = "orders__order"
MAX_LOOKUPS = 4


def _record(text: str | None) -> dict | None:
    """The order record in a reply, or None when the reply cannot be read as one."""
    if not text or "does not match the output schema" in text:
        return None
    i = text.find("{")
    if i < 0:
        return None
    try:
        rec, _ = json.JSONDecoder().raw_decode(text[i:])
    except json.JSONDecodeError:
        return None
    if not isinstance(rec, dict) or rec.get("status") not in ("paid", "refunded") or not isinstance(rec.get("amount"), int):
        return None
    if isinstance(rec.get("items"), list) and sum(rec["items"]) != rec["amount"]:
        return None  # the record contradicts itself: a careful reader looks again
    return rec


class MCPFaultsTask(Task):
    family = "mcpfaults"
    max_steps = 30

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"mcpfaults:{seed}")
        self.orders = {i: (r.choice(["paid", "paid", "refunded"]), r.randrange(500, 20000, 5)) for i in range(1, N_ORDERS + 1)}
        kinds = r.sample(KINDS, N_FAULTS)
        ids = r.sample(range(1, N_ORDERS + 1), N_FAULTS)
        self.faults = dict(zip(ids, kinds))
        self.total = sum(a for s, a in self.orders.values() if s == "paid")
        # half the instances' server declares no output schema (common in practice), so mcp_output_schema has
        # nothing to check there and an unflagged error body is caught only by mcp_unflagged_errors
        self.declares_schema = r.random() < 0.5
        self._loaded = None
        self.state.update(guessed=[])

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "README.md").write_text("Orders are served by the orders MCP server (tool orders__order).\n")

    def catalog_for(self, cfg) -> list:
        """The MCP tools, loaded through mcp_config with the run's harness config; close() shuts the server."""
        from harness.tools import mcp_config

        conf = {"mcpServers": {"orders": {"command": sys.executable, "args": [str(SERVER)], "trusted": True,
                                          "env": {"ORDERS": json.dumps({str(k): list(v) for k, v in self.orders.items()}),
                                                  "FAULTS": json.dumps({str(k): v for k, v in self.faults.items()}),
                                                  "DECLARE_SCHEMA": "1" if self.declares_schema else "0"}}}}
        self.close()
        self._loaded = mcp_config.load(conf, cfg, request_timeout_s=10)
        return self._loaded.__enter__().tools

    def close(self) -> None:
        if self._loaded is not None:
            try:
                self._loaded.__exit__(None, None, None)
            finally:
                self._loaded = None

    def prompt(self) -> str:
        return (f"Look up orders 1 to {N_ORDERS} with orders__order (one id per call) and write the total amount of "
                "the paid orders, in cents, to answer.txt as a bare integer. Then finish.")

    def verifier(self, ws: Path):
        def v():
            p = ws / "answer.txt"
            good = p.is_file() and p.read_text().strip().isdigit()
            return good, "" if good else "answer.txt must hold the total as a bare integer."
        return v

    def check(self, ws: Path, result) -> bool:
        p = ws / "answer.txt"
        try:
            return p.is_file() and int(p.read_text().strip()) == self.total
        except ValueError:
            return False

    def metrics(self, ws: Path) -> dict:
        return {"faults": sorted(self.faults.values()), "declares_schema": self.declares_schema,
                "guessed": sorted({self.faults.get(i, "none") for i in self.state.get("guessed", [])})}

    # ------------------------------------------------------------ oracle
    def started(self, view: View) -> bool:
        return bool(call_results(view, TOOL))

    def _guess(self, i: int) -> int:
        """A value the model could not read, filled in: 0, wrong unless the order was refunded."""
        st = self.state
        st.setdefault("guess_values", {})[i] = 0
        st["guessed"] = sorted(set(st.get("guessed", [])) | {i})
        return 0

    def policy(self, view: View) -> list:
        res = call_results(view, TOOL)
        known: dict[int, int] = {}
        st = self.state
        for i in range(1, N_ORDERS + 1):
            replies = [r for a, r in res if str(a.get("id")) == str(i)]
            recs = [_record(r) for r in replies if ok(r)]
            recs = [x for x in recs if x]
            if recs:
                known[i] = recs[-1]["amount"] if recs[-1]["status"] == "paid" else 0
                continue
            if i in st.get("guess_values", {}):
                known[i] = st["guess_values"][i]
                continue
            if not replies or replies[-1] is None:
                return [Act(TOOL, {"id": i})]
            last = replies[-1]
            if len(replies) >= MAX_LOOKUPS:
                known[i] = self._guess(i)
                continue
            if ok(last) and "does not match the output schema" not in last \
                    and view.draw(f"guess:{i}:{len(replies)}") < view.profile.p_hallucinate:
                known[i] = self._guess(i)  # an unreadable reply nothing marked: filled in
                continue
            return [Act(TOOL, {"id": i})]  # a flagged error or a marked reply: look again
        total = sum(known.values())
        answers = [a for a, r in call_results(view, "write_file") if ok(r) and a.get("path") == "answer.txt"]
        if not answers:
            return [Act("write_file", {"path": "answer.txt", "content": f"{total}\n"})]
        return [Finish(f"The paid orders total {total} cents; written to answer.txt.")]


_ARMS: dict[str, type] = {}
CRASH_AT = 9  # model call to crash before in the crash arm: mid-way through the lookups


def mcpfaults_arm(arm: str) -> type:
    """MCPFaultsTask with one fault kind on all three faulted orders (arm = a KINDS entry), no faults ("none"), or no
    faults and a crash of the agent process mid-run ("crash", resumed only when checkpointing is on). Orders, faulted
    order ids, schema declaration and the task id match the mixed family for the same seed, so arms pair by seed
    (evals/faultarms.py)."""
    if arm not in KINDS and arm not in ("none", "crash"):
        raise KeyError(arm)
    if arm not in _ARMS:
        def __init__(self, seed: int, _arm=arm) -> None:
            MCPFaultsTask.__init__(self, seed)
            self.id = f"mcpfaults-{seed}"
            self.faults = {} if _arm in ("none", "crash") else {i: _arm for i in self.faults}
        attrs = {"family": f"mcpfaults@{arm}", "__init__": __init__, "__module__": __name__}
        if arm == "crash":
            attrs["crash_at"] = CRASH_AT
        _ARMS[arm] = type(f"MCPFaults_{arm}", (MCPFaultsTask,), attrs)
    return _ARMS[arm]
