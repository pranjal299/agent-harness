"""Tool name resolution (tools round 85)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import names
from harness.tools.base import Tool
from harness.tools.bench import names as bench
from harness.types import ToolCall, ToolSchema


def T(name, ran, ro=True, desc=None):
    return Tool(ToolSchema(name, desc or name.replace("_", " "), {"type": "object", "properties": {}}),
                lambda ctx, args: ran.append(name) or f"{name} ok", read_only=ro)


class NormalizeTest(unittest.TestCase):
    def test_forms(self):
        for v in ("CRM-Find-Customer", "crm.find.customer", "crmFindCustomer", "crm__find_customer", " crm find customer"):
            self.assertEqual(names.normalize(v), "crm_find_customer", v)


class ResolveTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.ran = []
        self.tools = [T("crm_find_customer", self.ran), T("billing_send_invoice", self.ran, ro=False),
                      T("billing_send_reminder", self.ran, ro=False), T("mail__list_messages", self.ran),
                      T("mail__send_message", self.ran, ro=False)]

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, cfg=None):
        return Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full(), catalog=self.tools)

    def call(self, a, name):
        return a._execute_call(ToolCall("c", name, {}))

    def test_exact_catalog_name_loads_and_runs(self):
        a = self.agent()
        _, out, err = self.call(a, "billing_send_invoice")
        self.assertFalse(err)
        self.assertEqual(self.ran, ["billing_send_invoice"])
        if a.registry.get("billing_send_invoice").deferred:  # small catalogs are not deferred at all
            self.assertIn("billing_send_invoice", a.ctx.loaded_tools)
            self.assertEqual(a.stats["name_resolved_exact_catalog"], 1)

    def test_read_only_variant_runs_with_note(self):
        a = self.agent()
        call, out, err = self.call(a, "CRM.findCustomer")
        self.assertFalse(err)
        self.assertEqual(self.ran, ["crm_find_customer"])
        self.assertTrue(out.startswith("[harness] There is no tool 'CRM.findCustomer'; ran 'crm_find_customer'."))
        self.assertEqual(call.name, "crm_find_customer")

    def test_missing_server_prefix(self):
        a = self.agent()
        self.call(a, "list_messages")
        self.assertEqual(self.ran, ["mail__list_messages"])

    def test_write_variant_is_named_not_run(self):
        a = self.agent()
        _, out, err = self.call(a, "send_message")
        self.assertTrue(err)
        self.assertEqual(self.ran, [])
        self.assertIn("'mail__send_message'", out)
        self.assertIn("not run", out)

    def test_sibling_prefix_never_runs(self):
        a = self.agent()
        _, out, err = self.call(a, "billing_send")
        self.assertTrue(err)
        self.assertEqual(self.ran, [])
        self.assertIn("billing_send_invoice", out)
        self.assertIn("billing_send_reminder", out)

    def test_typo_suggests_only(self):
        a = self.agent()
        _, out, err = self.call(a, "billing_sned_invoice")
        self.assertTrue(err)
        self.assertEqual(self.ran, [])
        self.assertIn("- billing_send_invoice", out)

    def test_ambiguous_normalized_names_listed(self):
        self.tools.append(T("crm-find-customer", self.ran))
        a = self.agent()
        _, out, err = self.call(a, "CRM_FIND_CUSTOMER")
        self.assertTrue(err)
        self.assertIn("Several tools match", out)
        self.assertEqual(self.ran, [])

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without(names.FLAG))
        _, out, err = self.call(a, "CRM.findCustomer")
        self.assertTrue(err)
        self.assertIn("Unknown tool", out)
        self.assertEqual(self.ran, [])


class BenchTest(unittest.TestCase):
    def test_bench(self):
        on, off = bench.run(True, seed=1), bench.run(False, seed=1)
        self.assertEqual(on["wrong_runs"], 0)
        self.assertEqual(off["target_reached"], 0)
        self.assertEqual(on["target_reached"], on["non_typo"])
        self.assertGreaterEqual(on["typo_suggested"], on["typos"] - 2)
