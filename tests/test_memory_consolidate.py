import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness.agent import Agent, SimClock
from harness.config import HarnessConfig
from harness.context.memory import MEMORY_CONSOLIDATE, MEMORY_FOLDER
from harness.models.scripted import ScriptedModel, call


def _run(mem: Path, script, compact_text="Release lessons\n- run tools/release.py --sign", on=True, **extra):
    cfg = HarnessConfig.full().with_(MEMORY_FOLDER)
    if on:
        cfg = cfg.with_(MEMORY_CONSOLIDATE)
    cfg = replace(cfg, verify_before_finish=False, extra={**cfg.extra, "context.memory_dir": str(mem), **extra})
    ws = Path(tempfile.mkdtemp())
    (ws / "a.txt").write_text("hello\n")
    model = ScriptedModel(script + [call("finish", summary="done")], compact_text=compact_text)
    res = Agent(model, ws, cfg, clock=SimClock()).run("Cut release 1.2 of billing")
    return res, model


class MemoryConsolidateTest(unittest.TestCase):
    def test_off_by_default(self):
        self.assertFalse(HarnessConfig.full().on(MEMORY_CONSOLIDATE))
        mem = Path(tempfile.mkdtemp())
        _, model = _run(mem, [call("bash", command="touch x")], on=False)
        self.assertFalse((mem / "lessons.md").exists())
        self.assertFalse([r for r in model.requests if r.purpose == "compact"])

    def test_writes_lessons_after_the_session_and_counts_the_cost(self):
        mem = Path(tempfile.mkdtemp())
        res, model = _run(mem, [call("bash", command="touch x")])
        text = (mem / "lessons.md").read_text()
        self.assertEqual(text.splitlines()[0], "Release lessons")  # the model's description stays the index line
        self.assertIn("may be stale", text.splitlines()[1])
        side = [r for r in model.requests if r.purpose == "compact"]
        self.assertEqual(len(side), 1)
        self.assertIn("bash command=touch x", side[0].messages[0].content)
        self.assertIn("(no lessons file yet)", side[0].messages[0].content)
        self.assertEqual(res.stats.get("consolidations"), 1)
        _, model2 = _run(mem, [call("bash", command="touch y")])
        self.assertIn("Release lessons", model2.requests[-1].messages[0].content)  # old file goes back in

    def test_memory_tool_calls_and_secrets_stay_out(self):
        mem = Path(tempfile.mkdtemp())
        _, model = _run(mem, [call("memory_view", path=""), call("bash", command="touch x")],
                        compact_text="Notes\napi_key=abc")
        body = [r for r in model.requests if r.purpose == "compact"][0].messages[0].content
        self.assertNotIn("memory_view", body)
        self.assertFalse((mem / "lessons.md").exists())  # a reply that looks like a secret is not saved

    def test_transcript_is_capped_newest_kept(self):
        mem = Path(tempfile.mkdtemp())
        script = [call("bash", command=f"echo step{i} > f{i}") for i in range(30)]
        _, model = _run(mem, script, **{"context.consolidate_input_tokens": 100})
        body = [r for r in model.requests if r.purpose == "compact"][0].messages[0].content
        self.assertIn("(earlier calls cut)", body)
        self.assertIn("step29", body)
        self.assertNotIn("step0 ", body)


if __name__ == "__main__":
    unittest.main()
