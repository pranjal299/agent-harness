"""One-variable twins (evals/twins.py). Round 28."""
import shutil
import tempfile
import unittest
from pathlib import Path

from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name
from evals.twins import TWINS, translate_acts
from evals.simmodel import Act
from evals.userstyle import style_family


class TwinTests(unittest.TestCase):
    def test_twins_resolve_and_stay_out_of_the_suite(self):
        for base, kinds in TWINS.items():
            for kind in kinds:
                cls = style_family(f"{base}@{kind}")
                self.assertIsNotNone(cls)
                self.assertNotIn(f"{base}@{kind}", FAMILIES)
                self.assertEqual(cls(3).id, FAMILIES[base](3).id)  # paired draws
        self.assertIsNone(style_family("bugfix@moved"))

    def test_moved_twin_moves_the_folder(self):
        cls = style_family("longread@moved")
        t, ws = cls(0), Path(tempfile.mkdtemp())
        try:
            t.setup(ws)
            self.assertFalse((ws / "docs").exists())
            self.assertTrue(any((ws / "documents").iterdir()))
            self.assertIn("docs/", t.prompt())  # the prompt still names the old place
        finally:
            shutil.rmtree(ws)

    def test_renamed_twin_renames_only_the_targets(self):
        t = style_family("catalog@renamed")(0)
        names = {x.name for x in t.catalog()}
        for old, new in TWINS["catalog"]["renamed"].items():
            self.assertIn(new, names)
            self.assertNotIn(old, names)
        self.assertIn("crm_merge_customer", names)

    def test_translate_acts(self):
        acts = translate_acts([Act("read_file", {"path": "docs/doc_01.md"}), Act("call_tool", {"name": "billing_send_invoice"})],
                              {"docs/": "documents/", "billing_send_invoice": "billing_deliver_invoice"})
        self.assertEqual(acts[0].args["path"], "documents/doc_01.md")
        self.assertEqual(acts[1].args["name"], "billing_deliver_invoice")

    def test_oracle_solves_each_twin_when_it_can_learn(self):
        # oracle profile, recommended: path hints and visible or searchable tools teach it the change
        for name in ("longread@moved", "catalog@renamed"):
            self.assertTrue(run_episode(style_family(name), 0, config_by_name("recommended"), "oracle")["success"], name)

    def test_moved_twin_needs_the_hint(self):
        r = run_episode(style_family("longread@moved"), 0, config_by_name("recommended-missing_path_hints"), "oracle")
        self.assertFalse(r["success"])


if __name__ == "__main__":
    unittest.main()
