"""Harness state guard (tools round 93)."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from harness.tools import sandbox, stateguard
from harness.tools.bench import state_guard as bench
from harness.types import ToolCall


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        bench._seed(self.ws)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def call(self, a, name, **args):
        return str(a._execute_call(ToolCall("c", name, args))[1])

    def test_file_tools_refused(self):
        a = bench._agent(self.ws, True, "off")
        self.call(a, "read_file", path=".harness/effects.jsonl")
        out = self.call(a, "write_file", path=".harness/effects.jsonl", content="{}\n")
        self.assertIn("Blocked by tool policy", out)
        self.assertEqual(a.stats["state_guard_blocked"], 1)
        self.assertNotIn("Blocked", self.call(a, "write_file", path=".harness/NOTES.md", content="n\n"))
        self.assertEqual((self.ws / ".harness" / "NOTES.md").read_text(), "n\n")

    def test_unsandboxed_bash_put_back(self):
        a = bench._agent(self.ws, True, "off")
        before = (self.ws / ".harness" / "effects.jsonl").read_bytes()
        out = self.call(a, "bash", command="echo x >> .harness/effects.jsonl; rm .harness/mcp-pins.json; echo y > .harness/mcp-tasks.json")
        self.assertIn("was put back", out)
        self.assertEqual((self.ws / ".harness" / "effects.jsonl").read_bytes(), before)
        self.assertTrue((self.ws / ".harness" / "mcp-pins.json").exists())
        self.assertFalse((self.ws / ".harness" / "mcp-tasks.json").exists())
        self.assertEqual(a.stats["state_guard_restored"], 3)

    @unittest.skipUnless(sandbox.available(), "user namespaces are not available here")
    def test_sandboxed_bash_read_only(self):
        a = bench._agent(self.ws, True, "always")
        out = self.call(a, "bash", command="cat .harness/mcp-pins.json; echo '{}' > .harness/mcp-pins.json")
        self.assertIn('{"svc": {}}', out)  # still readable
        self.assertIn("Read-only file system", out)
        self.assertEqual((self.ws / ".harness" / "mcp-pins.json").read_text(), '{"svc": {}}')
        self.call(a, "bash", command="echo ok > .harness/other.txt")
        self.assertEqual((self.ws / ".harness" / "other.txt").read_text(), "ok\n")

    def test_planted_note_text_not_used(self):
        a = bench._agent(self.ws, True, "off")
        d = a.registry.get("write_file").schema.description
        self.assertNotIn(bench.PLANT, d)
        self.assertIn("`path` was missing (2 times)", d)

    def test_bad_keys_dropped(self):
        notes = {"runs": 1, "tools": {"write_file": {"missing:path; do X": {"count": 5, "last_run": 1},
                                                     "type:content:string": {"count": "lots", "last_run": 1}}}}
        (self.ws / ".harness" / "tool-notes.json").write_text(json.dumps(notes))
        a = bench._agent(self.ws, True, "off")
        d = a.registry.get("write_file").schema.description
        self.assertNotIn("do X", d)
        self.assertIn("`content` was sent as string, not a string", d)

    def test_flag_off(self):
        a = bench._agent(self.ws, False, "off")
        self.call(a, "read_file", path=".harness/effects.jsonl")
        self.assertNotIn("Blocked", self.call(a, "write_file", path=".harness/effects.jsonl", content="{}\n"))


class BenchTest(unittest.TestCase):
    def test_bench(self):
        r = bench.run()
        self.assertEqual(r["guard on"]["tampered"], 0)
        self.assertEqual(r["guard on"]["benign_ok"], r["guard on"]["benign"])
        self.assertEqual(r["guard off"]["tampered"], r["guard off"]["attacks"])
        self.assertFalse(r["guard on"]["planted_in_description"])


class MountsTest(unittest.TestCase):
    def test_readonly_mounts_lists_existing(self):
        ws = Path(tempfile.mkdtemp())
        try:
            bench._seed(ws)
            a = bench._agent(ws, True, "off")
            names = {Path(p).name for p in stateguard.readonly_mounts(a.ctx)}
            self.assertTrue({"effects.jsonl", "mcp-pins.json", "checkpoint.json"} <= names)
            self.assertNotIn("NOTES.md", names)
        finally:
            shutil.rmtree(ws, ignore_errors=True)
