import itertools
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import xref as x
from harness.types import ToolCall

UTIL = '''\
import functools

LIMIT = 3


def parse_config(path, strict=False, *, encoding="utf-8"):
    return path


def render(page):
    return page


@functools.lru_cache(maxsize=None)
def cached(key, default=None):
    return key


def wrapped(f):
    return f


@wrapped
def decorated(a):
    return a
'''

APP = '''\
from pkg import util
from pkg.util import parse_config, render


def main(p):
    cfg = parse_config(p, strict=True)
    return render(cfg), util.LIMIT
'''

_ids = itertools.count()


def mkrepo(ws: Path) -> None:
    (ws / "pkg").mkdir()
    (ws / "pkg" / "__init__.py").write_text("")
    (ws / "pkg" / "util.py").write_text(UTIL)
    (ws / "pkg" / "sub").mkdir()
    (ws / "pkg" / "sub" / "__init__.py").write_text("")
    (ws / "pkg" / "sub" / "leaf.py").write_text("def leaf(n):\n    return n\n")
    (ws / "app.py").write_text(APP)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        mkrepo(self.ws)
        self.repo = x.Repo(self.ws)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def new(self, text, rel="app.py", old=APP):
        return [m for m, _ in x.introduced(self.repo, rel, old, text)]

    def test_clean_file_has_nothing(self):
        self.assertEqual(self.new(APP), [])

    def test_hallucinated_import_with_hint(self):
        msgs = self.new(APP.replace("parse_config", "parse_conifg"))
        self.assertEqual(len(msgs), 1)
        self.assertIn("pkg.util, which has no `parse_conifg`", msgs[0])
        self.assertIn("did you mean `parse_config`", msgs[0])

    def test_module_attribute_typo(self):
        msgs = self.new(APP.replace("util.LIMIT", "util.LIMT"))
        self.assertEqual(len(msgs), 1)
        self.assertIn("pkg.util has no `LIMT`", msgs[0])

    def test_call_argument_problems(self):
        self.assertIn("takes 1 positional argument but the call gives 2",
                      self.new(APP.replace("render(cfg)", "render(cfg, 2)"))[0])
        self.assertIn("has no parameter `strct`", self.new(APP.replace("strict=True", "strct=True"))[0])
        self.assertIn("needs `path`", self.new(APP.replace("parse_config(p, strict=True)", "parse_config(strict=True)"))[0])
        self.assertIn("both by position and by keyword",
                      self.new(APP.replace("parse_config(p, strict=True)", "parse_config(p, path=p)"))[0])

    def test_keyword_only_and_module_call(self):
        self.assertEqual(self.new(APP.replace("strict=True", "strict=True, encoding='x'")), [])
        msgs = self.new(APP.replace("return render(cfg)", "return util.render(cfg, 1)"))
        self.assertTrue(any("`util.render(...)`" in m for m in msgs), msgs)

    def test_quiet_where_unknowable(self):
        # splats, decorated defs, rebound names
        self.assertEqual(self.new(APP.replace("render(cfg)", "render(*[cfg, 1])")), [])
        self.assertEqual(self.new(APP + "\nfrom pkg.util import decorated\nv = decorated(1, 2, 3)\n"), [])
        self.assertEqual(self.new(APP + "\nrender = print\nw = render(1, 2)\n"), [])

    def test_lru_cache_still_checked(self):
        msgs = self.new(APP + "\nfrom pkg.util import cached\nv = cached()\n")
        self.assertTrue(any("needs `key`" in m for m in msgs), msgs)

    def test_submodules_and_relative_imports(self):
        src = "from pkg import sub\nfrom pkg.sub import leaf\nfrom .util import render\n" \
              "a = sub.leaf.leaf(1)\nb = leaf.leaf(2)\nc = render(3)\n"
        (self.ws / "pkg" / "user.py").write_text("")
        self.assertEqual(self.new(src, rel="pkg/user.py", old=None), [])
        self.assertIn("pkg.util, which has no `rendr`", self.new(src.replace("import render", "import rendr"),
                                                                rel="pkg/user.py", old=None)[0])

    def test_star_import_and_getattr_modules_are_open(self):
        (self.ws / "pkg" / "star.py").write_text("from os.path import *\n")
        (self.ws / "pkg" / "lazy.py").write_text("def __getattr__(n):\n    return n\n")
        self.assertEqual(self.new("from pkg.star import anything\nfrom pkg.lazy import whatever\n", old=None), [])

    def test_only_problems_the_edit_introduced(self):
        old = APP + "\nfrom pkg.util import missing_a\n"
        self.assertEqual(self.new(old + "\nz = 1\n", old=old), [])
        self.assertEqual(len(self.new(old + "\nfrom pkg.util import missing_b\n", old=old)), 1)

    def test_outside_imports_ignored(self):
        self.assertEqual(self.new("import json\nfrom os import nothing_here\njson.nope()\n", old=None), [])

    def test_broken_callers_after_signature_change(self):
        new_util = UTIL.replace("def render(page):", "def render(page, theme):")
        changed = x.changed_sigs(UTIL, new_util)
        self.assertEqual(set(changed), {"render"})
        (self.ws / "pkg" / "util.py").write_text(new_util)
        got = x.broken_callers(x.Repo(self.ws), "pkg/util.py", changed)
        self.assertEqual(len(got), 1)
        self.assertIn("app.py:7 calls `render`, which now needs `theme`", got[0])
        # a default keeps every caller working
        fine = UTIL.replace("def render(page):", "def render(page, theme=None):")
        self.assertEqual(x.broken_callers(x.Repo(self.ws), "pkg/util.py", x.changed_sigs(UTIL, fine)), [])


class MiddlewareTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        mkrepo(self.ws)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, cfg=None):
        cfg = replace(cfg or HarnessConfig.full(), stale_edit_check=False)
        return Agent(ScriptedModel([]), self.ws, cfg)

    def run_call(self, a, name, **args):
        _, out, err = a._execute_call(ToolCall(id=f"x{next(_ids)}", name=name, args=args))
        return out, err

    def test_note_after_edit_and_edit_kept(self):
        a = self.agent()
        out, err = self.run_call(a, "edit_file", path="app.py", old_string="render(cfg)", new_string="render(cfg, 2)")
        self.assertFalse(err)
        self.assertIn(x.MARK, out)
        self.assertIn("takes 1 positional argument", out)
        self.assertIn("render(cfg, 2)", (self.ws / "app.py").read_text())
        self.assertEqual(a.stats["edit_xref_notes"], 1)

    def test_signature_change_names_callers(self):
        a = self.agent()
        out, _ = self.run_call(a, "edit_file", path="pkg/util.py", old_string="def render(page):",
                               new_string="def render(page, theme):")
        self.assertIn("app.py:7 calls `render`, which now needs `theme`", out)

    def test_clean_edit_silent(self):
        a = self.agent()
        out, _ = self.run_call(a, "edit_file", path="app.py", old_string="strict=True", new_string="strict=False")
        self.assertNotIn(x.MARK, out)
        self.assertEqual(a.stats["edit_xref_runs"], 1)

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without("edit_xref"))
        out, _ = self.run_call(a, "edit_file", path="app.py", old_string="render(cfg)", new_string="render(cfg, 2)")
        self.assertNotIn(x.MARK, out)


if __name__ == "__main__":
    unittest.main()
