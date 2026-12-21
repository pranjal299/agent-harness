"""Fixed prefix audit (round 17): first-call input tokens on a trivial task must not grow unexplained."""
import json
import unittest

from evals import prefix as P


class PrefixTests(unittest.TestCase):
    def test_no_unexplained_growth(self):
        base = json.loads(P.BASELINE_PATH.read_text())
        grew = P.growth(P.measure_all(), base)
        self.assertEqual(grew, [], "the fixed prefix grew; if intended, run `python -m evals.prefix --save` "
                                   "and say why in the commit")

    def test_parts_add_up_and_presets_differ(self):
        r = P.measure("recommended", "mid")
        self.assertEqual(r["total"], r["system"] + r["tools"] + r["first_message"])
        self.assertGreater(r["tools"], P.measure("minimal", "mid")["tools"])

    def test_growth_rule(self):
        base = {"a": {"system": 100, "tools": 1000, "first_message": 10, "total": 1110}}
        same = {"a": dict(base["a"])}
        self.assertEqual(P.growth(same, base), [])
        big = {"a": {"system": 100, "tools": 1200, "first_message": 10, "total": 1310}}
        self.assertTrue(any("tools" in g for g in P.growth(big, base)))
        tiny = {"a": {"system": 100, "tools": 1000, "first_message": 15, "total": 1115}}  # +50% but 5 tokens
        self.assertEqual(P.growth(tiny, base), [])
        self.assertEqual(P.growth({"b": base["a"]}, base), ["b: not in the baseline"])


if __name__ == "__main__":
    unittest.main()
