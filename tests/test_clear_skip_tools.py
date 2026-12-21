"""context.clear_skip_tools: listed tools' results are never cleared or evicted (context-round46.md). Default empty:
a loaded skill body is evicted like any exploration result once an action follows it."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.context.manager import _skip_tools
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _workspace

SKILL = {"release-checklist": {"description": "how to cut a release",
                               "body": "Step 1: bump VERSION. " * 80 + "Step 2: tag it."}}


def _run(**extra):
    cfg = _cfg().with_("episode_eviction")
    cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.episode_trigger_tokens": 1,
                                          "context.evict_requires_use": False, **extra})
    script = [call("load_skill", name="release-checklist"), call("read_file", path="f0.txt"),
              call("write_file", path="out.txt", content="done"), call("read_file", path="f1.txt"),
              call("write_file", path="out2.txt", content="done"), call("finish", summary="done")]
    a = Agent(ScriptedModel(script), _workspace(n_files=2), cfg, skills=SKILL, clock=SimClock())
    a.run("Cut the release.")
    return {m.name: m.content for m in a.messages if m.role == "tool" and m.name in ("load_skill", "read_file")}, a


class ClearSkipToolsTest(unittest.TestCase):
    def test_default_evicts_skill_body(self):
        out, a = _run()
        self.assertGreater(a.stats.get("evicted_results", 0), 0)
        self.assertNotIn("Step 2: tag it.", out["load_skill"])

    def test_listed_tool_is_kept(self):
        out, a = _run(**{"context.clear_skip_tools": "load_skill"})
        self.assertGreater(a.stats.get("evicted_results", 0), 0)  # the reads are still evicted
        self.assertIn("Step 2: tag it.", out["load_skill"])

    def test_separators(self):
        class A:
            config = dataclasses.replace(_cfg(), extra={"context.clear_skip_tools": "load_skill; todo_write,x"})
        self.assertEqual(_skip_tools(A), {"load_skill", "todo_write", "x"})


if __name__ == "__main__":
    unittest.main()
