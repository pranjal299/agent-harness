import unittest

from evals.run_live import run_capped


class SpendCapTest(unittest.TestCase):
    def test_stops_before_an_episode_that_could_pass_the_cap(self):
        ran = []
        done, spent, stopped = run_capped(range(10), lambda j: ran.append(j) or {"cost": 1.0}, cap=3.5)
        self.assertEqual((done, spent, stopped), (3, 3.0, True))
        self.assertEqual(ran, [0, 1, 2])

    def test_runs_everything_under_the_cap(self):
        self.assertEqual(run_capped(range(4), lambda j: {"cost": 0.5}, cap=10), (4, 2.0, False))

    def test_paid_run_needs_a_cap(self):
        from evals import run_live
        with self.assertRaises(SystemExit):
            run_live.main(["--model", "x", "--families", "bugfix", "--seeds", "1", "--yes"])


if __name__ == "__main__":
    unittest.main()
