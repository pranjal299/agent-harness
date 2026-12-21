"""Lead round 26: argument validation takes JSON Schema type lists ("type": ["integer", "string"],
["string", "null"]) instead of failing every call to such a tool (ws/tools round 97 found the crash)."""
import unittest

from harness.repair import validate
from harness.tools.base import ToolError
from harness.types import ToolSchema


def schema(props, required=()):
    return ToolSchema("t", "test tool", {"type": "object", "properties": props, "required": list(required)})


class TypeLists(unittest.TestCase):
    def test_union_accepts_each_member(self):
        s = schema({"id": {"type": ["integer", "string"]}})
        self.assertEqual(validate(s, {"id": 5}), {"id": 5})
        self.assertEqual(validate(s, {"id": "abc"}), {"id": "abc"})

    def test_nullable(self):
        s = schema({"note": {"type": ["string", "null"]}})
        self.assertEqual(validate(s, {"note": None}), {"note": None})
        self.assertEqual(validate(s, {"note": "x"}), {"note": "x"})

    def test_union_rejects_other_types_with_a_readable_message(self):
        s = schema({"id": {"type": ["integer", "string"]}})
        with self.assertRaises(ToolError) as cm:
            validate(s, {"id": [1]})
        self.assertIn("integer or string", str(cm.exception))

    def test_nullable_integer_still_coerces_a_digit_string(self):
        s = schema({"n": {"type": ["integer", "null"]}})
        self.assertEqual(validate(s, {"n": "7"}), {"n": 7})

    def test_single_types_unchanged(self):
        s = schema({"n": {"type": "integer"}, "b": {"type": "boolean"}, "s": {"type": "string"}})
        self.assertEqual(validate(s, {"n": "3", "b": "true", "s": "x"}), {"n": 3, "b": True, "s": "x"})
        with self.assertRaises(ToolError):
            validate(s, {"n": "three"})

    def test_bare_true_schema_and_unknown_type_pass(self):
        s = schema({"any": True, "odd": {"type": "custom"}})
        self.assertEqual(validate(s, {"any": [1], "odd": 3}), {"any": [1], "odd": 3})


if __name__ == "__main__":
    unittest.main()
