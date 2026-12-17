"""Lead round 5: core changes the tools workstream asked for (end-of-run hook, long-line truncation)."""
from __future__ import annotations

import unittest

from harness import Agent
from harness.middleware import Middleware
from harness.models.scripted import ScriptedModel, call
from tests.test_harness import tool_outputs, ws


class LongLineTruncation(unittest.TestCase):
    def test_minified_line_is_not_dropped_whole(self):
        d = ws({"app.min.js": "// header\n" + "var a=1;" * 20000})
        res = Agent(ScriptedModel([[call("bash", command="cat app.min.js")], [call("finish", summary="x")]]), d).run("t")
        out = tool_outputs(res)[0]
        self.assertIn("output truncated", out)
        self.assertIn("var a=1;var a=1;", out)  # the cut keeps part of the long line

    def test_line_structured_output_still_ends_on_a_line(self):
        d = ws({"big.log": "\n".join(f"line {i} " + "x" * 60 for i in range(2000))})
        res = Agent(ScriptedModel([[call("bash", command="cat big.log")], [call("finish", summary="x")]]), d).run("t")
        head = tool_outputs(res)[0].split("\n[output truncated")[0]
        self.assertTrue(head.rstrip().endswith("x" * 60))


class EndHook(unittest.TestCase):
    def test_on_end_runs_once_with_the_result(self):
        seen = []

        class Rec(Middleware):
            def on_end(self, agent, result):
                seen.append(result.finished)

        agent = Agent(ScriptedModel([[call("finish", summary="done")]]), ws({}))
        agent.middleware.append(Rec(agent))
        res = agent.run("t")
        self.assertEqual(seen, [True])
        self.assertTrue(res.finished)


if __name__ == "__main__":
    unittest.main()
