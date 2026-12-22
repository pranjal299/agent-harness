"""grep_scope (tools round 116): each grep hit names the function or class it sits in."""
import os
import shutil
import tempfile
import time
import unittest
from dataclasses import replace

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.bench import grep_scope as bench
from harness.tools.grepscope import _indent_scopes, _python_scopes
from harness.types import ToolCall

PY = '''import os

LIMIT = retry_limit(3)


class Client:
    timeout = retry_limit(1)

    def connect(self):
        n = retry_limit(5)

        def inner():
            return retry_limit(2)
        return inner
'''


class GrepScopeTest(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)
        with open(os.path.join(self.ws, "client.py"), "w") as f:
            f.write(PY)

    def agent(self, on=True, **extra):
        base = HarnessConfig.full() if on else HarnessConfig.full().without("grep_scope")
        a = Agent(ScriptedModel([]), self.ws, replace(base, extra={**base.extra, **extra}))
        for m in a.middleware:
            m.on_start(a)
        return a

    def grep(self, a, pattern="retry_limit"):
        _, out, _ = a._execute_call(ToolCall("g", "grep", {"pattern": pattern}))
        return str(out)

    def test_python_hits_named(self):
        out = self.grep(self.agent())
        lines = {ln.split(":")[1]: ln for ln in out.splitlines() if ln.startswith("client.py:")}
        self.assertNotIn("[in", lines["3"])
        self.assertTrue(lines["7"].endswith("  [in Client]"))
        self.assertTrue(lines["10"].endswith("  [in Client.connect]"))
        self.assertTrue(lines["13"].endswith("  [in Client.connect.inner]"))
        # prefix and hit text unchanged
        self.assertIn("client.py:10: n = retry_limit(5)", lines["10"])

    def test_flag_off_unchanged(self):
        self.assertNotIn("[in", self.grep(self.agent(on=False)))

    def test_edit_refreshes_scope(self):
        a = self.agent()
        self.grep(a)
        time.sleep(0.01)
        with open(os.path.join(self.ws, "client.py"), "w") as f:
            f.write("def renamed():\n    retry_limit(1)\n")
        self.assertIn("[in renamed]", self.grep(a))

    def test_python_only_option_and_data_files(self):
        with open(os.path.join(self.ws, "app.js"), "w") as f:
            f.write("function boot() {\n  retry_limit(1);\n}\n")
        with open(os.path.join(self.ws, "conf.yaml"), "w") as f:
            f.write("a:\n  b: retry_limit\n")
        out = self.grep(self.agent())
        self.assertIn("[in boot]", out)
        self.assertNotIn("conf.yaml:2: b: retry_limit  [in", out)
        self.assertNotIn("[in boot]", self.grep(self.agent(**{"grep_scope.indent_rule": False})))

    def test_unknown_head_gives_no_tag_not_outer(self):
        src = "class Feed {\n    Q_INVOKABLE void Run(int x) {\n        hit();\n    }\n}\n"
        sc = _indent_scopes(src)
        self.assertEqual(sc[3], "")  # not "Feed"

    def test_python_scopes_match_ast_on_decorators(self):
        sc = _python_scopes("@dec\ndef f():\n    x = 1\n")
        self.assertEqual((sc[1], sc[2], sc[3]), ("", "", "f"))

    def test_bench_held_out_has_no_wrong_tags(self):
        for s in (bench.HELD_OUT, bench.HELD_OUT_2, bench.HELD_OUT_3):
            r = bench.held_out(s)
            self.assertEqual(r["wrong"], 0, r["bad"])
            self.assertEqual(r["extra"], 0, r["bad"])


if __name__ == "__main__":
    unittest.main()
