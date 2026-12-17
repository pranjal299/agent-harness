import unittest

from evals import judge

EX = [{"rubric": "r", "answer": f"good {i}", "label": True} for i in range(6)] + \
     [{"rubric": "r", "answer": f"bad {i}", "label": False} for i in range(6)]


class JudgeTests(unittest.TestCase):
    def test_perfect_judge_installed(self):
        j, st = judge.gate(lambda r, a: a.startswith("good"), examples=EX)
        self.assertIsNotNone(j)
        self.assertEqual(st["kappa"], 1.0)

    def test_constant_judge_rejected(self):
        j, st = judge.gate(lambda r, a: True, examples=EX)
        self.assertIsNone(j)
        self.assertEqual(st["kappa"], 0.0)

    def test_no_judge(self):
        j, st = judge.gate(None)
        self.assertIsNone(j)
        self.assertFalse(st["installed"])


if __name__ == "__main__":
    unittest.main()
