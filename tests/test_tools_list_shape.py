import unittest

from harness import HarnessConfig
from harness.tools.listshape import join_list, split_list
from harness.tools.strict import check
from harness.types import ToolSchema

S = {"type": "string"}


def schema(p):
    return ToolSchema("svc__do", "Do.", {"type": "object", "properties": {"x": p}, "required": ["x"]})


class ListShapeTest(unittest.TestCase):
    def test_split_only_when_every_part_is_plainly_an_item(self):
        self.assertEqual(split_list("open, pending", {"items": {"type": "string", "enum": ["open", "pending"]}}),
                         ("split", ["open", "pending"]))
        self.assertEqual(split_list("1, 2", {"items": {"type": "integer"}}), ("split", [1, 2]))
        self.assertEqual(split_list("1.5; 2", {"items": {"type": "number"}}), ("split", [1.5, 2]))
        self.assertEqual(split_list("a@x.com,b@y.org", {"items": {"type": "string", "format": "email"}})[0], "split")
        self.assertEqual(split_list("#a, #b", {"items": {"type": "string", "pattern": "^#[a-z]+$"}})[0], "split")
        self.assertEqual(split_list("Smith, John", {"items": {"type": "string", "enum": ["Smith, John"]}}),
                         ("wrap", ["Smith, John"]))
        self.assertEqual(split_list("billing", {"items": S}), ("wrap", ["billing"]))
        self.assertEqual(split_list("a, b", {"items": S})[0], "ask")
        self.assertEqual(split_list("1, x", {"items": {"type": "integer"}})[0], "ask")
        self.assertEqual(split_list("a@x.com, nope", {"items": {"type": "string", "format": "email"}})[0], "ask")

    def test_join_only_when_description_names_the_separator(self):
        self.assertEqual(join_list(["a", "b"], {"description": "Comma-separated emails"}), (True, "a,b"))
        self.assertEqual(join_list([80, 443], {"description": "space-separated ports"}), (True, "80 443"))
        self.assertEqual(join_list(["a", "b"], {"description": "one per line"}), (True, "a\nb"))
        self.assertEqual(join_list(["a", "b"], {"description": "Search query"}), (False, ""))
        self.assertEqual(join_list([{"a": 1}], {"description": "comma-separated"}), (False, ""))

    def test_through_strict_schema(self):
        cfg = HarnessConfig.full()
        args, err = check(schema({"type": "array", "items": S}), {"x": "a, b"}, cfg)
        self.assertIsNotNone(err)
        self.assertIn("JSON array", err)
        args, err = check(schema({"type": "array", "items": {"type": "integer"}}), {"x": "1, 2"}, cfg)
        self.assertEqual((args["x"], err), ([1, 2], None))
        args, err = check(schema({"type": "string", "description": "comma-separated"}), {"x": ["a", "b"]}, cfg)
        self.assertEqual((args["x"], err), ("a,b", None))
        args, err = check(schema({"type": "array", "items": S}), {"x": "a"}, cfg)
        self.assertEqual((args["x"], err), (["a"], None))

    def test_flag_off_keeps_old_behaviour(self):
        cfg = HarnessConfig.full().without("list_shape_repair")
        args, err = check(schema({"type": "array", "items": S}), {"x": "a, b"}, cfg)
        self.assertEqual((args["x"], err), (["a, b"], None))
        _, err = check(schema({"type": "string", "description": "comma-separated"}), {"x": ["a", "b"]}, cfg)
        self.assertIsNotNone(err)


if __name__ == "__main__":
    unittest.main()
