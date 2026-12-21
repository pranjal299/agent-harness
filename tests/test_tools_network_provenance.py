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


if __name__ == "__main__":
    unittest.main()
