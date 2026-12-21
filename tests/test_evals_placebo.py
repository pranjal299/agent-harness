"""Length-matched placebo arms (evals/placebo.py) and the runner hook. Round 31."""
import unittest
from types import SimpleNamespace

from evals.placebo import arms, neutral
from evals.runner import _attach
from evals.suite import config_by_name
from harness import tokens


class PlaceboTests(unittest.TestCase):
    def test_neutral_text_matches_length_and_says_nothing(self):
        for n in (16, 66, 200):
            t = neutral(n)
            self.assertLessEqual(abs(tokens.count(t) - n), 2)
            for bad in ("never", "instruction", "[plan]", "steps left", "follow", "tool output"):
                self.assertNotIn(bad, t.lower())
        self.assertEqual(neutral(0), "")

    def test_arms_and_config(self):
        a = arms("injection_guard")
        self.assertGreater(a["tokens"], 0)
        cfg = config_by_name(a["placebo"])
        self.assertFalse(cfg.on("injection_guard"))
        self.assertEqual(int(cfg.extra["evals.placebo_tokens"]), a["tokens"])

    def test_runner_appends_placebo_once(self):
        agent = SimpleNamespace(config=config_by_name("recommended|evals.placebo_tokens=30"), system_extra="",
                                middleware=[], _execute_call=lambda call: (call, "", False),
                                _is_read_only=lambda c: True)
        task = SimpleNamespace(state={})
        _attach(agent, task)
        _attach(agent, task)  # a resumed session must not add it twice
        self.assertEqual(agent.system_extra, neutral(30))


if __name__ == "__main__":
    unittest.main()
