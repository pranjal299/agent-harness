"""bash_input_notes (tools round 117): a command that asked for input it never got is named."""
import os
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.inputwait import find, program
from harness.types import ToolCall


class InputNotesTest(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)

    def bash(self, cmd, on=True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("bash_input_notes")
        a = Agent(ScriptedModel([]), self.ws, cfg)
        for m in a.middleware:
            m.on_start(a)
        _, out, _ = a._execute_call(ToolCall("b", "bash", {"command": cmd}))
        return str(out), a

    def test_rm_i_exit_zero_is_named(self):
        open(os.path.join(self.ws, "old.log"), "w").close()
        out, a = self.bash("rm -i old.log")
        self.assertIn("[harness] rm asked for input", out)
        self.assertIn("exited with code 0", out)
        self.assertTrue(os.path.exists(os.path.join(self.ws, "old.log")))
        self.assertEqual(a.stats.get("bash_input_notes"), 1)

    def test_flag_off(self):
        open(os.path.join(self.ws, "old.log"), "w").close()
        self.assertNotIn("asked for input", self.bash("rm -i old.log", on=False)[0])

    def test_eof_error_uses_printed_prompt(self):
        out = ("Delete cache? [y/N] \nTraceback (most recent call last):\n  File \"a.py\", line 1\n"
               "    x = input('Delete cache? [y/N] ')\nEOFError: EOF when reading a line\n[exit code 1]")
        self.assertEqual(find("python3 a.py", out), ("python3 a.py", "Delete cache? [y/N]", 1))

    def test_harmless_output_not_named(self):
        self.assertIsNone(find("cat doc.txt", "Are you sure? [y/N]"))
        self.assertIsNone(find("bash run.sh", "Press Enter to continue (skipped)\nstep1\ndone"))
        self.assertIsNone(find("python3 d.py", '{"question": "Are you sure?"}'))
        self.assertIsNone(find("printf 'y\\n' | python3 m.py", "Select target [1-2]: "))

    def test_program_names(self):
        self.assertEqual(program("FOO=1 timeout 5s npx create-app x"), "npx")
        self.assertEqual(program("cd a && python3 setup.py"), "python3 setup.py")
        self.assertEqual(program("npm init | tee log.txt"), "npm")
        self.assertEqual(program("python3 setup.py install"), "python3 setup.py")
        self.assertEqual(program("git clean -i"), "git clean")


if __name__ == "__main__":
    unittest.main()
