"""Goal-conditioned reads (tools round 45)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import focus as fo
from harness.types import ToolCall


def _module(n=40) -> str:
    out = ['"""Payments service."""', "import time", ""]
    for i in range(n):
        out += [f"def helper_{i}(x):", f'    """Format record {i} for the report."""', f"    return str(x) + '{i}'", "", ""]
    out += ["def compute_backoff(attempt):", '    """Exponential delay before the next try of a failed charge."""',
            "    return min(60, 2 ** attempt)", "", ""]
    for i in range(n, 2 * n):
        out += [f"def helper_{i}(x):", f'    """Format record {i} for the report."""', f"    return str(x) + '{i}'", "", ""]
    return "\n".join(out) + "\n"


class FocusTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "pay.py").write_text(_module())
        (self.ws / "small.py").write_text("def a():\n    return 1\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def read(self, cfg=None, **args):
        a = Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full())
        _, out, err = a._execute_call(ToolCall("c", "read_file", args))
        return a, str(out), err

    def test_schema_gets_focus_only_with_flag(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        self.assertIn("focus", a.registry.get("read_file").schema.parameters["properties"])
        b = Agent(ScriptedModel([]), self.ws, HarnessConfig.full().without("read_focus"))
        self.assertNotIn("focus", b.registry.get("read_file").schema.parameters["properties"])

    def test_focus_finds_the_section_with_synonyms(self):
        a, out, err = self.read(path="pay.py", focus="retry wait after a failed payment")
        self.assertFalse(err, out)
        self.assertIn("def compute_backoff", out)
        self.assertIn("sections matching focus", out)
        self.assertIn("[outline]", out)
        self.assertEqual(a.stats["read_focus_used"], 1)
        line = next(l for l in out.splitlines() if "def compute_backoff" in l)
        n = int(line.split("|")[0])
        self.assertEqual((self.ws / "pay.py").read_text().splitlines()[n - 1], "def compute_backoff(attempt):")

    def test_definition_name_bonus(self):
        _, out, _ = self.read(path="pay.py", focus="helper_57")
        first = next(l for l in out.splitlines() if "sections matching" in l)
        self.assertIn("best first", first)
        self.assertIn("def helper_57", out)

    def test_no_match_falls_back_to_plain_read(self):
        a, out, _ = self.read(path="pay.py", focus="kubernetes ingress")
        self.assertIn("Nothing in this file matched", out)
        self.assertIn("Payments service", out)
        self.assertEqual(a.stats["read_focus_no_match"], 1)

    def test_small_file_and_offset_ignore_focus(self):
        _, out, _ = self.read(path="small.py", focus="return")
        self.assertNotIn("sections matching", out)
        _, out, _ = self.read(path="pay.py", focus="backoff", offset=1, limit=5)
        self.assertNotIn("sections matching", out)
        self.assertIn("lines 1-5", out)

    def test_flag_off_ignores_focus(self):
        _, out, _ = self.read(HarnessConfig.full().without("read_focus"), path="pay.py", focus="backoff")
        self.assertNotIn("sections matching", out)

    def test_errors_still_come_from_read_file(self):
        _, out, err = self.read(path="missing.py", focus="x")
        self.assertTrue(err)
        self.assertIn("File not found", out)

    def test_read_counts_for_the_edit_staleness_check(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        a._execute_call(ToolCall("c", "read_file", {"path": "pay.py", "focus": "backoff"}))
        _, out, err = a._execute_call(ToolCall("c", "edit_file", {
            "path": "pay.py", "old_string": "return min(60, 2 ** attempt)", "new_string": "return min(30, 2 ** attempt)"}))
        self.assertFalse(err, out)

    def test_secret_in_focused_view_is_redacted(self):
        text = _module().replace("import time", 'import time\nSTRIPE_KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dc"\n'
                                 "def charge_with_key():\n    return STRIPE_KEY")
        (self.ws / "pay.py").write_text(text)
        _, out, _ = self.read(path="pay.py", focus="stripe key charge")
        self.assertNotIn("sk_live_4eC39HqLyjWDarjtT1zdp7dc", out)

    def test_view_stays_under_budget(self):
        from harness import tokens
        text = "\n".join(f"def backoff_{i}():\n" + "    delay = retry_wait()  # backoff\n" * 50 for i in range(20))
        v = fo.focused_view("x.py", text, "backoff retry delay", k=3, budget=600)
        self.assertLessEqual(tokens.count(v), 700)
        self.assertIn("backoff", v)

    def test_sections_split_long_blocks(self):
        lines = ["def big():"] + ["    x = 1"] * 150
        spans = fo.sections(lines)
        self.assertTrue(all(e - s <= 60 for s, e in spans))
        self.assertEqual(spans[0][0], 0)
        self.assertEqual(spans[-1][1], len(lines))

    def test_markdown_headings_are_sections(self):
        doc = "\n".join(["# Guide"] + [f"## Part {i}\n" + "text line\n" * 20 for i in range(10)]
                        + ["## Rollback\nTo undo a deploy, run the revert job.\n" + "more\n" * 10])
        (self.ws / "guide.md").write_text(doc)
        _, out, _ = self.read(path="guide.md", focus="undo deploy")
        self.assertIn("## Rollback", out)


    def test_acronyms_both_ways(self):
        lines = ["def setup():", "    pass", ""] + [f"def filler_{i}(x):\n    return x + {i}\n" for i in range(30)]
        lines += ["def _read_sse(resp):", "    for raw in resp:", "        yield raw", ""]
        lines += [f"def other_{i}(x):\n    return x * {i}\n" for i in range(30)]
        lines += ["def refresh(cache):", '    """Refetch once the time to live has passed."""', "    return cache", ""]
        text = "\n".join(lines).splitlines()
        spans = fo.sections(text)
        def best(q):
            s, e = fo.rank(text, spans, q)[0][1]
            return "\n".join(text[s:e])

        self.assertIn("def _read_sse", best("parse server sent events from the stream"))
        self.assertIn("def refresh", best("refetch after the TTL"))
        fo.ACRONYMS = False
        try:
            hits = fo.rank(text, spans, "parse server sent events from the stream")
            self.assertFalse(any("def _read_sse" in "\n".join(text[s:e]) for _, (s, e) in hits))
        finally:
            fo.ACRONYMS = True


if __name__ == "__main__":
    unittest.main()
