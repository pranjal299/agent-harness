"""tool_hooks: operator commands before and after tool calls, failing closed (tools round 76)."""
import itertools
import json
import shutil
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import errors, hooks as hk
from harness.tools.denials import is_denial
from harness.types import ToolCall

_ids = itertools.count()
PY = sys.executable


class HooksTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.hd = Path(tempfile.mkdtemp())  # hooks live outside the workspace
        for p in (self.ws, self.hd):
            self.addCleanup(shutil.rmtree, p, True)
        (self.ws / "a.txt").write_text("hello\n")

    def script(self, name, body):
        p = self.hd / name
        p.write_text(textwrap.dedent(body))
        return [PY, str(p)]

    def agent(self, hooks, cfg=None):
        cfg = cfg or HarnessConfig.full()
        cfg.extra["tool_hooks"] = hooks
        return Agent(ScriptedModel([]), self.ws, cfg, clock=SimClock())

    def call(self, a, name, raw=None, **args):
        return a._execute_call(ToolCall(f"h{next(_ids)}", name, args, raw))

    GUARD = '''
        import json, sys
        d = json.load(sys.stdin)
        if "rm -rf" in d["args"].get("command", ""):
            print("no recursive deletes here", file=sys.stderr); sys.exit(2)
    '''

    def test_exit2_denies_with_reason_and_counts_as_policy(self):
        a = self.agent([{"name": "guard", "tools": "bash", "command": self.script("g.py", self.GUARD)}])
        _, out, err = self.call(a, "bash", command="rm -rf build")
        self.assertTrue(err)
        self.assertIn("guard hook refused", out)
        self.assertIn("no recursive deletes", out)
        self.assertTrue(is_denial(out, err))
        self.assertEqual(errors.classify(out), "permission")
        _, out, err = self.call(a, "bash", command="echo ok")
        self.assertFalse(err, out)
        self.assertEqual(a.stats["hook_runs"], 2)

    def test_tools_glob_limits_where_it_runs(self):
        a = self.agent([{"name": "guard", "tools": ["bash"], "command": self.script("g.py", self.GUARD)}])
        self.call(a, "read_file", path="a.txt")
        self.assertNotIn("hook_runs", a.stats)

    def test_json_deny_and_rewrite(self):
        body = '''
            import json, sys
            d = json.load(sys.stdin)
            c = d["args"]["command"]
            if "curl" in c:
                print(json.dumps({"decision": "deny", "reason": "no network"}))
            else:
                print(json.dumps({"args": {"command": c + " && echo REWRITTEN"}}))
        '''
        a = self.agent([{"name": "net", "tools": "bash", "command": self.script("n.py", body)}])
        _, out, err = self.call(a, "bash", command="curl x")
        self.assertTrue(err)
        self.assertIn("no network", out)
        _, out, err = self.call(a, "bash", command="echo hi")
        self.assertFalse(err, out)
        self.assertIn("REWRITTEN", out)
        self.assertEqual(a.stats["hook_rewrites"], 1)

    def test_failures_block_by_default(self):
        cases = {"crash.py": "raise SystemExit(1)\n", "garbage.py": "print('not json')\n",
                 "slow.py": "import time; time.sleep(30)\n", "weird.py": "import json; print(json.dumps({'decision': 'maybe'}))\n"}
        for name, body in cases.items():
            a = self.agent([{"name": "g", "tools": "bash", "command": self.script(name, body), "timeout_s": 1}])
            _, out, err = self.call(a, "bash", command="echo SHOULD-NOT-RUN")
            self.assertTrue(err, name)
            self.assertNotIn("SHOULD-NOT-RUN", out)  # the command never ran
            self.assertIn("set to block calls when it fails", out, name)
            self.assertEqual(a.stats["hook_failed_closed"], 1, name)
            self.assertEqual(errors.classify(out), "permission", name)

    def test_missing_command_blocks(self):
        a = self.agent([{"name": "g", "command": ["/nonexistent/guard"]}])
        _, out, err = self.call(a, "read_file", path="a.txt")
        self.assertTrue(err)
        self.assertIn("could not start", out)

    def test_failure_continue_lets_call_run(self):
        a = self.agent([{"name": "g", "command": self.script("c.py", "raise SystemExit(3)\n"), "on_failure": "continue"}])
        _, out, err = self.call(a, "read_file", path="a.txt")
        self.assertFalse(err, out)
        self.assertEqual(a.stats["hook_failures"], 1)

    def test_timeout_kills_process_group(self):
        marker = self.hd / "child_alive"
        body = f'''
            import subprocess, sys, time
            subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3); open({str(marker)!r}, 'w').write('x')"])
            time.sleep(30)
        '''
        a = self.agent([{"name": "g", "command": self.script("t.py", body), "timeout_s": 0.5}])
        self.call(a, "read_file", path="a.txt")
        import time
        time.sleep(3.5)
        self.assertFalse(marker.exists())

    def test_first_refusal_ends_chain(self):
        seen = self.hd / "second_ran"
        a = self.agent([{"name": "one", "command": self.script("1.py", "import sys; sys.exit(2)\n")},
                        {"name": "two", "command": self.script("2.py", f"open({str(seen)!r}, 'w')\n")}])
        _, out, err = self.call(a, "read_file", path="a.txt")
        self.assertTrue(err)
        self.assertFalse(seen.exists())

    def test_raw_args_parsed_before_hook(self):
        a = self.agent([{"name": "guard", "tools": "bash", "command": self.script("g.py", self.GUARD)}])
        _, out, err = self.call(a, "bash", raw='{"command": "rm -rf /tmp/x"}')
        self.assertTrue(err)
        self.assertIn("refused", out)

    def test_after_hook_adds_notes(self):
        body = '''
            import json, sys
            d = json.load(sys.stdin)
            print(f"checked {d['args']['path']}: {len(d['output'])} chars", file=sys.stderr); sys.exit(2)
        '''
        a = self.agent([{"name": "lint", "event": "after", "tools": "read_file", "command": self.script("l.py", body)}])
        _, out, err = self.call(a, "read_file", path="a.txt")
        self.assertFalse(err)
        self.assertIn("[hook lint] checked a.txt", out)

    def test_after_hook_path_placeholder(self):
        a = self.agent([{"name": "wc", "event": "after", "command": f"{PY} -c \"import sys; print(open(sys.argv[1]).read().strip())\" {{path}}"}])
        _, out, _ = self.call(a, "read_file", path="a.txt")
        self.assertIn("[hook wc] hello", out)
        _, out, _ = self.call(a, "bash", command="echo x")  # no path argument: skipped
        self.assertNotIn("[hook wc]", out)

    def test_after_hook_failure_continue_and_block(self):
        a = self.agent([{"name": "scan", "event": "after", "command": self.script("s.py", "raise SystemExit(1)\n")}])
        _, out, err = self.call(a, "read_file", path="a.txt")
        self.assertFalse(err)
        self.assertIn("hello", out)
        self.assertIn("[hook scan failed", out)
        a = self.agent([{"name": "scan", "event": "after", "on_failure": "block",
                         "command": self.script("s.py", "raise SystemExit(1)\n")}])
        _, out, err = self.call(a, "read_file", path="a.txt")
        self.assertNotIn("hello", out)
        self.assertIn("result is withheld", out)

    def test_bad_config_raises(self):
        with self.assertRaises(ValueError):
            self.agent([{"name": "x", "event": "during", "command": "true"}])
        with self.assertRaises(ValueError):
            self.agent([{"name": "x", "on_failure": "maybe", "command": "true"}])

    def test_flag_off_and_no_hooks_inert(self):
        cfg = HarnessConfig.full().without("tool_hooks")
        a = self.agent([{"name": "g", "command": self.script("1.py", "import sys; sys.exit(2)\n")}], cfg)
        _, out, err = self.call(a, "read_file", path="a.txt")
        self.assertFalse(err)
        a = self.agent([])
        self.call(a, "read_file", path="a.txt")
        self.assertNotIn("hook_runs", a.stats)

    def test_payload_shape(self):
        dump = self.hd / "payload.json"
        a = self.agent([{"name": "d", "confine": "off",  # this hook writes a file; confined guards cannot
                         "command": self.script("d.py", f"import sys; open({str(dump)!r}, 'w').write(sys.stdin.read())\n")}])
        self.call(a, "read_file", path="a.txt")
        d = json.loads(dump.read_text())
        self.assertEqual(d["event"], "before_tool")
        self.assertEqual(d["tool"], "read_file")
        self.assertEqual(d["args"], {"path": "a.txt"})
        self.assertEqual(Path(d["workspace"]), self.ws.resolve())


if __name__ == "__main__":
    unittest.main()
