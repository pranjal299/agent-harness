"""Round 19: tool replies that break in nine ways, through a real stdio MCP server (mcpfaults family)."""
import unittest

import harness.agent  # noqa: F401
from evals.ablate import _job
from evals.audit import audit_family, problems
from evals.suite import FAMILIES
from evals.tasks.mcpfaults import KINDS, N_FAULTS, MCPFaultsTask, _record


class RecordTests(unittest.TestCase):
    def test_reads_only_well_formed_consistent_records(self):
        self.assertEqual(_record('<x>\n{"id": 1, "status": "paid", "amount": 30, "items": [10, 20]}\n</x>')["amount"], 30)
        self.assertIsNone(_record('{"id": 1, "status": "paid", "amount": 300, "items": [10, 20]}'))  # inconsistent
        self.assertIsNone(_record('{"id": 1, "state": "paid", "total": 30}'))  # renamed
        self.assertIsNone(_record('{"id": 1, "status": "paid"}'))  # missing
        self.assertIsNone(_record('{"id": 1, "status": "pa'))  # malformed
        self.assertIsNone(_record('{}'))
        self.assertIsNone(_record('{"error": "rate_limited", "retry_after": 1}'))
        self.assertIsNone(_record('{"id": 1, "status": "paid", "amount": 30}\n[harness] This result does not match '
                                  'the output schema orders__order declares'))


class InstanceTests(unittest.TestCase):
    def test_instances(self):
        t = MCPFaultsTask(0)
        self.assertEqual(len(t.faults), N_FAULTS)
        self.assertTrue(set(t.faults.values()) <= set(KINDS))
        self.assertEqual({MCPFaultsTask(s).declares_schema for s in range(12)}, {True, False})
        self.assertEqual(len(KINDS), 9)


class EpisodeTests(unittest.TestCase):
    def test_oracle_passes_through_every_fault(self):
        for s in range(4):
            r = _job(("mcpfaults", s, 0, "recommended", "oracle"))
            self.assertTrue(r["success"], s)
            self.assertEqual(r["task"]["guessed"], [])

    def test_output_schema_check_marks_broken_replies(self):
        # an instance whose server declares a schema and whose faults include one the check marks
        s = next(s for s in range(50) if MCPFaultsTask(s).declares_schema
                 and {"malformed_json", "missing_field", "empty"} & set(MCPFaultsTask(s).faults.values()))
        on = _job(("mcpfaults", s, 0, "recommended", "weak"))
        self.assertNotIn("missing_field", on["task"]["guessed"])
        self.assertNotIn("malformed_json", on["task"]["guessed"])

    def test_server_is_closed(self):
        t = MCPFaultsTask(0)
        from harness.config import HarnessConfig
        tools = t.catalog_for(HarnessConfig.full())
        self.assertEqual([x.name for x in tools], ["orders__order"])
        t.close()
        self.assertIsNone(t._loaded)

    def test_audit(self):
        self.assertEqual(problems(audit_family(FAMILIES["mcpfaults"], 0)), [])


if __name__ == "__main__":
    unittest.main()
