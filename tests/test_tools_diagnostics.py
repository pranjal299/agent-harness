import shutil
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import diagnostics as d
from harness.types import ToolCall

SRC = '''\
import os


def total(xs):
    result = 0
    for x in xs:
        result += x
    return result


def main():
    return total([1, 2]), os.sep
'''


class AnalyzeTest(unittest.TestCase):
    def undefined(self, src):
        r = d.analyze(src)
        return None if r is None else set(r["undefined"])

    def test_clean_file(self):
        self.assertEqual(self.undefined(SRC), set())

    def test_typo_with_suggestion(self):
        found = d.introduced(SRC, SRC.replace("return result", "return reuslt"))
        self.assertEqual([i["name"] for i in found["undefined"]], ["reuslt"])
        self.assertEqual(found["undefined"][0]["suggest"], "result")
        self.assertFalse(found["undefined"][0]["was_defined"])

    def test_short_name_suggestion(self):
        src = "class A:\n    def f(self):\n        return self.x\n"
        found = d.introduced(src, src.replace("return self", "return sefl"))
        self.assertEqual(found["undefined"][0]["suggest"], "self")

    def test_class_scope_not_seen_from_methods(self):
        self.assertEqual(self.undefined("class C:\n    k = 1\n    def f(self):\n        return k\n"), {"k"})

    def test_class_scope_seen_by_body_decorators_and_first_iter(self):
        src = ("class C:\n    k = [1]\n    j = [i for i in k]\n    @property\n    def p(self):\n        return 1\n"
               "    @p.setter\n    def p(self, v):\n        pass\n")
        self.assertEqual(self.undefined(src), set())

    def test_walrus_match_global_nonlocal_except(self):
        src = ("def f(p):\n    if (n := 3):\n        pass\n    ys = [z for y in range(3) if (z := y)]\n"
               "    match p:\n        case {'a': a, **rest}:\n            print(a, rest)\n"
               "        case [h, *tl] as whole:\n            print(h, tl, whole)\n    return n, z, ys\n"
               "def g():\n    global G\n    G = 1\n    def inner():\n        nonlocal_v = 1\n        return nonlocal_v\n"
               "    return inner\n"
               "try:\n    pass\nexcept ValueError as e:\n    print(e, G, __file__, __name__)\n")
        self.assertEqual(self.undefined(src), set())

    def test_dynamic_files_skipped(self):
        self.assertIsNone(d.analyze("from os import *\nfoo\n"))
        self.assertIsNone(d.analyze("exec('x = 1')\nprint(x)\n"))
        self.assertIsNone(d.analyze("def __getattr__(n):\n    return 1\nfoo\n"))
        self.assertIsNone(d.analyze("def f(:\n"))
        self.assertIsNotNone(d.analyze("print(vars(object()))\n"))

    def test_annotations(self):
        lazy = "from __future__ import annotations\ndef f(a: Foo) -> Bar:\n    x: Baz = 1\n    return x\n"
        self.assertEqual(self.undefined(lazy), set())
        eager = "def f(a: Foo) -> Bar:\n    x: Baz = 1\n    return x\n"
        expect = set() if sys.version_info >= (3, 14) else {"Foo", "Bar"}  # Baz is in a body: never run
        self.assertEqual(self.undefined(eager), expect)
        self.assertEqual(self.undefined("def f(a: 'Foo'):\n    pass\n"), set())


class IntroducedTest(unittest.TestCase):
    def test_old_warts_not_reported(self):
        old = SRC + "\nprint(legacy_name)\n"
        self.assertEqual(d.introduced(old, old.replace("# none", ""))["undefined"], [])
        new = old.replace("return result", "return reuslt")
        self.assertEqual([i["name"] for i in d.introduced(old, new)["undefined"]], ["reuslt"])

    def test_more_uses_of_an_old_wart_are_new(self):
        old = "print(missing)\n"
        found = d.introduced(old, old + "print(missing)\n")
        self.assertEqual(found["undefined"][0]["name"], "missing")

    def test_renamed_definition(self):
        found = d.introduced(SRC, SRC.replace("def total(", "def total_sum("))
        self.assertEqual(found["undefined"][0]["name"], "total")
        self.assertTrue(found["undefined"][0]["was_defined"])
        self.assertEqual(found["removed"], ["total"])
        note = d.render("m.py", found, {})
        self.assertIn("`total` is still used (line 12) but this edit removed its definition", note)

    def test_new_file(self):
        found = d.introduced(None, "print(nme)\nname = 1\n")
        self.assertEqual(found["undefined"][0]["suggest"], "name")

    def test_render_caps_and_dedupes(self):
        new = SRC + "".join(f"\nprint(undef_{i}, undef_{i})" for i in range(8))
        note = d.render("m.py", d.introduced(SRC, new), {}, max_items=5)
        self.assertEqual(note.count("\n- `"), 5)
        self.assertIn("(3 more not shown)", note)
        self.assertEqual(note.count("`undef_0`"), 1)

    def test_one_edit(self):
        self.assertTrue(d._one_edit("result", "reuslt"))
        self.assertTrue(d._one_edit("name", "nme"))
        self.assertTrue(d._one_edit("name", "names"))
        self.assertTrue(d._one_edit("name", "nami"))
        self.assertFalse(d._one_edit("name", "mean"))


class ImportersTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "pkg").mkdir()
        (self.ws / "pkg" / "__init__.py").write_text("")
        (self.ws / "pkg" / "mod.py").write_text("def f():\n    return 1\n")
        (self.ws / "a.py").write_text("from pkg.mod import f\nf()\n")
        (self.ws / "b.py").write_text("import pkg.mod as m\nm.f()\n")
        (self.ws / "pkg" / "c.py").write_text("from .mod import f\nfrom . import mod\nmod.f()\n")
        (self.ws / "other").mkdir()
        (self.ws / "other" / "mod.py").write_text("def f():\n    return 2\n")
        (self.ws / "d.py").write_text("from other.mod import f\nf()\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_finds_importers_not_namesakes(self):
        users = d.importers(self.ws, self.ws / "pkg" / "mod.py", ["f"])
        self.assertEqual(sorted(users["f"]), sorted(["a.py:1", "b.py:2", "pkg/c.py:1", "pkg/c.py:3"]))

    def test_max_files(self):
        self.assertEqual(d.importers(self.ws, self.ws / "pkg" / "mod.py", ["f"], max_files=0), {})


class MiddlewareTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "app.py").write_text(SRC)
        (self.ws / "cli.py").write_text("from app import total\nprint(total([3]))\n")
        (self.ws / "notes.txt").write_text("hello\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, cfg=None):
        cfg = cfg or HarnessConfig.full()
        cfg = replace(cfg, stale_edit_check=False)
        return Agent(ScriptedModel([]), self.ws, cfg)

    def run_call(self, a, name, **args):
        out = a._execute_call(ToolCall(id=f"c{len(a.stats)}{name}", name=name, args=args))
        return out if isinstance(out, str) else getattr(out, "content", str(out))

    def test_typo_edit_gets_note(self):
        a = self.agent()
        out = self.run_call(a, "edit_file", path="app.py", old_string="    return result\n",
                            new_string="    return reuslt\n")
        self.assertIn(d.MARK, out)
        self.assertIn("`reuslt` is not defined (line 8). Did you mean `result`?", out)
        self.assertIn("reuslt", (self.ws / "app.py").read_text())  # the edit stays applied
        self.assertEqual(a.stats.get("edit_diag_notes"), 1)

    def test_clean_edit_no_note(self):
        a = self.agent()
        out = self.run_call(a, "edit_file", path="app.py", old_string="    result = 0\n", new_string="    result = 10\n")
        self.assertNotIn(d.MARK, out)
        self.assertEqual(a.stats.get("edit_diag_runs"), 1)

    def test_rename_reports_importers(self):
        a = self.agent()
        out = self.run_call(a, "edit_file", path="app.py", old_string="def total(xs):", new_string="def total_sum(xs):")
        self.assertIn("`total` is still used (line 12)", out)
        self.assertIn("`total` was removed here but other files still use it: cli.py:1.", out)

    def test_importer_scan_off(self):
        cfg = HarnessConfig.full()
        cfg = replace(cfg, extra={**cfg.extra, "edit_diagnostics.importers": False})
        a = self.agent(cfg)
        out = self.run_call(a, "edit_file", path="app.py", old_string="def total(xs):", new_string="def total_sum(xs):")
        self.assertNotIn("other files still use it", out)

    def test_write_file_new(self):
        a = self.agent()
        out = self.run_call(a, "write_file", path="new.py", content="value = 1\nprint(valeu)\n")
        self.assertIn("Did you mean `value`?", out)

    def test_failed_edit_and_non_python_quiet(self):
        a = self.agent()
        out = self.run_call(a, "edit_file", path="app.py", old_string="not there", new_string="x")
        self.assertNotIn(d.MARK, out)
        out = self.run_call(a, "edit_file", path="notes.txt", old_string="hello", new_string="helo")
        self.assertNotIn(d.MARK, out)
        self.assertIsNone(a.stats.get("edit_diag_runs"))

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without("edit_diagnostics"))
        out = self.run_call(a, "edit_file", path="app.py", old_string="    return result\n",
                            new_string="    return reuslt\n")
        self.assertNotIn(d.MARK, out)


if __name__ == "__main__":
    unittest.main()
