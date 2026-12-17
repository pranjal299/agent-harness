"""Restarting a crashed stdio MCP server (tools round 62)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools import mcp_config
from harness.tools.base import ToolContext, ToolError
from harness.tools.mcp import MCPClient

CRASHY = str(Path(__file__).parent / "fixtures" / "fake_mcp_crashy.py")


class RestartTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.log = self.dir / "log.txt"
        self.log.write_text("")

    def env(self, mode, at=2):
        return {"CRASHY_MODE": mode, "CRASHY_AT": str(at), "CRASHY_STATE": str(self.dir / "state.json"),
                "CRASHY_LOG": str(self.log)}

    def client(self, mode, at=2, restart=True):
        c = MCPClient([sys.executable, CRASHY], name="crashy", env=self.env(mode, at), request_timeout_s=5)
        c.restart_on_crash = restart
        return c

    def test_dead_between_calls_is_restarted(self):
        with self.client("between") as c:
            c.call_tool("lookup", {"key": "a"})
            c.call_tool("lookup", {"key": "b"})  # the server exits after answering this one
            c._wait_dead()  # the model's think time between calls; a race here is the midcall case
            text, err, _ = c.call_tool("lookup", {"key": "c"})
        self.assertFalse(err, text)
        self.assertIn("value of c is 42", text)
        self.assertIn("restarted before this call", text)
        self.assertIn("out of memory", text)
        self.assertEqual(c.counters["restarts"], 1)

    def test_off_every_later_call_fails(self):
        with self.client("between", restart=False) as c:
            c.call_tool("lookup", {"key": "a"})
            c.call_tool("lookup", {"key": "b"})
            c._wait_dead()
            text, err, _ = c.call_tool("lookup", {"key": "c"})
        self.assertTrue(err)
        self.assertIn("not running", text)

    def test_midcall_safe_tool_is_resent(self):
        with self.client("midcall") as c:
            c.call_tool("lookup", {"key": "a"})
            text, err, _ = c.call_tool("lookup", {"key": "b"}, retry_safe=True)
        self.assertFalse(err, text)
        self.assertIn("value of b is 42", text)
        self.assertIn("sent again", text)
        self.assertEqual(c.counters["crash_retries"], 1)

    def test_midcall_unsafe_tool_is_not_resent(self):
        with self.client("midcall") as c:
            c.call_tool("append", {"line": "one"})
            text, err, _ = c.call_tool("append", {"line": "two"})
            self.assertTrue(err)
            self.assertIn("may or may not have taken effect", text)
            self.assertEqual(self.log.read_text(), "one\ntwo\n")  # it had, and it was not done twice
            text, err, _ = c.call_tool("append", {"line": "three"})  # the restarted server works
        self.assertFalse(err, text)
        self.assertEqual(self.log.read_text(), "one\ntwo\nthree\n")

    def test_crash_loop_gives_up(self):
        with self.client("loop", at=1) as c:
            c.max_restarts = 2
            c.call_tool("lookup", {"key": "a"})  # exits after answering
            c._wait_dead()
            text, err, _ = c.call_tool("lookup", {"key": "b"})
            self.assertTrue(err)
            self.assertIn("could not be restarted", text)
            text, err, _ = c.call_tool("lookup", {"key": "b"})
            text, err, _ = c.call_tool("lookup", {"key": "b"})
        self.assertTrue(err)
        self.assertIn("not restarted again", text)
        self.assertEqual(c.restarts, 2)

    def test_loader_and_tool_wiring(self):
        conf = {"mcpServers": {"crashy": {"command": sys.executable, "args": [CRASHY], "env": self.env("midcall"),
                                          "trusted": True}}}
        for flag_on in (True, False):
            self.log.write_text("")
            (self.dir / "state.json").unlink(missing_ok=True)
            cfg = HarnessConfig.full() if flag_on else HarnessConfig.full().without(mcp_config.RESTART)
            with mcp_config.load(conf, cfg) as servers:
                tools = {t.name: t for t in servers.tools}
                lookup = next(t for n, t in tools.items() if n.endswith("lookup"))
                ctx = ToolContext(workspace=self.dir, config=cfg)
                lookup.fn(ctx, {"key": "a"})
                if flag_on:
                    self.assertIn("sent again", lookup.fn(ctx, {"key": "b"}))
                else:
                    with self.assertRaises(ToolError):
                        lookup.fn(ctx, {"key": "b"})


if __name__ == "__main__":
    unittest.main()
