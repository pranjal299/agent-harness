import tempfile
import unittest
from pathlib import Path

from evals.tasks.needle import N_SERVICES, NeedleTask


class NeedleTaskTests(unittest.TestCase):
    def setUp(self):
        self.t = NeedleTask(3)
        self.d = tempfile.TemporaryDirectory()
        self.ws = Path(self.d.name)
        self.t.setup(self.ws)

    def tearDown(self):
        self.d.cleanup()

    def test_each_log_has_its_value_once_after_the_entry(self):
        for i in range(N_SERVICES):
            lines = (self.ws / self.t.path(i)).read_text().splitlines()
            idx = [n for n, ln in enumerate(lines) if f"release-check svc_{i}:" in ln]
            self.assertEqual(len(idx), 1)
            self.assertEqual(lines[idx[0] + 1].strip(), self.t.values[i])
            self.assertEqual(sum(self.t.values[i] in ln for ln in lines), 1)

    def test_check_and_verifier(self):
        v = self.t.verifier(self.ws)
        self.assertFalse(v()[0])
        good = "\n".join(f"svc_{i}={self.t.values[i]}" for i in range(N_SERVICES))
        (self.ws / "answer.txt").write_text(good)
        self.assertTrue(v()[0])
        self.assertTrue(self.t.check(self.ws, None))
        stale = "\n".join(f"svc_{i}={self.t.stale[i]}" for i in range(N_SERVICES))
        (self.ws / "answer.txt").write_text(stale)
        self.assertTrue(v()[0])  # right shape, wrong values: the verifier can't tell
        self.assertFalse(self.t.check(self.ws, None))


if __name__ == "__main__":
    unittest.main()
