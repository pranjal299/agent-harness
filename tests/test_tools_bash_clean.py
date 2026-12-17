"""bash output cleaning: ANSI codes, carriage-return redraws, repeated lines (tools round 27)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools.base import ToolContext, ToolError
from harness.tools.bench import bash_clean
from harness.tools.shell import bash, clean_output


class CleanOutputTest(unittest.TestCase):
    def test_ansi_removed(self):
        self.assertEqual(clean_output("\x1b[31;1mFAILED\x1b[0m x \x1b]0;title\x07done"), "FAILED x done")

    def test_carriage_return_redraw(self):
        self.assertEqual(clean_output("10%\r50%\r100%"), "100%")
        self.assertEqual(clean_output("abcdef\rXY"), "XYcdef")  # a shorter redraw leaves the tail, as a terminal does
        self.assertEqual(clean_output("line one\r\nline two\r\n"), "line one\nline two\n")

    def test_repeats_folded(self):
        self.assertEqual(clean_output("w\nw\nw\nw\nend"), "w\n[previous line repeated 3 more times]\nend")
        self.assertEqual(clean_output("w\nw\nend"), "w\nw\nend")  # two is left alone
        self.assertEqual(clean_output("a\n\n\n\nb"), "a\n\n\n\nb")  # blank lines are not folded

    def test_bench(self):
        r = bash_clean.run(HarnessConfig.full())
        for name in bash_clean.SCRIPTS:
            self.assertTrue(r[name]["visible"], name)
        self.assertLess(r["progress"]["tokens"], 100)


class BashCleanTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_flag_off_keeps_raw(self):
        ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_output_clean"))
        self.assertIn("\x1b[32m", bash(ctx, {"command": "printf '\\033[32mok\\033[0m\\n'"}))

    def test_timeout_tail_cleaned(self):
        ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_timeout_background"))
        cmd = (f"{sys.executable} -u -c \"import sys,time\nfor i in range(50): sys.stdout.write('\\r%d%%' % i)\n"
               f"sys.stdout.flush(); time.sleep(5)\"")
        with self.assertRaises(ToolError) as e:
            bash(ctx, {"command": cmd, "timeout": 1})
        self.assertIn("49%", str(e.exception))
        self.assertNotIn("\r", str(e.exception))

    def test_moved_command_output_cleaned(self):
        from harness.tools.shell import stop_background
        ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full())
        cmd = (f"{sys.executable} -u -c \"import sys,time\nfor i in range(50): sys.stdout.write('\\r%d%%' % i)\n"
               f"sys.stdout.flush(); time.sleep(5)\"")
        try:
            out = bash(ctx, {"command": cmd, "timeout": 1})
        finally:
            stop_background()
        self.assertIn("49%", out)
        self.assertIn("moved to the background", out)
        self.assertNotIn("\r", out)


if __name__ == "__main__":
    unittest.main()
