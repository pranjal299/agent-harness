"""Gate map staleness notes (evals round 35)."""
import json
import tempfile
import unittest
from pathlib import Path

from evals.sensitivity import fingerprint, flip_names, staleness
from evals.suite import EXTRA_FAMILIES, FAMILIES


class MapStalenessTests(unittest.TestCase):
    def _write(self, d, **meta):
        p = Path(d) / "map.json"
        flags = {f: {"changed": {}, "touched": {}, "outcome": {}} for f in flip_names("recommended")}
        base = {"base": "recommended", "families": list(FAMILIES) + list(EXTRA_FAMILIES),
                "fingerprint": fingerprint("recommended")}
        base.update(meta)
        p.write_text(json.dumps({"meta": base, "flags": flags}))
        return p

    def test_current_map_is_clean(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(staleness(self._write(d)), [])

    def test_old_preset_flags_and_families_are_named(self):
        with tempfile.TemporaryDirectory() as d:
            fp = dict(fingerprint("recommended"), clear_keep_last="4")
            p = self._write(d, fingerprint=fp, families=list(FAMILIES))
            notes = staleness(p)
            self.assertTrue(any("clear_keep_last" in n for n in notes), notes)
            self.assertTrue(any("skillrelease" in n for n in notes), notes)

    def test_map_without_fingerprint_or_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._write(d)
            data = json.loads(p.read_text())
            del data["meta"]["fingerprint"]
            p.write_text(json.dumps(data))
            self.assertTrue(any("fingerprint" in n for n in staleness(p)))
            self.assertTrue(staleness(Path(d) / "none.json"))



class AddMissingTests(unittest.TestCase):
    def test_refuses_when_preset_changed(self):
        import evals.sensitivity as s
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "map.json"
            p.write_text(json.dumps({"meta": {"base": "recommended", "families": ["needle"],
                                              "fingerprint": {"clear_keep_last": "4"}}, "flags": {}}))
            old = s.MAP_PATH
            s.MAP_PATH = p
            try:
                self.assertEqual(s.add_missing("recommended", 1, 1, Path(d) / "out"), 2)
            finally:
                s.MAP_PATH = old


    def test_new_off_flag_is_not_a_preset_change(self):
        from evals.sensitivity import preset_diff
        now = fingerprint("recommended")
        off = [k for k, v in now.items() if k.startswith("features.") and v == "False"]
        self.assertTrue(off)
        old = {k: v for k, v in now.items() if k != off[0]}
        self.assertEqual(preset_diff(old, now), [])
        on = [k for k, v in now.items() if k.startswith("features.") and v == "True"][0]
        self.assertEqual(preset_diff({k: v for k, v in now.items() if k != on}, now), [on])  # a new flag that is on
        changed = dict(now, **{on: "False"})
        self.assertEqual(preset_diff(changed, now), [on])


if __name__ == "__main__":
    unittest.main()
