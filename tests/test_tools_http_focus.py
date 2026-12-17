"""Long http_get bodies: saved in full, and a focused view (tools round 51)."""
import os
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall
from tests.test_tools_broker import TOKEN, _Api


class HttpFocusTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.api = _Api()
        self.env = mock.patch.dict(os.environ, {"TEST_API_TOKEN": TOKEN})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.api.close()
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, base=None, **extra):
        base = base or HarnessConfig.full()
        ep = {"base_url": f"http://127.0.0.1:{self.api.port}", "secret_env": "TEST_API_TOKEN"}
        cfg = replace(base, extra={**base.extra, "broker.endpoints": {"shop": ep}, "broker.max_chars": 3000, **extra})
        return Agent(ScriptedModel([]), self.ws, cfg)

    def get(self, a, **args):
        _, out, err = a._execute_call(ToolCall("c", "http_get", {"endpoint": "shop", "path": "/catalog", **args}))
        return str(out), err

    def test_schema_has_focus(self):
        t = self.agent().registry.get("http_get")
        self.assertIn("focus", t.schema.parameters["properties"])
        off = self.agent(HarnessConfig.full().without("http_focus")).registry.get("http_get")
        self.assertNotIn("focus", off.schema.parameters["properties"])

    def test_focus_finds_the_record(self):
        a = self.agent()
        out, err = self.get(a, focus="refund policy")
        self.assertFalse(err)
        self.assertIn("refunds within 30 days", out)
        self.assertIn(".harness/spill/http_get_", out)
        self.assertLess(len(out), 3000 * 3 // 2 + 600)
        self.assertEqual(a.stats["http_focus_views"], 1)

    def test_without_focus_head_and_saved_file(self):
        a = self.agent()
        out, _ = self.get(a)
        self.assertNotIn("refunds within 30 days", out)
        self.assertIn("give http_get a `focus`", out)
        saved = next((self.ws / ".harness" / "spill").glob("http_get_*.txt")).read_text()
        self.assertIn("refunds within 30 days", saved)
        self.assertGreater(saved.count("\n"), 400)  # pretty-printed, so grep and offsets work

    def test_saved_file_is_readable_without_stale_guard(self):
        a = self.agent()
        out, _ = self.get(a)
        rel = out.split("All of it is in ")[1].split(":")[0]
        _, read, err = a._execute_call(ToolCall("r", "read_file", {"path": rel, "offset": 1, "limit": 5}))
        self.assertFalse(err, read)

    def test_secret_scrubbed_in_saved_file(self):
        a = self.agent(**{"broker.max_chars": 100})
        _, out, err = a._execute_call(ToolCall("c", "http_get", {"endpoint": "shop", "path": "/debug/headers"}))
        self.assertNotIn(TOKEN, out)
        for p in (self.ws / ".harness" / "spill").glob("http_get_*.txt"):
            self.assertNotIn(TOKEN, p.read_text())

    def test_huge_single_line_falls_back_to_head(self):
        a = self.agent()
        _, out, _ = a._execute_call(ToolCall("c", "http_get", {"endpoint": "shop", "path": "/big", "focus": "xxx"}))
        self.assertIn("this is the first part", out)
        self.assertLess(len(out), 3000 + 600)

    def test_short_body_unchanged(self):
        a = self.agent()
        _, out, _ = a._execute_call(ToolCall("c", "http_get", {"endpoint": "shop", "path": "/repos", "focus": "x"}))
        self.assertIn("Login page broken", out)
        self.assertNotIn("spill", out)

    def test_flag_off_cuts(self):
        a = self.agent(HarnessConfig.full().without("http_focus"))
        out, _ = self.get(a, focus="refund policy")
        self.assertIn("Body cut at 3000", out)
        self.assertFalse((self.ws / ".harness" / "spill").exists())


if __name__ == "__main__":
    unittest.main()
