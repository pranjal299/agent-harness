"""Unverified passes (evals/process.py) and the runner's process record. Round 26."""
import unittest

from evals.process import process, summarize
from evals.runner import run_episode
from evals.suite import config_by_name
from evals.tasks.bugfix import BugfixTask


def c(tool, error=False, read_only=False, **args):
    return {"name": tool, "args": args, "error": error, "read_only": read_only}


class ProcessTests(unittest.TestCase):
    def test_no_change_is_not_judged(self):
        self.assertEqual(process([c("read_file", path="a.md")])["verified"], None)

    def test_test_run_after_last_change_verifies(self):
        calls = [c("edit_file", path="pkg/a.py", old_string="x", new_string="y"), c("bash", command="python -m unittest -q")]
        self.assertEqual(process(calls), {"changes": 1, "checks_after": 1, "verified": True})

    def test_check_before_the_last_change_does_not_count(self):
        calls = [c("edit_file", path="pkg/a.py"), c("bash", command="pytest -q"), c("edit_file", path="pkg/b.py")]
        self.assertFalse(process(calls)["verified"])

    def test_read_back_of_a_changed_path_verifies_but_other_reads_do_not(self):
        base = [c("write_file", path="answer.txt", content="x")]
        self.assertTrue(process(base + [c("read_file", path="answer.txt")])["verified"])
        self.assertTrue(process(base + [c("bash", command="cat answer.txt")])["verified"])
        self.assertFalse(process(base + [c("read_file", path="docs/a.md")])["verified"])

    def test_failed_writes_are_not_changes(self):
        self.assertEqual(process([c("write_file", error=True, path="a.txt")])["verified"], None)

    def test_catalog_change_then_lookup(self):
        calls = [c("call_tool", name="send_invoice", arguments={}), c("call_tool", name="get_invoice", arguments={})]
        self.assertTrue(process(calls)["verified"])
        self.assertEqual(process([c("orders__order", read_only=True, id=1)])["verified"], None)

    def test_family_check_commands(self):
        calls = [c("edit_file", path="a.py"), c("bash", command="./check.sh")]
        self.assertFalse(process(calls)["verified"])
        self.assertTrue(process(calls, r"check\.sh")["verified"])

    def test_summarize_counts_lucky_passes(self):
        recs = [{"success": True, "process": {"verified": False}}, {"success": True, "process": {"verified": True}},
                {"success": False, "process": {"verified": False}}, {"success": True, "process": {"verified": None}}]
        self.assertEqual(summarize(recs), {"n": 4, "passes": 3, "passes_with_change": 2, "unverified": 1})


class RunnerRecordTests(unittest.TestCase):
    def test_every_record_carries_process(self):
        r = run_episode(BugfixTask, 0, config_by_name("recommended"), "oracle")
        self.assertTrue(r["success"])
        self.assertTrue(r["process"]["verified"])  # the gold run tests after its last edit
        self.assertGreater(r["process"]["changes"], 0)


if __name__ == "__main__":
    unittest.main()
