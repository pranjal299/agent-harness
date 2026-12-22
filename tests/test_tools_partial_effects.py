import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool, ToolError
from harness.tools.partial import CodePartialEffects, refused
from harness.types import ToolCall, ToolSchema


def _agent(fail=None, cfg=None):
    fail = fail or {}
    sent: list[str] = []
    count = {"n": 0}

    def send(ctx, args):
        count["n"] += 1
        if count["n"] in fail:
            msg, committed = fail[count["n"]]
            if committed:
                sent.append(args["to"])
            raise ToolError(msg)
        sent.append(args["to"])
        return "ok"

    w = Tool(ToolSchema("mail__send", "Send.", {"type": "object", "properties": {"to": {"type": "string"}},
                                                "required": ["to"]}), send)
    r = Tool(ToolSchema("mail__list", "List.", {"type": "object", "properties": {}}), lambda c, a: ",".join(sent),
             read_only=True)
    w.external = r.external = True
    ws = tempfile.mkdtemp()
    a = Agent(ScriptedModel([]), ws, cfg or HarnessConfig.full(), catalog=[w, r])
    for m in a.middleware:
        m.on_start(a)
    return a, ws, sent


def _run(a, code):
    _, out, err = a._execute_call(ToolCall("c1", "run_code", {"code": code}))
    return str(out), err


LOOP = "for i in range({n}):\n    tools.mail__list()\n    tools.mail__send(to='p%d' % i)\n{tail}"


class PartialEffectsTest(unittest.TestCase):
    def setUp(self):
        self.dirs = []

    def tearDown(self):
        for d in self.dirs:
            shutil.rmtree(d, ignore_errors=True)

    def make(self, **kw):
        a, ws, sent = _agent(**kw)
        self.dirs.append(ws)
        return a, sent

    def test_lists_writes_that_went_through_not_reads(self):
        a, sent = self.make()
        out, err = _run(a, LOOP.format(n=3, tail="{}['x']"))
        self.assertTrue(err)
        self.assertIn("3 call(s) with outside effects went through", out)
        for p in ("p0", "p1", "p2"):
            self.assertIn(f'"to": "{p}"', out)
        self.assertNotIn("mail__list(", out)
        self.assertEqual(a.stats.get("code_partial_effects"), 1)

    def test_refused_write_left_out_and_timeout_marked_unknown(self):
        a, sent = self.make(fail={2: ("HTTP 400: bad address", False)})
        out, _ = _run(a, "for i in range(3):\n    try:\n        tools.mail__send(to='p%d' % i)\n"
                         "    except Exception:\n        pass\n{}['x']")
        self.assertIn('"to": "p0"', out)
        self.assertNotIn('"to": "p1"', out)
        a, sent = self.make(fail={2: ("Request timed out", True)})
        out, _ = _run(a, LOOP.format(n=3, tail=""))
        self.assertIn('Outcome unknown (may have gone through): mail__send({"to": "p1"})', out)

    def test_clean_script_and_flag_off_get_no_note(self):
        a, _ = self.make()
        out, err = _run(a, LOOP.format(n=2, tail="print('ok')"))
        self.assertFalse(err)
        self.assertNotIn("[harness]", out)
        a, _ = self.make(cfg=HarnessConfig.full().without("code_partial_effects"))
        out, err = _run(a, LOOP.format(n=2, tail="{}['x']"))
        self.assertTrue(err)
        self.assertNotIn("went through", out)

    def test_syntax_error_and_failure_before_any_write(self):
        a, _ = self.make()
        out, err = _run(a, "for i in range(:\n  pass")
        self.assertTrue(err)
        self.assertNotIn("went through", out)
        out, err = _run(a, "{}['x']\ntools.mail__send(to='z')")
        self.assertNotIn("went through", out)

    def test_long_list_names_first_and_last(self):
        a, _ = self.make()
        out, _ = _run(a, LOOP.format(n=20, tail="{}['x']"))
        self.assertIn("20 call(s)", out)
        self.assertIn("... 8 more in between ...", out)
        self.assertIn('"to": "p0"', out)
        self.assertIn('"to": "p19"', out)
        self.assertNotIn('"to": "p9"', out)

    def test_plain_call_outside_scripts_not_recorded(self):
        a, _ = self.make()
        a._execute_call(ToolCall("x", "mail__send", {"to": "q"}))
        mw = next(m for m in a.middleware if isinstance(m, CodePartialEffects))
        self.assertEqual(mw.active, [])
        out, _ = _run(a, "{}['x']")
        self.assertNotIn("went through", out)

    def test_refused_wordings(self):
        for m in ("HTTP 400: x", "422 Unprocessable Entity", "Connection refused", "429 Too Many Requests",
                  "404 Not Found", "permission denied"):
            self.assertTrue(refused(m), m)
        for m in ("Read timed out", "HTTP 500 Internal Server Error", "upstream connect error or disconnect/reset "
                  "before headers", "socket closed unexpectedly", "HTTP 502 Bad Gateway"):
            self.assertFalse(refused(m), m)


if __name__ == "__main__":
    unittest.main()
