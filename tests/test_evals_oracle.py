"""Gold-solver check: with the never-failing 'oracle' profile every family must succeed, under both the full
and the minimal config. A family that fails here has a broken oracle, grader or step limit, and any
ablation result on it would be the task's fault, not the harness's."""
import unittest

import harness.agent  # noqa: F401
import harness.safety  # noqa: F401
from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name

# planmaze looks up a per-profile table by name (harness/planning/bench/tasks.py, `anchor`), so it can't
# run the extra profile yet; see docs/proposals/evals-oracle-check.md.
KNOWN_UNSUPPORTED: set[str] = set()
# Multi-session families need the harness to carry state into the next session; with nothing carried even a
# perfect model cannot know what an earlier session did (plangoal: whether the one-time baseline ran). Under
# the bare config they get the one feature that makes them solvable.
NEEDS_CARRYOVER = {"plangoal": "+budget_stop_note"}


class OracleProfileTests(unittest.TestCase):
    def test_every_family_succeeds_with_a_perfect_model(self):
        failures = []
        for cfg in ("full", "minimal"):
            for fam, cls in sorted(FAMILIES.items()):
                if fam in KNOWN_UNSUPPORTED:
                    continue
                for seed in (0, 1):
                    name = cfg + NEEDS_CARRYOVER.get(fam, "") if cfg == "minimal" else getattr(cls, "gold_config", cfg)
                    r = run_episode(cls, seed, config_by_name(name), "oracle")
                    if not r["success"]:
                        failures.append((cfg, fam, seed, r["error"]))
        self.assertEqual(failures, [])


if __name__ == "__main__":
    unittest.main()
