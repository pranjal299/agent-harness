import json
import tempfile
import unittest
from pathlib import Path

from evals import ablate


class AblateTests(unittest.TestCase):
    def test_config_names_include_registered_flags(self):
        ablate._import_packages()
        from harness.config import all_flags

        names = ablate.config_names("loo")
        self.assertEqual(names[:3], ["full", "full~aa", "minimal"])
        self.assertEqual(len(names), 3 + len(all_flags()))
        from harness.config import HarnessConfig
        off = [f for f in all_flags() if not HarnessConfig.full().on(f)]
        for f in off:
            self.assertIn(f"full+{f}", names)
            self.assertNotIn(f"-{f}", names)
        self.assertIn("+edit_lint", ablate.config_names("solo"))
        self.assertEqual(ablate.config_names("full,-edit_lint"), ["full", "-edit_lint"])

    def test_run_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            ablate.run(["bugfix"], ["strong"], [0], 1, ["full", "minimal"], out, workers=1, quiet=True)
            rows = [json.loads(x) for x in (out / "episodes.jsonl").read_text().splitlines()]
            self.assertEqual({r["config"] for r in rows}, {"full", "minimal"})
            self.assertTrue(all("HARNESS BUG" not in str(r.get("error")) for r in rows))
            ablate.run(["bugfix"], ["strong"], [0], 1, ["full", "minimal"], out, workers=1, quiet=True)
            self.assertEqual(len((out / "episodes.jsonl").read_text().splitlines()), 2)  # nothing re-run

    def test_episodes_from_other_code_are_not_reused(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            ablate.run(["bugfix"], ["strong"], [0], 1, ["full"], out, workers=1, quiet=True)
            meta = json.loads((out / "run.json").read_text())
            self.assertEqual(meta["code"], ablate.code_stamp())
            (out / "run.json").write_text(json.dumps(dict(meta, code="older")))
            ablate.run(["bugfix"], ["strong"], [0], 1, ["full"], out, workers=1, quiet=True)
            self.assertEqual(len((out / "episodes.jsonl").read_text().splitlines()), 1)  # run again, not reused
            self.assertTrue((out / "episodes.older.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
