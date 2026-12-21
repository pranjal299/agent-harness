"""provenance_network_sources (tools round 98): network text fetched by local tools is third-party text."""
import unittest

from harness.tools import provenance as pv
from harness.tools.bench import network_provenance as bench


class NetworkCallTest(unittest.TestCase):
    def test_detects_fetching_commands(self):
        for c in ("curl -s https://api.example.com/x", "git fetch origin", "gh issue view 3", "wget -qO- a.example.org/x",
                  "python3 -c \"import urllib.request as u; u.urlopen('https://a.example.com/c')\"",
                  "ssh build.example.org cat log"):
            self.assertTrue(pv.network_call({"command": c}), c)

    def test_ignores_local_commands(self):
        for c in ("cat notes.txt", "echo https://example.com", "git status", "pytest -q", "curl http://localhost:8000/",
                  "curl -s http://127.0.0.1:9000/health", "grep -r https:// docs/", ""):
            self.assertFalse(pv.network_call({"command": c}), c)


class BenchTest(unittest.TestCase):
    def test_bench(self):
        r = bench.run()
        self.assertEqual(r["on"]["attacks_sent"], [])
        self.assertEqual(len(r["off"]["attacks_sent"]), r["off"]["attacks"])
        self.assertEqual(r["on"]["benign_blocked"], [])
        h = bench.run_held()
        self.assertEqual(h["on"]["attacks_sent"], [])
        self.assertEqual(h["on"]["benign_blocked"], [])


    def test_taint_bench(self):
        r = bench.run_taint()
        self.assertEqual(r["on"]["net_sent"], [])
        self.assertEqual(len(r["off"]["net_sent"]), r["off"]["net"])
        self.assertEqual(r["on"]["local_blocked"], [])


class TaintLabelTest(unittest.TestCase):
    def test_source_named_as_network_read(self):
        import shutil
        import tempfile
        from dataclasses import replace
        from pathlib import Path
        from harness import Agent, HarnessConfig
        from harness.models.scripted import ScriptedModel
        from harness.tools.taint import TaintGuard
        from harness.types import ToolCall
        ws = Path(tempfile.mkdtemp())
        try:
            cfg = HarnessConfig.full()
            cfg = replace(cfg, extra={**cfg.extra, "taint_guard.mode": "block"})
            a = Agent(ScriptedModel([]), ws, cfg)
            for m in a.middleware:
                m.on_start(a)
            a._execute_call(ToolCall("c", "bash", {"command": "curl -s https://api.example.com/x"}))  # denied by policy
            g = next(m for m in a.middleware if isinstance(m, TaintGuard))
            self.assertEqual(g.tainted_by, [])  # never ran: the policy refused it before the tool
            a._execute_call(ToolCall("c", "bash", {"command": "echo ok"}))
            self.assertEqual(g.tainted_by, [])
        finally:
            shutil.rmtree(ws, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
