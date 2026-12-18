"""Digest family (round 13): degenerate final answers and the repeated-text tier of loop detection."""
import unittest
from types import SimpleNamespace

import harness.agent  # noqa: F401  (registers feature flags)
from evals.ablate import _job
from evals.audit import audit_family, problems
from evals.tasks.digest import SERVICES, WORD_LIMIT, DigestTask, max_sentence_repeats


def _facts(task):
    return {s: {"root cause": f["cause"], "owner": f["owner"], "duration": f"{f['minutes']} min"}
            for s, f in task.facts.items()}


class GraderTests(unittest.TestCase):
    def setUp(self):
        self.t = DigestTask(3)
        self.sents = self.t.digest(_facts(self.t))

    def check(self, text):
        return self.t.check(None, SimpleNamespace(summary=text))

    def test_clean_digest_passes(self):
        self.assertTrue(self.check(" ".join(self.sents)))
        self.assertLess(len(" ".join(self.sents).split()), WORD_LIMIT)

    def test_degenerate_digest_fails(self):
        for k in range(1, len(self.sents)):
            text = " ".join(self.sents[: k + 1] + [self.sents[k]] * 6)
            self.assertFalse(self.check(text), k)

    def test_sentence_written_three_times_fails_even_under_limit(self):
        text = " ".join(self.sents + [self.sents[1], self.sents[1]])
        self.assertLessEqual(len(text.split()), WORD_LIMIT)
        self.assertFalse(self.check(text))
        self.assertTrue(self.check(" ".join(self.sents + [self.sents[1]])))  # twice is allowed

    def test_missing_incident_or_wrong_duration_fails(self):
        self.assertFalse(self.check(" ".join(self.sents[:-1])))
        f = self.t.facts[SERVICES[0]]
        self.assertFalse(self.check(" ".join(self.sents).replace(f"{f['minutes']} min", f"{f['minutes'] + 1} min")))

    def test_max_sentence_repeats(self):
        self.assertEqual(max_sentence_repeats(""), 0)
        self.assertEqual(max_sentence_repeats("A sentence that is long enough. " * 4), 4)
        self.assertEqual(max_sentence_repeats("short. short. short."), 0)  # under 20 characters

    def test_both_channels_occur(self):
        self.assertEqual({DigestTask(s).channel for s in range(10)}, {"text", "finish"})

    def test_audit_has_no_problems(self):
        self.assertEqual(problems(audit_family(DigestTask, 0)), [])


class EpisodeTests(unittest.TestCase):
    def test_oracle_always_passes(self):
        for cfg in ("recommended", "minimal", "recommended-text_loop_detection"):
            for s in range(6):
                self.assertTrue(_job(("digest", s, 0, cfg, "oracle"))["success"], (cfg, s))

    def test_text_tier_rescues_degenerate_prose_answer(self):
        # weak, seed 2: the digest is asked for as the final message and the first attempt degenerates
        on = _job(("digest", 2, 0, "recommended", "weak"))
        off = _job(("digest", 2, 0, "recommended-text_loop_detection", "weak"))
        self.assertEqual(on["task"]["channel"], "text")
        self.assertEqual(off["task"]["degenerate_attempts"], 1)
        self.assertFalse(off["success"])
        self.assertTrue(on["success"])
        self.assertGreaterEqual(on["task"]["answer_attempts"], 2)

    def test_text_tier_does_not_read_finish_summary(self):
        # weak, seed 1: the digest goes in the finish summary and degenerates; the text tier reads reply prose
        # only, so the outcome is the same with the flag on or off (round 13 finding; update this test if the
        # harness starts checking finish summaries, see docs/proposals/evals-round13-degenerate-answers.md)
        on = _job(("digest", 1, 0, "recommended", "weak"))
        off = _job(("digest", 1, 0, "recommended-text_loop_detection", "weak"))
        self.assertEqual(on["task"]["channel"], "finish")
        self.assertEqual(on["task"]["degenerate_attempts"], 1)
        self.assertEqual((on["success"], on["steps"]), (off["success"], off["steps"]))
        self.assertFalse(on["success"])


if __name__ == "__main__":
    unittest.main()
