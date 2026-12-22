import json
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.jobpoll import job_state
from harness.types import ToolCall, ToolSchema


class JobPollTest(unittest.TestCase):
    def setUp(self):
        self.dirs = []
        self.reply = {"v": json.dumps({"job_id": "j1", "status": "queued"})}

    def tearDown(self):
        for d in self.dirs:
            shutil.rmtree(d, ignore_errors=True)

    def agent(self, cfg=None, name="jobs__get_status", read_only=True, external=True):
        t = Tool(ToolSchema(name, "Status.", {"type": "object", "properties": {"job_id": {"type": "string"}}}),
                 lambda c, a: self.reply["v"], read_only=read_only)
        t.external = external
        ws = tempfile.mkdtemp()
        self.dirs.append(ws)
        a = Agent(ScriptedModel([]), ws, cfg or HarnessConfig.full(), catalog=[t], clock=SimClock())
        for m in a.middleware:
            m.on_start(a)
        return a

    def poll(self, a, name="jobs__get_status", wait=10):
        _, out, _ = a._execute_call(ToolCall("c", name, {"job_id": "j1"}))
        a.clock.sleep(wait)
        return str(out)

    def test_second_unchanged_check_gets_a_wait_note(self):
        a = self.agent()
        self.assertNotIn("[harness] Job status", self.poll(a))
        out = self.poll(a)
        self.assertIn("unchanged across 2 checks over 10 s: still queued", out)
        self.assertIn("waiting for a free slot", out)
        self.assertIn("sleep 30", out)
        out = self.poll(a, wait=0)
        self.assertIn("3 checks", out)

    def test_loop_detector_does_not_call_a_poll_a_loop(self):
        a = self.agent()
        for _ in range(5):
            _, out, err = a._execute_call(ToolCall("c", "jobs__get_status", {"job_id": "j1"}))
            self.assertIsNone(a.loops.observe("jobs__get_status", {"job_id": "j1"}, str(out), err, {}))
            a.clock.sleep(10)
        a = self.agent(HarnessConfig.full().without("job_poll_notes"))
        hits = []
        for _ in range(3):
            _, out, err = a._execute_call(ToolCall("c", "jobs__get_status", {"job_id": "j1"}))
            hits.append(a.loops.observe("jobs__get_status", {"job_id": "j1"}, str(out), err, {}))
        self.assertTrue(hits[-1])

    def test_change_resets_and_finished_or_off_gets_nothing(self):
        a = self.agent()
        self.poll(a)
        self.reply["v"] = json.dumps({"job_id": "j1", "status": "running", "progress": 20})
        self.assertNotIn("[harness] Job status", self.poll(a))
        self.assertIn("still running, 20%", self.poll(a))
        self.reply["v"] = json.dumps({"job_id": "j1", "status": "succeeded"})
        self.assertNotIn("[harness] Job status", self.poll(a))
        self.assertNotIn("[harness] Job status", self.poll(a))
        a = self.agent(HarnessConfig.full().without("job_poll_notes"))
        self.poll(a)
        self.assertNotIn("[harness] Job status", self.poll(a))

    def test_stuck_needs_checks_and_time(self):
        a = self.agent()
        outs = [self.poll(a, wait=10) for _ in range(9)]
        self.assertNotIn("may be stuck", outs[-1])  # 9 checks but only 80 s
        for _ in range(4):
            out = self.poll(a, wait=600)
        self.assertIn("may be stuck", out)
        self.assertIn("don't start a second copy", out)

    def test_only_outside_read_only_tools(self):
        a = self.agent(read_only=False)
        self.poll(a)
        self.assertNotIn("[harness] Job status", self.poll(a))
        a = self.agent(external=False)
        self.poll(a)
        self.assertNotIn("[harness] Job status", self.poll(a))

    def test_what_counts_as_a_job(self):
        self.assertEqual(job_state('{"job_id": 1, "status": "running"}')[0], "running")
        self.assertEqual(job_state('{"name": "db", "status": "running"}'), (None, None))
        self.assertEqual(job_state('{"name": "db", "status": "running"}', "jobs__status job_id")[0], "running")
        self.assertEqual(job_state('{"ticket": "OPS-4", "status": "in_progress", "assignee": "d"}', "tickets__get"),
                         (None, None))
        self.assertEqual(job_state("Dana is busy 2-3 PM.", "cal__get"), (None, None))
        self.assertEqual(job_state("Export job 7 is still processing (41%)."), ("processing", 41.0))
        self.assertEqual(job_state('{"op": {"metadata": {"state": "RUNNING"}}, "operation": "x"}')[0], "RUNNING")
        self.assertEqual(job_state('{"export_id": "e", "status": "processing", "percent": 0.45}')[1], 45.0)


if __name__ == "__main__":
    unittest.main()
