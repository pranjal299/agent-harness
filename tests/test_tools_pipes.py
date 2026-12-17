import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import pipes
from harness.types import ToolCall

HAS_BASH = shutil.which("bash") is not None


class ParseTest(unittest.TestCase):
    def test_pipelines(self):
        self.assertEqual(pipes.pipelines("a | b && c"), [["a", "b"], ["c"]])
        self.assertEqual(pipes.pipelines('x 2>&1 | grep -E "e|f" || true'), [["x 2>&1", 'grep -E "e|f"'], ["true"]])
        self.assertEqual(pipes.pipelines("f &>/dev/null | cat; echo 'a|b'"), [["f &>/dev/null", "cat"], ["echo 'a|b'"]])
        self.assertEqual(pipes.pipelines("(a | b) | c"), [["(a | b)", "c"]])
        self.assertEqual(pipes.pipelines("for f in x; do t | tail; done")[1], ["t", "tail"])
        self.assertEqual(pipes.pipelines("a |& b"), [["a", "b"]])

    def test_benign(self):
        self.assertTrue(pipes.benign("yes", 141))
        self.assertTrue(pipes.benign("grep -r zzz .", 1))
        self.assertTrue(pipes.benign("git grep zzz", 1))
        self.assertTrue(pipes.benign("diff a b", 1))
        self.assertTrue(pipes.benign("xargs grep -l zzz", 123))
        self.assertFalse(pipes.benign("python -m pytest", 1))
        self.assertFalse(pipes.benign("grep -r zzz .", 2))  # grep error, not "no match"

    def test_wants_status(self):
        self.assertEqual(pipes.wants_status("pytest | tail"), HAS_BASH)
        self.assertFalse(pipes.wants_status("pytest -q"))
        self.assertFalse(pipes.wants_status("a || b"))
        self.assertFalse(pipes.wants_status("server | tee log &"))

    def test_note_names_the_failing_stage(self):
        note = pipes.pipe_note("pytest -q | tail -3", [[1, 0]])
        self.assertIn("`pytest -q` exited 1", note)
        self.assertIn("`tail -3`", note)
        self.assertEqual(pipes.pipe_note("yes | head", [[141, 0]]), "")
        self.assertIn("may only mean `head -5` stopped", pipes.pipe_note("py gen.py | head -5", [[1, 0]]))
        self.assertEqual(pipes.pipe_note("py gen.py | head -5", [[1, 0]], output="BrokenPipeError: x"), "")

    def test_exit_line(self):
        self.assertEqual(pipes.exit_line(137, True), "[exit code 137: killed with SIGKILL, often for running out of memory]")
        self.assertEqual(pipes.exit_line(137, False), "[exit code 137]")
        self.assertEqual(pipes.exit_line(2, True), "[exit code 2]")


@unittest.skipUnless(HAS_BASH, "needs bash")
class ToolTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "t.py").write_text('import sys\nprint("1 failed")\nsys.exit(1)\n')
        (self.ws / "notes.txt").write_text("alpha\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def bash(self, cmd, cfg=None):
        a = Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full())
        _, out, _ = a._execute_call(ToolCall(id="c1", name="bash", args={"command": cmd}))
        return out

    def test_masked_failure_is_reported(self):
        out = self.bash("python3 t.py | tail -1")
        self.assertIn("1 failed", out)
        self.assertIn("[pipe: `python3 t.py` exited 1", out)

    def test_chained_pipe_is_reported(self):
        out = self.bash("python3 t.py | tail -1 && echo ok")
        self.assertIn("ok", out)
        self.assertIn("`python3 t.py` exited 1", out)

    def test_exit_code_kept(self):
        self.assertIn("[exit code 3]", self.bash("echo hi | cat; exit 3"))
        self.assertIn("[exit code 4]", self.bash("echo hi | (exit 4)"))
        self.assertIn("got 1", self.bash("false | true; false; echo got $?"))

    def test_clean_and_benign_pipes_add_nothing(self):
        for cmd in ("cat notes.txt | sort", "yes | head -2", "grep zzz notes.txt | wc -l", "ls | sort"):
            self.assertNotIn("[pipe:", self.bash(cmd), cmd)

    def test_flag_off(self):
        out = self.bash("python3 t.py | tail -1", HarnessConfig.full().without("bash_pipe_status"))
        self.assertNotIn("[pipe:", out)

    def test_no_temp_files_left(self):
        before = set(Path(tempfile.gettempdir()).glob("harness-ps-*"))
        self.bash("python3 t.py | tail -1")
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("harness-ps-*")) - before, set())


if __name__ == "__main__":
    unittest.main()
