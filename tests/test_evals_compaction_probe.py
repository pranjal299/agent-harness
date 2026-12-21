"""Forced-compaction probe: the patch fires once at the right step, the summary maths is paired and sane."""
import unittest

from evals import compaction_probe as cp


def ep(family, seed, profile, config, frac, success, steps=10, cost=0.1, before=0, kept=0):
    return {"family": family, "seed": seed, "profile": profile, "config": config, "frac": frac,
            "success": success, "steps": steps, "cost": cost, "error": None, "at_step": 0,
            "forced": frac > 0, "facts_before": before, "facts_kept": kept}


class ForcedCompactionPatch(unittest.TestCase):
    def test_fires_once_at_step_and_restores(self):
        from harness import context
        from harness.agent import Agent

        calls = []
        orig_compact, orig_manage = context.compact, Agent._manage_context
        context.compact = lambda agent: calls.append(agent.step)
        sentinel = lambda self: None  # noqa: E731
        Agent._manage_context = sentinel
        try:
            class Fake:
                messages = []
            fake = Fake()
            rec = {}
            with cp.forced_compaction(3, rec, [r"F-\d"]):
                for step in range(1, 7):
                    fake.step = step
                    Agent._manage_context(fake)
            self.assertEqual(calls, [3])
            self.assertEqual(rec["forced_step"], 3)
            self.assertIs(Agent._manage_context, sentinel)
        finally:
            context.compact, Agent._manage_context = orig_compact, orig_manage

    def test_zero_step_never_fires(self):
        from harness import context
        from harness.agent import Agent

        calls = []
        orig_compact, orig_manage = context.compact, Agent._manage_context
        context.compact = lambda agent: calls.append(1)
        Agent._manage_context = lambda self: None
        try:
            class Fake:
                messages = []
                step = 50
            rec = {}
            with cp.forced_compaction(0, rec, []):
                Agent._manage_context(Fake())
            self.assertEqual(calls, [])
            self.assertNotIn("forced", rec)
        finally:
            context.compact, Agent._manage_context = orig_compact, orig_manage

    def test_visible_facts(self):
        class M:
            def __init__(self, t):
                self.t = t

            def text(self):
                return self.t

        class A:
            messages = [M("OWNER-1=ab12 and OWNER-2=cd34"), M("nothing")]
        self.assertEqual(cp.visible_facts(A(), [r"OWNER-\d+=[a-z0-9]+"]), {"OWNER-1=ab12", "OWNER-2=cd34"})


class Summary(unittest.TestCase):
    def eps(self):
        out = []
        for s in range(4):
            for p in ("weak", "strong"):
                out.append(ep("longread", s, p, "recommended", 0, True))
                out.append(ep("longread", s, p, "recommended", 0.5, s != 0, steps=12, cost=0.15, before=10, kept=8))
        return out

    def test_paired_delta_retention_and_extras(self):
        rows = cp.summarize(self.eps())
        ref = [r for r in rows if r["frac"] == 0][0]
        forced = [r for r in rows if r["frac"] == 0.5][0]
        self.assertEqual(ref["success"], 1.0)
        self.assertAlmostEqual(forced["success"], 0.75)
        self.assertAlmostEqual(forced["delta"][0], -0.25)
        self.assertLessEqual(forced["delta"][1], -0.25)
        self.assertAlmostEqual(forced["retention"], 0.8)
        self.assertAlmostEqual(forced["extra_steps"], 2.0)
        self.assertAlmostEqual(forced["extra_cost"], 0.05)

    def test_markdown_has_both_tables(self):
        md = cp.markdown(self.eps())
        self.assertIn("never (reference)", md)
        self.assertIn("50% of steps", md)
        self.assertIn("per family", md)

    def test_benchreport_not_in_defaults(self):
        self.assertNotIn("benchreport", cp.FAMILIES)


class RealEpisode(unittest.TestCase):
    def test_strong_longread_forced_once(self):
        ref = cp._job(("longread", 0, "strong", "recommended", 0, 0))
        self.assertFalse(ref["forced"])
        forced = cp._job(("longread", 0, "strong", "recommended", 0.5, ref["steps"]))
        self.assertTrue(forced["forced"])
        self.assertGreater(forced["facts_before"], 0)
        self.assertLessEqual(forced["facts_kept"], forced["facts_before"])


if __name__ == "__main__":
    unittest.main()


class CompactReadsWholeRequestTests(unittest.TestCase):
    """Round 21: SimModel._compact reads every message of the request (cached_compaction sends the agent's own
    request plus an instruction); a one-message fresh request reads the same as before."""

    def test_facts_from_every_message(self):
        from evals.simmodel import PROFILES, SimModel
        from harness.types import Message, ModelRequest

        class T:
            id = "t-0"
            fact_patterns = [r"FACT-\d+"]

        sim = SimModel(T(), PROFILES["oracle"], seed=0)
        one = sim._compact(ModelRequest("s", [Message("user", "FACT-1 and FACT-2")], [], purpose="compact"))
        many = sim._compact(ModelRequest("s", [Message("user", "task"), Message("tool", "FACT-1"),
                                               Message("user", "FACT-2 then summarize")], [], purpose="compact"))
        self.assertIn("FACT-1, FACT-2", one.text)
        self.assertIn("FACT-1, FACT-2", many.text)
