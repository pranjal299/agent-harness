"""Round 25: the planning prompts and nudges ask for no open-ended exploration.

The prompt-wording waste audit (arXiv 2608.01347) found that wording like "consider several
approaches" raised reasoning tokens 2.4-7.4x with no gain. A scan of harness/planning on Dec 21
found none; this test keeps it that way. A corrective nudge after repeated failure ("try a
different approach") is not exploration wording and stays allowed.
"""
import ast
import pathlib
import re
import unittest

OPEN_ENDED = re.compile(
    r"\b(several|multiple|many|all possible|alternative)\s+(approaches|options|solutions|strategies|plans|ideas|hypotheses)\b"
    r"|\b(brainstorm|explore (?:the )?(?:options|alternatives|possibilities))\b"
    r"|\bconsider (?:all|every|each|several|the) (?:possible |alternative )?(?:approach|option|alternative|possibilit)"
    r"|\bthink (?:carefully|deeply|step by step|it through)\b"
    r"|\bbe (?:thorough|exhaustive)\b",
    re.I)

ROOT = pathlib.Path(__file__).resolve().parents[1] / "harness" / "planning"


def strings(path):
    """String constants that could reach a model: docstrings left out."""
    tree = ast.parse(path.read_text())
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            yield node.lineno, node.value


class PlanningWordingTest(unittest.TestCase):
    def test_no_open_ended_exploration_wording(self):
        hits = [f"{p.name}:{n}: {m.group(0)!r}" for p in sorted(ROOT.glob("*.py"))
                for n, s in strings(p) if (m := OPEN_ENDED.search(s))]
        self.assertEqual(hits, [])

    def test_pattern_catches_the_audited_wording(self):
        for bad in ("Consider several approaches before editing.", "Brainstorm ideas first.",
                    "Think step by step.", "Explore the alternatives."):
            self.assertTrue(OPEN_ENDED.search(bad), bad)
        self.assertIsNone(OPEN_ENDED.search("try a different approach"))


if __name__ == "__main__":
    unittest.main()
