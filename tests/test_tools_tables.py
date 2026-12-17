import json
import random
import unittest

from harness.tools import tables
from harness.tools.bench import tables as bench
from harness.tools.shaping import shape


class TablesTest(unittest.TestCase):
    def test_round_trip_edge_values(self):
        rows = [{"a": "true", "b": "[x]", "c": 1.5, "d": None},
                {"a": "", "b": '"q"', "c": -3, "d": [1, {"x": 2}]},
                {"a": "é, z", "b": " pad", "c": True, "e": {}},
                {"a": "007", "b": "1e5", "c": False, "d": "null"}]
        t = tables.tabulate(rows)
        self.assertTrue(t.startswith("items[4]{"))
        self.assertEqual(tables.untabulate(t), rows)

    def test_flattens_nested_objects(self):
        rows = [{"id": i, "user": {"login": f"u{i}", "id": i * 10}} for i in range(3)]
        t = tables.tabulate(rows)
        self.assertIn("{id,user.login,user.id}", t)
        self.assertEqual(tables.untabulate(t), rows)

    def test_dict_with_lists(self):
        value = {"total": 3, "next": None, "orders": [{"id": i, "status": "paid"} for i in range(3)]}
        t = tables.tabulate(value)
        self.assertEqual(t.splitlines()[0], json.dumps({"total": 3, "next": None, "orders": tables.PLACEHOLDER}))
        self.assertEqual(tables.untabulate(t), value)

    def test_not_applied(self):
        self.assertIsNone(tables.tabulate([{"a": 1}, {"a": 2}]))           # too few rows
        self.assertIsNone(tables.tabulate([{"a": 1}, 2, {"a": 3}]))         # not all records
        self.assertIsNone(tables.tabulate([{"a.b": 1}, {"a.b": 2}, {"a.b": 3}]))  # dotted keys would be ambiguous
        self.assertIsNone(tables.tabulate({"x": 1}))

    def test_bench_payloads_are_lossless(self):
        r = random.Random(3)
        for fn in bench.SHAPES:
            value = json.loads(shape(json.dumps(fn(r)), 25)[0].split("\n[")[0])
            t = tables.tabulate(value)
            if t is not None:
                self.assertEqual(tables.untabulate(t), value, fn.__name__)

    def test_shape_uses_table_only_when_it_saves(self):
        rows = json.dumps([{"sku": f"S{i}", "price": i, "in_stock": True} for i in range(10)])
        out, changed = shape(rows, 25, tables=True)
        self.assertTrue(changed and out.startswith("items[10]{sku,price,in_stock}:"))
        self.assertEqual(shape(rows, 25)[0], json.dumps(json.loads(rows)))
        sparse = json.dumps([{f"k{i}": "v"} for i in range(5)])
        self.assertFalse(tables.is_table_text(shape(sparse, 25, tables=True)[0]))

    def test_cut_note_kept(self):
        rows = json.dumps([{"id": i, "name": f"n{i}"} for i in range(40)])
        out, _ = shape(rows, 25, tables=True)
        self.assertTrue(out.startswith("items[25]{id,name}:"))
        self.assertIn("15 more list items not shown", out)


if __name__ == "__main__":
    unittest.main()
