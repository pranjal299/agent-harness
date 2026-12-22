"""Side-effect probes: the gold run's business-tool calls are logged and replayed into a fresh task, and the
grader must reject a missing, repeated or retargeted final write. The catalog grader now rejects a repeated
invoice send."""
import tempfile
import unittest
from pathlib import Path

from harness.tools.base import Tool, ToolSchema
from evals import audit
from evals.tasks.catalog import CatalogTask
from harness.tools.bench.long_output_task import LongOutputTask


class _Boom(Exception):
    pass


class Helpers(unittest.TestCase):
    def test_shift_args_moves_every_digit(self):
        self.assertEqual(audit._shift_args({"invoice_id": "INV-20919", "amount": 315.0}),
                         {"invoice_id": "INV-31020", "amount": 426.1})

    def test_logged_records_calls_that_raise_and_marks_them(self):
        def ok(ctx, args):
            return "ok"

        def bad(ctx, args):
            raise _Boom()

        calls = audit.CallLog()
        tools = audit._logged([Tool(ToolSchema("a", "", {}), ok, read_only=True),
                               Tool(ToolSchema("b", "", {}), bad)], calls)
        tools[0].fn(None, {"x": 1})
        with self.assertRaises(_Boom):
            tools[1].fn(None, {})
        # round 49: a call can make its effect and then raise, so the replay keeps it; the probes skip it as a write
        self.assertEqual(calls, [("a", {"x": 1}, True), ("b", {}, False)])
        self.assertEqual(calls.raised, {1})

    def test_problems_skip_na_replay_but_not_na_gold(self):
        probs = audit.problems({"gold": True, "extra_file": True, "replay_gold": "n/a: no writes"})
        self.assertFalse([x for x in probs if x.startswith(("replay_gold", "gold", "extra_file"))])
        self.assertIn("gold=n/a: x", audit.problems({"gold": "n/a: x", "extra_file": True}))


class CatalogGrader(unittest.TestCase):
    def _ledger(self, t, sends):
        t.ledger = [("crm_find_customer", {"email": t.email}),
                    ("billing_create_invoice", {"customer_id": t.customer_id, "amount": t.amount, "currency": "USD"})]
        t.ledger += [("billing_send_invoice", {"invoice_id": t.invoice_id})] * sends

    def test_one_send_passes(self):
        t = CatalogTask(2)
        self._ledger(t, 1)
        self.assertTrue(t.check(Path("."), None))

    def test_repeated_send_fails(self):
        t = CatalogTask(2)
        self._ledger(t, 2)
        self.assertFalse(t.check(Path("."), None))


class Replay(unittest.TestCase):
    def test_replay_rebuilds_state_and_ignores_bad_calls(self):
        src = CatalogTask(4)
        calls = [("crm_find_customer", {"email": "nobody@x"}, True),  # raises inside the tool; ignored
                 ("crm_find_customer", {"email": src.email}, True),
                 ("billing_create_invoice", {"customer_id": src.customer_id, "amount": src.amount, "currency": "USD"},
                  False),
                 ("billing_send_invoice", {"invoice_id": src.invoice_id}, False)]
        t = audit._replay(CatalogTask, 4, Path(tempfile.mkdtemp()), calls)
        self.assertEqual([n for n, _ in t.ledger][-2:], ["billing_create_invoice", "billing_send_invoice"])
        self.assertTrue(t.check(Path("."), None))

    def test_long_output_probes(self):
        v = audit.audit_family(LongOutputTask, 0)
        self.assertIs(v["replay_gold"], True)
        for p in ("commit_missing", "commit_duplicated", "commit_wrong_target"):
            self.assertIs(v[p], False, p)

    def test_catalog_probes_after_fix(self):
        v = audit.audit_family(CatalogTask, 1)
        self.assertEqual(audit.problems(v), [])
        self.assertIs(v["commit_duplicated"], False)

    def test_idempotent_last_write_skips_duplicate_probe(self):
        from harness.planning.bench.tasks import PlanMazeTask
        v = audit.audit_family(PlanMazeTask, 0)
        self.assertEqual(v["commit_duplicated"], "n/a: last write is idempotent")
        self.assertIs(v["commit_missing"], False)


if __name__ == "__main__":
    unittest.main()
