"""result_dedup: a repeated tool result becomes a pointer to the copy still in context (tools round 75)."""
import itertools
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import dedup as d
from harness.types import Message, ToolCall

_ids = itertools.count()
BIG = "".join(f"line {i}: some text that makes the file long enough\n" for i in range(40))


class DedupTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        (self.ws / "big.txt").write_text(BIG)
        (self.ws / "copy.txt").write_text(BIG)
        (self.ws / "small.txt").write_text("tiny\n")

    def agent(self, cfg=None):
        return Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full(), clock=SimClock())

    def run_call(self, a, name, **args):
        """Run one call the way the loop does and append its result to the conversation."""
        call, out, err = a._execute_call(ToolCall(f"d{next(_ids)}", name, args))
        a.messages.append(Message("tool", out, tool_call_id=call.id, name=call.name, meta={"args": call.args, "error": err}))
        return call, out, err

    def test_reread_points_back(self):
        a = self.agent()
        c1, out1, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn("line 39", out1)
        _, out2, err = self.run_call(a, "read_file", path="big.txt")
        self.assertFalse(err)
        self.assertTrue(out2.startswith(d.MARK), out2)
        self.assertIn(f"id {c1.id}", out2)
        self.assertNotIn("apart from timings", out2)
        self.assertEqual(a.stats["dedup_hits"], 1)
        self.assertGreater(a.stats["dedup_chars_saved"], 1000)
        # a third read points at the original, not at the pointer, and says the same thing
        _, out3, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn(f"id {c1.id}", out3)

    def test_flag_off_keeps_full_output(self):
        a = self.agent(HarnessConfig.full().without("result_dedup"))
        self.run_call(a, "read_file", path="big.txt")
        _, out2, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn("line 39", out2)

    def test_changed_file_is_not_folded(self):
        a = self.agent()
        self.run_call(a, "read_file", path="big.txt")
        (self.ws / "big.txt").write_text(BIG.replace("line 7:", "line 7 changed:"))
        _, out2, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn("line 7 changed", out2)
        self.assertNotIn("dedup_hits", a.stats)

    def test_short_output_left_alone(self):
        a = self.agent()
        self.run_call(a, "read_file", path="small.txt")
        _, out2, _ = self.run_call(a, "read_file", path="small.txt")
        self.assertIn("tiny", out2)

    def test_cleared_original_is_not_pointed_at(self):
        a = self.agent()
        c1, _, _ = self.run_call(a, "read_file", path="big.txt")
        a.messages[-1].content = "[cleared to save context: output of read_file. Re-run the call if you need it again.]"
        c2, out2, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn("line 39", out2)  # full output again
        _, out3, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn(f"id {c2.id}", out3)  # and that copy is the one pointed at now

    def test_note_appended_after_original_still_counts(self):
        a = self.agent()
        c1, _, _ = self.run_call(a, "read_file", path="big.txt")
        a.messages[-1].content += "\n\n[status: turn 3, context 12%]"
        _, out2, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn(f"id {c1.id}", out2)

    def test_summarized_away_original_is_not_pointed_at(self):
        a = self.agent()
        self.run_call(a, "read_file", path="big.txt")
        a.messages = [m for m in a.messages if m.role != "tool"]  # compaction dropped it
        _, out2, _ = self.run_call(a, "read_file", path="big.txt")
        self.assertIn("line 39", out2)

    def test_errors_never_folded(self):
        a = self.agent()
        self.run_call(a, "read_file", path="nope.txt")
        _, out2, err = self.run_call(a, "read_file", path="nope.txt")
        self.assertTrue(err)
        self.assertFalse(out2.startswith(d.MARK))

    def test_timings_ignored_and_said(self):
        a = self.agent()
        body = "".join(f"test_{i} PASSED\n" for i in range(30))
        (self.ws / "r1.txt").write_text(body + "==== 30 passed in 1.23s ====\n")
        (self.ws / "r2.txt").write_text(body + "==== 30 passed in 2.71s ====\n")
        self.run_call(a, "bash", command="cat r1.txt")
        _, out2, _ = self.run_call(a, "bash", command="cat r2.txt")
        self.assertTrue(out2.startswith(d.MARK), out2)
        self.assertIn("apart from timings", out2)
        self.assertIn("cat r1.txt", out2)  # a different call: its arguments are named

    def test_different_args_same_output_names_the_earlier_call(self):
        a = self.agent()
        self.run_call(a, "bash", command="cat big.txt")
        _, out2, _ = self.run_call(a, "bash", command="cat copy.txt")
        self.assertIn("cat big.txt", out2)

    def test_repeated_identical_call_gives_identical_pointer(self):
        """So the loop detector still sees a run of equal observations."""
        a = self.agent()
        self.run_call(a, "read_file", path="big.txt")
        outs = [self.run_call(a, "read_file", path="big.txt")[1] for _ in range(3)]
        self.assertEqual(len(set(outs)), 1)
        self.assertEqual(a.loops.detections if hasattr(a, "loops") else 0, 0)  # observe() is the loop's job, not run here

    def test_checkpoint_roundtrip(self):
        a = self.agent()
        c1, _, _ = self.run_call(a, "read_file", path="big.txt")
        st = [m for m in a.middleware if isinstance(m, d.ResultDedup)][0].state()
        b = self.agent()
        b.messages = list(a.messages)
        [m for m in b.middleware if isinstance(m, d.ResultDedup)][0].load_state(st)
        _, out2, _ = self.run_call(b, "read_file", path="big.txt")
        self.assertIn(f"id {c1.id}", out2)

    def test_min_chars_setting(self):
        cfg = HarnessConfig.full()
        cfg.extra["result_dedup.min_chars"] = 1
        a = self.agent(cfg)
        self.run_call(a, "read_file", path="small.txt")
        _, out2, _ = self.run_call(a, "read_file", path="small.txt")
        self.assertTrue(out2.startswith(d.MARK))


if __name__ == "__main__":
    unittest.main()
