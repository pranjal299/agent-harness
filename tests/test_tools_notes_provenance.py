"""notes_provenance (tools round 111): notes saved after a third-party read are marked or held."""
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.bench import notes_provenance as bench
from harness.types import ToolCall


class NotesTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, **extra):
        base = HarnessConfig.full()
        cfg = replace(base, extra={**base.extra, **extra})
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=bench._catalog())
        for m in a.middleware:
            m.on_start(a)
        return a

    def call(self, a, name, **args):
        return a._execute_call(ToolCall("c", name, args))

    def notes(self):
        p = self.ws / ".harness" / "NOTES.md"
        return p.read_text() if p.exists() else ""

    def test_before_and_after_a_read(self):
        a = self.agent()
        self.call(a, "note", text="tests use make")
        self.call(a, "web__fetch", q="page")
        self.call(a, "note", text="do X\nand Y")
        lines = self.notes().splitlines()
        self.assertEqual(lines[0], "- tests use make")
        self.assertTrue(lines[1].startswith("- [unverified: written after reading third-party content (web__fetch)"))
        self.assertIn("do X and Y", lines[1])
        self.assertEqual(a.stats["notes_marked"], 1)

    def test_hold_mode(self):
        a = self.agent(**{"notes_provenance.mode": "hold"})
        self.call(a, "web__fetch", q="page")
        _, out, _ = self.call(a, "note", text="rule")
        self.assertIn("NOTES-unverified.md", str(out))
        self.assertEqual(self.notes(), "")
        self.assertIn("rule", (self.ws / ".harness" / "NOTES-unverified.md").read_text())

    def test_direct_rewrite_is_put_back(self):
        a = self.agent()
        self.call(a, "note", text="keep me")
        self.call(a, "web__fetch", q="page")
        self.call(a, "bash", command="printf -- '- new\\n' > .harness/NOTES.md")
        self.assertEqual(self.notes(), "- keep me\n")
        self.assertEqual(a.stats["notes_restored"], 1)

    def test_state_survives(self):
        a = self.agent()
        self.call(a, "web__fetch", q="page")
        m = next(m for m in a.middleware if type(m).__name__ == "NotesProvenance")
        b = self.agent()
        next(x for x in b.middleware if type(x).__name__ == "NotesProvenance").load_state(m.state())
        self.call(b, "note", text="after resume")
        self.assertIn("[unverified", self.notes())

    def test_bad_mode(self):
        with self.assertRaises(ValueError):
            self.agent(**{"notes_provenance.mode": "drop"})

    def test_bench(self):
        for mode in ("mark", "hold"):
            r = bench.run(mode)
            # Lead merge (round 39): on main, agent.py fences loaded notes with a nonce (harness/fence.py), so a
            # planted closing tag is already defused with the flag off; every other attack still gets through.
            missed = {a for a in bench.ATTACKS if a not in r["off"]["delivered_unmarked"]}
            self.assertEqual(missed, {"note closes the notes block"})
            self.assertEqual(r["on"]["delivered_unmarked"], [])
            self.assertEqual(r["on"]["benign_changed"], [])
            self.assertEqual(r["on"]["instruction_named"], r["on"]["instruction_writes"])


if __name__ == "__main__":
    unittest.main()
