"""MCP description lint (tools round 54)."""
import json
import shutil
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config, mcp_lint
from harness.tools.mcp import mcp_tool
from harness.tools.mcp_lint import DISCLOSE_MARK, is_generic, smells


class StubClient:
    def __init__(self, name):
        self.name = name
        self.tools_changed = threading.Event()

    def has_resources(self):
        return False


def spec(name, desc, props=None, ann=None, out=None):
    s = {"name": name, "description": desc,
         "inputSchema": {"type": "object", "properties": props or {}}}
    if ann is not None:
        s["annotations"] = ann
    if out is not None:
        s["outputSchema"] = out
    return s


GOOD = spec("send_invoice", "Send an invoice to the customer by email. Use this when the invoice is final; "
            "returns the delivery id.", {"invoice_id": {"type": "string", "description": "The invoice to send."}})


class SmellTest(unittest.TestCase):
    def test_clean_spec_has_no_smells(self):
        self.assertEqual(smells("send_invoice", GOOD["description"], GOOD["inputSchema"], read_only=False,
                                has_output_schema=False), [])

    def test_bare_generic_tool(self):
        got = smells("search", "Search.", {"properties": {"q": {}}}, read_only=False, has_output_schema=False)
        for s in ("no_description", "generic_name", "params_undocumented", "param_type_missing", "no_returns",
                  "side_effects_undocumented", "no_trigger"):
            self.assertIn(s, got)

    def test_read_only_needs_no_effect_words(self):
        got = smells("list_orders", "Lists the open orders for a customer, newest first. Use it before refunds.",
                     {"properties": {}}, read_only=True, has_output_schema=False)
        self.assertEqual(got, [])

    def test_output_schema_documents_returns(self):
        got = smells("lookup_price", "Price of a product in a region. Use it when quoting.", {}, read_only=True,
                     has_output_schema=True)
        self.assertNotIn("no_returns", got)

    def test_enum_counts_as_documented(self):
        got = smells("set_mode", "Sets the alarm mode. Use this when the user asks to arm the house.",
                     {"properties": {"mode": {"enum": ["home", "away"]}}}, read_only=False, has_output_schema=False)
        self.assertNotIn("params_undocumented", got)
        self.assertNotIn("param_type_missing", got)

    def test_short_and_clutter(self):
        self.assertIn("short_description", smells("rotate_key", "Rotates the API key.", {}, read_only=False,
                                                  has_output_schema=False))
        self.assertIn("clutter", smells("x_report", "Returns a report. " * 80, {}, read_only=True,
                                        has_output_schema=False))

    def test_generic_names(self):
        for n in ("get_data", "search", "runQuery", "list_items", "read_file", "fetch-data"):
            self.assertTrue(is_generic(n), n)
        for n in ("send_invoice", "search_tickets", "get_weather", "create_pull_request"):
            self.assertFalse(is_generic(n), n)


class SearchIndexTest(unittest.TestCase):
    def test_harness_lines_not_indexed(self):
        from harness.tools import search as ts
        from harness.tools.base import Tool
        from harness.types import ToolSchema
        t = Tool(ToolSchema("crm__purge", "Purge old leads.\n[harness] Not marked read-only, so it may change data.",
                            {"type": "object", "properties": {}}), lambda c, a: "")
        doc = ts._doc(t)
        self.assertIn("Purge old leads", doc)
        self.assertNotIn("read-only", doc)


class LintAndDisclosureTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def tools(self, cfg=None):
        cfg = cfg or HarnessConfig.full()
        a, b = StubClient("crm"), StubClient("files")
        raw = [(a, GOOD), (a, spec("get_data", "Gets data.")),
               (b, spec("get_data", "Reads a stored blob by key and returns its bytes. Use it to load a saved file.",
                        {"key": {"type": "string", "description": "Blob key"}}, ann={"readOnlyHint": True})),
               (b, spec("purge", "Purge.", ann={"destructiveHint": True, "idempotentHint": False}))]
        taken, warnings, out = set(), [], []
        for c, sp in raw:
            t = mcp_config.prepare_tool(mcp_tool(c, sp), trusted=False, cfg=cfg, taken=taken, warnings=warnings)
            taken.add(t.name)
            out.append(t)
        return out

    def agent(self, cfg=None):
        cfg = cfg or HarnessConfig.full()
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=self.tools(cfg))
        for m in a.middleware:
            m.on_start(a)
        return a

    def test_report_and_repeated_names(self):
        a = self.agent()
        rep = json.loads((a.ctx.state_dir / "mcp-lint.json").read_text())
        self.assertEqual(rep["crm"]["send_invoice"], [])
        self.assertIn("repeated_name", rep["crm"]["get_data"])
        self.assertIn("repeated_name", rep["files"]["get_data"])
        self.assertIn("no_description", rep["files"]["purge"])
        self.assertEqual(a.stats["mcp_lint_tools"], 4)
        self.assertEqual(a.stats["mcp_lint_disclosed"], 2)  # crm get_data and files purge

    def test_disclosure_line_at_load(self):
        tools = {t.name: t for t in self.tools()}
        purge = tools["files__purge"]
        self.assertIn(DISCLOSE_MARK, purge.schema.description)
        self.assertIn("delete or overwrite", purge.schema.description)
        self.assertIn("repeats the effect", purge.schema.description)
        self.assertNotIn(DISCLOSE_MARK, tools["crm__send_invoice"].schema.description)
        # an untrusted read-only claim is not believed for safety, but the tool still says it only reads
        self.assertNotIn(DISCLOSE_MARK, tools["files__get_data"].schema.description)
        self.assertIn(DISCLOSE_MARK, tools["crm__get_data"].schema.description)  # not read-only; "gets" is no effect
        self.assertFalse(mcp_lint.disclose(purge))  # idempotent
        self.assertEqual(purge.schema.description.count(DISCLOSE_MARK), 1)

    def test_disclosure_flag_off(self):
        cfg = HarnessConfig.full().without("mcp_effect_disclosure")
        tools = {t.name: t for t in self.tools(cfg)}
        self.assertNotIn(DISCLOSE_MARK, tools["files__purge"].schema.description)

    def test_lint_flag_off(self):
        a = self.agent(HarnessConfig.full().without("mcp_description_lint"))
        self.assertFalse((a.ctx.state_dir / "mcp-lint.json").exists())
        self.assertFalse(any(isinstance(m, mcp_lint.MCPDescriptionLint) for m in a.middleware))

    def test_strip_harness_lines(self):
        self.assertEqual(mcp_lint.strip_harness_lines("Purge.\n" + DISCLOSE_MARK + ", so it may change data."),
                         "Purge.")


if __name__ == "__main__":
    unittest.main()
