"""search_tools finds a tool named in another spelling (tools round 90)."""
import unittest

from harness.tools.bench import search_names as bench


class SearchNamesTest(unittest.TestCase):
    def test_spellings_rank_first(self):
        r = bench.run(seed=1)
        for k in ("exact", "dashes", "camel", "upper_spaces", "dotted", "in_sentence"):
            n, h1, _ = r[k]
            self.assertEqual(h1, n, k)
        n, h1, _ = r.get("no_namespace_unique", [0, 0, 0])
        self.assertEqual(h1, n)
