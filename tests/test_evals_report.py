import json
import tempfile
import unittest
from pathlib import Path

from evals import report


def ep(cfg, seed, success, cost=0.01, profile="mid", family="f", repeat=0, tokens=1000, steps=5):
    return {"family": family, "seed": seed, "repeat": repeat, "profile": profile, "config": cfg,
            "success": success, "cost": cost, "input_tokens": tokens, "steps": steps, "error": None}


class ReportTests(unittest.TestCase):
    def episodes(self):
        eps = []
        for s in range(30):
            eps.append(ep("full", s, True, cost=0.01))
            eps.append(ep("-helps", s, s % 3 == 0, cost=0.01))          # flag adds success
            eps.append(ep("-harms", s, True, cost=0.01))
            eps.append(ep("-inert", s, True, cost=0.01))                 # changes nothing
            eps.append(ep("-saves", s, True, cost=0.02, tokens=2000))    # flag cuts cost
            eps.append(ep("minimal", s, False))
        # -harms: full fails where -harms succeeds
        for e in eps:
            if e["config"] == "full" and e["seed"] % 3 == 1:
                pass
        return eps

    def test_verdicts(self):
        eps = self.episodes()
        # make 'harms' hurt: full fails on a third of seeds, -harms succeeds there; keep others consistent
        for e in eps:
            if e["config"] == "full" and e["seed"] % 3 == 1:
                e["success"] = False
                for o in eps:
                    if o["seed"] == e["seed"] and o["config"] in ("-helps", "-inert", "-saves"):
                        o["success"] = False
        a = report.analyze(eps)
        v = {f: x["verdict"] for f, x in a["verdicts"].items()}
        self.assertEqual(v["helps"], "KEEP")
        self.assertEqual(v["harms"], "DROP")
        self.assertEqual(v["saves"], "KEEP")
        self.assertEqual(v["inert"], "NO EVIDENCE")
        self.assertIn("not exercised", a["verdicts"]["inert"]["why"])
        self.assertEqual(report.recommended_off(a), ["harms"])

    def test_pass_hat_k_with_repeats(self):
        eps = [ep("full", s, r != 2, repeat=r) for s in range(5) for r in range(3)]
        t = report.config_table(eps)["full"]["mid"]
        self.assertEqual(t["k"], 3)
        self.assertEqual(t["pass_hat_k"], 0.0)
        self.assertAlmostEqual(t["success"], 2 / 3)

    def test_write_files(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "run").mkdir()
            (d / "run" / "episodes.jsonl").write_text("\n".join(json.dumps(e) for e in self.episodes()))
            report.write(d / "run", docs_root=d)
            self.assertIn("# Eval report", (d / "run" / "report.md").read_text())
            self.assertTrue((d / "docs" / "EVAL_REPORT.md").exists())
            self.assertIn("RECOMMENDED_OFF", (d / "docs" / "proposals" / "evals-recommended.md").read_text())


if __name__ == "__main__":
    unittest.main()
