"""schema_from_prose (tools round 114): closed lists and ranges stated only in descriptions become schema checks."""
import unittest

from harness.tools import prose
from harness.tools.bench import prose_constraints as bench


class DeriveTest(unittest.TestCase):
    def schema(self, typ, desc, **extra):
        return {"type": "object", "properties": {"p": {"type": typ, "description": desc, **extra}}}

    def test_enum_and_bounds(self):
        new, added = prose.derive(self.schema("string", "One of: open, closed."))
        self.assertEqual(new["properties"]["p"]["enum"], ["open", "closed"])
        self.assertTrue(new["properties"]["p"]["x-from-description"])
        self.assertEqual(len(added), 1)
        new, _ = prose.derive(self.schema("integer", "Page size, between 1 and 100."))
        self.assertEqual((new["properties"]["p"]["minimum"], new["properties"]["p"]["maximum"]), (1, 100))

    def test_leaves_alone(self):
        for typ, desc, extra in (("string", "e.g. open, closed", {}), ("string", "One of: a, b.", {"enum": ["x"]}),
                                 ("integer", "at most 5", {"maximum": 9}), ("boolean", "One of: true, false", {})):
            s = self.schema(typ, desc, **extra)
            new, added = prose.derive(s)
            self.assertEqual(added, [], desc)
            self.assertEqual(new, s)
        orig = self.schema("string", "One of: open, closed.")
        prose.derive(orig)
        self.assertNotIn("enum", orig["properties"]["p"])  # the input is not changed

    def test_bench(self):
        for corpus in (bench.CORPUS, bench.HELD):
            r = bench.score(corpus)
            self.assertEqual(r["wrong"], [])
            self.assertEqual(r["exact"], r["cases"])
        s = bench.run_silent()
        self.assertEqual(s["off"]["silent_empty"], s["off"]["wrong_values"])
        self.assertEqual((s["on"]["silent_empty"], s["on"]["right_refused"]), (0, 0))
        self.assertEqual(s["on"]["honest_error"], s["on"]["wrong_values"])


if __name__ == "__main__":
    unittest.main()
