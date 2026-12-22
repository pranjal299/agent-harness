"""result_fit_structure (tools round 110): over-cap JSON results are fitted by structure, not cut by position."""
import json
import unittest

from harness.tools import shaping
from harness.tools.bench import structural_fit as bench


class FitTest(unittest.TestCase):
    def test_fit_keeps_every_field_and_valid_json(self):
        big = {"results": [{"id": i, "note": "x" * 400} for i in range(60)], "next_cursor": "c-9"}
        text, k, limit = shaping.fit(json.dumps(big), 800, 25)
        body = text.split("\n[", 1)[0]
        got = json.loads(body)
        self.assertEqual(got["next_cursor"], "c-9")
        self.assertGreaterEqual(k, 1)
        self.assertIn("more list items not shown", text)

    def test_shortens_strings_before_dropping_items(self):
        big = {"tickets": [{"id": f"t-{i}", "body": "word " * 600} for i in range(12)]}
        text, k, limit = shaping.fit(json.dumps(big), 2000, 25)
        self.assertGreaterEqual(k, 12)  # no list was cut
        self.assertTrue(limit)
        self.assertIn("t-11", text)
        self.assertIn("more characters]", text)
        self.assertIn("long text values were shortened", text)

    def test_not_json_or_cannot_fit(self):
        self.assertIsNone(shaping.fit("plain text " * 900, 500, 25))
        self.assertIsNone(shaping.fit('{"a": 1,', 500, 25))
        many_keys = {f"k{i}": i for i in range(3000)}
        self.assertIsNone(shaping.fit(json.dumps(many_keys), 200, 25))  # no list or string to shrink

    def test_bench(self):
        r = bench.run()
        self.assertEqual(r["off"]["needed_delivered"], 0)
        self.assertEqual((r["on"]["parses"], r["on"]["needed_delivered"]), (r["on"]["cases"], r["on"]["cases"]))
        self.assertEqual(r["on"]["fields_delivered"], r["on"]["fields"])
        h = bench.run(bench.HELD)
        self.assertEqual(h["on"]["parses"], h["on"]["cases"])
        self.assertGreaterEqual(h["on"]["needed_delivered"], 3)


if __name__ == "__main__":
    unittest.main()
