"""MCP progress-aware timeouts and cancellation (tools round 18)."""
import sys
import tempfile
import time
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools import mcp_config
from harness.tools.mcp import MCPClient

SLOW = str(Path(__file__).parent / "fixtures" / "fake_mcp_slow.py")


class McpTimeoutTest(unittest.TestCase):
    def setUp(self):
        self.effects = Path(tempfile.mkdtemp()) / "effects.txt"
        self.effects.write_text("")

    def client(self, progress=True, cancel=True, cap=2.0):
        c = MCPClient([sys.executable, SLOW], name="slow", env={"FAKE_EFFECTS": str(self.effects)}, request_timeout_s=0.4)
        c.progress_resets_timeout, c.cancel_on_timeout, c.max_call_s = progress, cancel, cap
        return c

    def test_progress_keeps_long_call_alive(self):
        with self.client() as c:
            text, err, _ = c.call_tool("work", {"seconds": 1.0, "progress": True, "effect": "a"})
        self.assertFalse(err, text)
        self.assertEqual(self.effects.read_text(), "a\n")
        self.assertGreater(c.counters["progress_notes"], 5)

    def test_without_progress_reset_it_times_out(self):
        with self.client(progress=False, cancel=False) as c:
            text, err, _ = c.call_tool("work", {"seconds": 1.0, "progress": True, "effect": "a"})
            self.assertTrue(err)
            self.assertIn("timed out", text)
            time.sleep(1.0)
        self.assertEqual(self.effects.read_text(), "a\n")  # the server finished the job anyway

    def test_cancel_stops_the_job(self):
        with self.client(progress=False, cancel=True) as c:
            text, err, _ = c.call_tool("work", {"seconds": 1.0, "effect": "a"})
            self.assertTrue(err)
            self.assertIn("cancel", text)
            time.sleep(1.0)
        self.assertEqual(self.effects.read_text(), "")
        self.assertEqual(c.counters["cancels_sent"], 1)

    def test_cap_stops_endless_progress(self):
        with self.client(cap=1.0) as c:
            t0 = time.monotonic()
            text, err, _ = c.call_tool("work", {"seconds": 20, "progress": True})
            took = time.monotonic() - t0
        self.assertTrue(err)
        self.assertLess(took, 1.6)
        self.assertIn("last progress", text)

    def test_client_still_usable_after_timeout(self):
        with self.client(progress=False) as c:
            c.call_tool("work", {"seconds": 1.0})
            text, err, _ = c.call_tool("work", {"seconds": 0.1})
        self.assertFalse(err, text)

    def test_loader_sets_switches(self):
        conf = {"mcpServers": {"slow": {"command": sys.executable, "args": [SLOW]}}}
        on = mcp_config.load(conf, HarnessConfig.full())
        off = mcp_config.load(conf, HarnessConfig.full().without("mcp_progress_timeout", "mcp_cancel_on_timeout"))
        try:
            c = on.clients["slow"]
            self.assertTrue(c.progress_resets_timeout and c.cancel_on_timeout)
            self.assertEqual(c.max_call_s, 300.0)
            c = off.clients["slow"]
            self.assertFalse(c.progress_resets_timeout or c.cancel_on_timeout)
        finally:
            for x in (on, off):
                for cl in x.clients.values():
                    cl.close()


class McpHttpTimeoutTest(unittest.TestCase):
    """Round 19: the same behaviour over streamable HTTP."""

    def setUp(self):
        from tests.fixtures.fake_mcp_http import FakeMCPHTTP
        self.srv = FakeMCPHTTP()

    def tearDown(self):
        self.srv.stop()

    def client(self, progress=True, cancel=True, cap=2.0):
        from harness.tools.mcp import MCPHTTPClient
        c = MCPHTTPClient(self.srv.url, name="web", request_timeout_s=0.4)
        c.progress_resets_timeout, c.cancel_on_timeout, c.max_call_s = progress, cancel, cap
        return c

    def test_progress_keeps_long_call_alive(self):
        with self.client() as c:
            text, err, _ = c.call_tool("work", {"seconds": 1.0, "progress": True, "effect": "a"})
        self.assertFalse(err, text)
        self.assertEqual(self.srv.effects, ["a"])

    def test_cancel_stops_the_job(self):
        with self.client(progress=False) as c:
            text, err, _ = c.call_tool("work", {"seconds": 1.0, "effect": "a"})
            self.assertTrue(err)
            self.assertIn("cancel", text)
            time.sleep(1.0)
        self.assertEqual(self.srv.effects, [])

    def test_old_behaviour_leaves_ghost(self):
        with self.client(progress=False, cancel=False) as c:
            _, err, _ = c.call_tool("work", {"seconds": 1.0, "effect": "a"})
            self.assertTrue(err)
            time.sleep(1.0)
        self.assertEqual(self.srv.effects, ["a"])

    def test_cap_stops_endless_progress(self):
        with self.client(cap=1.0) as c:
            t0 = time.monotonic()
            text, err, _ = c.call_tool("work", {"seconds": 20, "progress": True})
            took = time.monotonic() - t0
            self.assertTrue(err)
            self.assertLess(took, 1.6)
            text2, err2, _ = c.call_tool("add", {"a": 1, "b": 2})  # still usable
        self.assertFalse(err2, text2)


if __name__ == "__main__":
    unittest.main()
