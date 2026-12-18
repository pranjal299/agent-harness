"""Tests for code_search: ranked search over the workspace with identifiers split into words."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.tools import codesearch
from harness.tools.base import ToolContext, ToolError


def make_ws(files: dict[str, str]) -> Path:
    root = Path(tempfile.mkdtemp(prefix="hcs_"))
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


FILES = {
    "svc/mcp_client.py": "class MCPServerProcess:\n    def _restart_after_crash(self):\n        '''Start the "
                         "server again.'''\n        self.restarts += 1\n",
    "svc/retry.py": "def retryBackoff_ms(attempt):\n    return 2 ** attempt * 100\n",
    "svc/billing.py": "def charge_card(amount):\n    '''Charge a customer card once.'''\n    return amount\n",
    "docs/notes.md": "# Notes\nThe billing service charges cards.\n",
}


def ctx_for(root: Path) -> ToolContext:
    return ToolContext(workspace=root, config=HarnessConfig.full())


class WordsTests(unittest.TestCase):
    def test_identifiers_split(self):
        self.assertTrue({"retrybackoff_ms", "retry", "backoff", "ms"} <= set(codesearch.words("retryBackoff_ms")))
        self.assertTrue({"mcp", "server", "process"} <= set(codesearch.words("MCPServerProcess")))
        self.assertEqual(codesearch._stem("restarts"), "restart")
        self.assertEqual(codesearch._stem("restarted"), "restart")


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.root = make_ws(FILES)
        self.ctx = ctx_for(self.root)

    def test_words_find_split_identifiers(self):
        out = codesearch.search_code(self.ctx, {"query": "restart crashed MCP server"})
        self.assertTrue(out.splitlines()[1].startswith("svc/mcp_client.py:1-"), out)
        self.assertIn("_restart_after_crash", out)
        out = codesearch.search_code(self.ctx, {"query": "retry backoff"})
        self.assertIn("svc/retry.py:1-2", out)

    def test_path_and_glob_filters(self):
        out = codesearch.search_code(self.ctx, {"query": "billing charge cards"})
        self.assertIn("docs/notes.md", out)
        self.assertIn("svc/billing.py", out)
        out = codesearch.search_code(self.ctx, {"query": "billing charge cards", "glob": "*.py"})
        self.assertNotIn("docs/notes.md", out)
        out = codesearch.search_code(self.ctx, {"query": "billing charge cards", "path": "docs"})
        self.assertNotIn("svc/billing.py", out)

    def test_no_match_and_empty_query(self):
        self.assertTrue(codesearch.search_code(self.ctx, {"query": "kubernetes"}).startswith("No indexed text"))
        with self.assertRaises(ToolError):
            codesearch.search_code(self.ctx, {"query": "  "})

    def test_index_follows_edits_and_deletes(self):
        codesearch.search_code(self.ctx, {"query": "retry"})
        (self.root / "svc/retry.py").write_text("def wait_with_jitter():\n    pass\n")
        os.utime(self.root / "svc/retry.py", ns=(1, 10**18))
        (self.root / "svc/billing.py").unlink()
        out = codesearch.search_code(self.ctx, {"query": "jitter"})
        self.assertIn("svc/retry.py", out)
        out = codesearch.search_code(self.ctx, {"query": "charge card customer"})
        self.assertNotIn("svc/billing.py", out)

    def test_binary_and_symlinks_skipped(self):
        (self.root / "blob.bin").write_bytes(b"\x00\x01restart server")
        os.symlink(self.root / "svc/retry.py", self.root / "link.py")
        out = codesearch.search_code(self.ctx, {"query": "restart server backoff", "limit": 30})
        self.assertNotIn("blob.bin", out)
        self.assertNotIn("link.py", out)

    def test_overlapping_windows_of_one_file_shown_once(self):
        root = make_ws({"big.py": "\n".join(f"x{i} = 'restart'" for i in range(100))})
        out = codesearch.search_code(ctx_for(root), {"query": "restart", "limit": 10})
        spans = [line for line in out.splitlines() if line.startswith("big.py:")]
        self.assertEqual(spans, ["big.py:1-30", "big.py:41-70", "big.py:81-100"])


class AgentTests(unittest.TestCase):
    def test_hidden_in_small_workspace_shown_in_large(self):
        root = make_ws(FILES)
        agent = Agent(ScriptedModel([[call("finish", summary="x")]]), root, HarnessConfig.full())
        self.assertTrue(agent.registry.get("search_code").deferred)
        cfg = HarnessConfig.full()
        cfg.extra["code_search.min_files"] = 3
        agent = Agent(ScriptedModel([[call("finish", summary="x")]]), root, cfg)
        self.assertFalse(agent.registry.get("search_code").deferred)
        self.assertIsNone(Agent(ScriptedModel([[call("finish", summary="x")]]), root,
                                HarnessConfig.full().without("code_search")).registry.get("search_code"))

    def test_two_empty_greps_offer_it_once(self):
        root = make_ws(FILES)
        m = ScriptedModel([[call("grep", pattern="restartServer")], [call("grep", pattern="reboot")],
                           [call("grep", pattern="respawn")], [call("search_code", query="restart server")],
                           [call("finish", summary="x")]])
        agent = Agent(m, root, HarnessConfig.full())
        res = agent.run("t")
        outs = [x.content for x in res.messages if x.role == "tool"]
        self.assertNotIn("search_code(query=", outs[0])
        self.assertIn("Two greps in a row found nothing", outs[1])
        self.assertNotIn("Two greps in a row", outs[2])
        self.assertIn("svc/mcp_client.py", outs[3])
        self.assertTrue(outs[3].startswith('<untrusted-data source="search_code">'))
        self.assertFalse(agent.registry.get("search_code").deferred)
        self.assertEqual(res.stats.get("code_search_offers"), 1)


if __name__ == "__main__":
    unittest.main()
