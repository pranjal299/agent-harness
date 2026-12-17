"""Contract tests for the extension points workstreams build on."""
import tempfile
import unittest

from harness import middleware as mw
from harness.agent import Agent, SimClock
from harness.config import FEATURE_FLAGS, HarnessConfig, register_flag
from harness.models.scripted import ScriptedModel, call

FLAG = register_flag("test_echo_mw", "test-only middleware", area="lead", default=False)


@mw.register(FLAG)
class EchoMW(mw.Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.seen = []

    def before_tool(self, agent, call):
        if call.name == "bash" and "forbidden" in call.args.get("command", ""):
            return "Error: blocked by test middleware"
        return None

    def after_tool(self, agent, call, out, is_error):
        self.seen.append(call.name)
        return out + "\n[echo]"

    def tail_notes(self, agent):
        return ["[mw-note]"]

    def on_finish(self, agent, summary):
        return (False, "not yet") if len(self.seen) < 2 else None


class MiddlewareTest(unittest.TestCase):
    def test_registered_flag_presets(self):
        self.assertIn(FLAG, FEATURE_FLAGS)
        self.assertFalse(HarnessConfig.full().on(FLAG))  # default False
        self.assertTrue(HarnessConfig.full().with_(FLAG).on(FLAG))
        self.assertFalse(HarnessConfig.minimal().on(FLAG))
        self.assertIn(FLAG, HarnessConfig.minimal().with_(FLAG).enabled())

    def test_hooks_run_in_loop(self):
        ws = tempfile.mkdtemp()
        model = ScriptedModel([call("bash", command="echo hi"), call("finish", summary="a"),
                               call("bash", command="forbidden"), call("finish", summary="b")])
        cfg = HarnessConfig.full().with_(FLAG)
        agent = Agent(model, ws, cfg, clock=SimClock())
        res = agent.run("go")
        self.assertTrue(res.finished)
        tools = [m for m in res.messages if m.role == "tool"]
        self.assertIn("[echo]", tools[0].content)
        self.assertIn("[mw-note]", tools[0].content)
        self.assertIn("not yet", tools[1].content)  # first finish refused by on_finish
        self.assertIn("blocked by test middleware", tools[2].content)

    def test_off_flag_builds_nothing(self):
        agent = Agent(ScriptedModel([]), tempfile.mkdtemp(), HarnessConfig.full())
        self.assertFalse(any(isinstance(m, EchoMW) for m in agent.middleware))


if __name__ == "__main__":
    unittest.main()
