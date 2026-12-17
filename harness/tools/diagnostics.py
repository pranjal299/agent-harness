"""Post-edit diagnostics: say what a Python edit just broke, before the model runs anything.

Idea (tools round 55): IDE agents feed language-server diagnostics back after each edit,
ranked, deduped and capped (openJiuwen; Copilot and Cursor do the same). The edit lint
(edit_lint) already refuses edits that do not parse. What it misses is the next most common
slip: an edit that parses but names something that is not there. A typo in a variable
(`reuslt`), a helper renamed in its definition but not at its call sites, or a removed import.
Each costs a test run (or a whole failing episode with a model that never runs the code)
before the model sees a NameError.

This middleware runs a stdlib, flow-insensitive scope check after edit_file, write_file and
apply_patch succeed on a .py file:

  * undefined names: a load of a name bound nowhere in its own scope, the enclosing function
    scopes, the module or builtins. A name bound anywhere in a scope counts as bound
    everywhere in it, so the check never fires on order of assignment, only on names that do
    not exist at all. Annotations are checked only where Python runs them at definition time
    (before 3.14 and without `from __future__ import annotations`; never in function bodies).
    A file with a star import, exec() or globals() calls, bare locals()/vars(), or a module
    __getattr__ is skipped whole, since names can arrive from where the check cannot see.
  * only what the edit introduced: names whose undefined-load count went up compared with the
    file before the edit, so old warts in a file are never reported.
  * removed top-level names that other files still import or use (opt-in scan of the
    workspace, capped by file count), since renaming a function breaks its importers.

The note is appended to the tool's result, deduped by name, capped per file, with a "did you
mean" from the names the file does bind. Nothing is refused: the edit stays applied.

Extras: edit_diagnostics.max_items (5), edit_diagnostics.importers (True),
edit_diagnostics.max_files (2000) for the importer scan.
Measured by harness/tools/bench/edit_diagnostics.py.
"""
from __future__ import annotations

import ast
import builtins
import difflib
import os
import sys
import threading
from collections import Counter
from pathlib import Path
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("edit_diagnostics", "After a Python edit (edit_file, write_file, apply_patch) report names the "
                     "edit left undefined (typos, renamed helpers, dropped imports) and removed top-level names other "
                     "files still use; only problems the edit introduced, deduped and capped", area="tools")

EDIT_TOOLS = ("edit_file", "write_file", "apply_patch")
MARK = "[diagnostics]"
_IMPLICIT = {"__file__", "__name__", "__doc__", "__builtins__", "__spec__", "__loader__", "__package__",
             "__path__", "__annotations__", "__cached__", "__dict__", "__debug__"}
_CLASS_IMPLICIT = {"__qualname__", "__module__", "__class__"}
_BUILTINS = set(dir(builtins)) | _IMPLICIT
_DYNAMIC_CALLS = {"exec", "globals"}  # can create module names the check cannot see
_BARE_DYNAMIC = {"locals", "vars"}
SKIP_DIRS = {".git", "__pycache__", ".harness", "node_modules", ".venv", "venv", ".tox"}


class _Scope:
    __slots__ = ("kind", "parent", "bound", "uses", "globals")

    def __init__(self, kind: str, parent: "_Scope | None") -> None:
        self.kind, self.parent = kind, parent
        self.bound: set[str] = set()
        self.uses: list[tuple[str, int]] = []
        self.globals: set[str] = set()


class _Unsupported(Exception):
    """The file pulls names in dynamically; the check would guess."""


class _Walker(ast.NodeVisitor):
    def __init__(self, eval_annotations: bool = False) -> None:
        self.eval_annotations = eval_annotations
        self.module = _Scope("module", None)
        self.scope = self.module
        self.scopes = [self.module]

    # -- scope helpers
    def _push(self, kind: str) -> _Scope:
        s = _Scope(kind, self.scope)
        self.scopes.append(s)
        self.scope = s
        return s

    def _pop(self, prev: _Scope) -> None:
        self.scope = prev

    def _bind(self, name: str, scope: _Scope | None = None) -> None:
        s = scope or self.scope
        if name in s.globals:
            self.module.bound.add(name)
        else:
            s.bound.add(name)

    def _visit_list(self, nodes) -> None:
        for n in nodes or ():
            if n is not None:
                self.visit(n)

    def _args_defaults(self, args: ast.arguments) -> None:
        self._visit_list(args.defaults)
        self._visit_list([d for d in args.kw_defaults if d is not None])

    def _bind_args(self, args: ast.arguments) -> None:
        for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]:
            self._bind(a.arg)
        if args.vararg:
            self._bind(args.vararg.arg)
        if args.kwarg:
            self._bind(args.kwarg.arg)

    def _type_params(self, node) -> None:
        for tp in getattr(node, "type_params", None) or ():
            self._bind(tp.name)

    # -- definitions
    def _annotations(self, args: ast.arguments, returns) -> None:
        if not self.eval_annotations:
            return
        for a in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]:
            if a is not None and a.annotation is not None:
                self.visit(a.annotation)
        if returns is not None:
            self.visit(returns)

    def visit_FunctionDef(self, node) -> None:
        self._visit_list(node.decorator_list)
        self._args_defaults(node.args)
        if not getattr(node, "type_params", None):  # PEP 695 annotations see the type params; skip them
            self._annotations(node.args, node.returns)
        self._bind(node.name)
        prev = self.scope
        s = self._push("function")
        self._type_params(node)
        self._bind_args(node.args)
        if prev.kind == "class":
            s.bound.add("__class__")
        self._visit_list(node.body)
        self._pop(prev)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node) -> None:
        self._args_defaults(node.args)
        prev = self.scope
        self._push("function")
        self._bind_args(node.args)
        self.visit(node.body)
        self._pop(prev)

    def visit_ClassDef(self, node) -> None:
        self._visit_list(node.decorator_list)
        self._visit_list(node.bases)
        self._visit_list([k.value for k in node.keywords])
        self._bind(node.name)
        prev = self.scope
        s = self._push("class")
        s.bound |= _CLASS_IMPLICIT
        self._type_params(node)
        self._visit_list(node.body)
        self._pop(prev)

    def _comprehension(self, node, elts) -> None:
        gens = node.generators
        if gens:
            self.visit(gens[0].iter)  # evaluated in the enclosing scope
        prev = self.scope
        self._push("comprehension")
        for i, g in enumerate(gens):
            self.visit(g.target)
            if i:
                self.visit(g.iter)
            self._visit_list(g.ifs)
        self._visit_list(elts)
        self._pop(prev)

    def visit_ListComp(self, node) -> None:
        self._comprehension(node, [node.elt])

    visit_SetComp = visit_GeneratorExp = visit_ListComp

    def visit_DictComp(self, node) -> None:
        self._comprehension(node, [node.key, node.value])

    # -- bindings
    def visit_Global(self, node) -> None:
        self.scope.globals |= set(node.names)
        self.module.bound |= set(node.names)

    def visit_Nonlocal(self, node) -> None:
        self.scope.bound |= set(node.names)

    def visit_Import(self, node) -> None:
        for a in node.names:
            self._bind(a.asname or a.name.split(".")[0])

    def visit_ImportFrom(self, node) -> None:
        for a in node.names:
            if a.name == "*":
                raise _Unsupported("star import")
            self._bind(a.asname or a.name)

    def visit_ExceptHandler(self, node) -> None:
        if node.type is not None:
            self.visit(node.type)
        if node.name:
            self._bind(node.name)
        self._visit_list(node.body)

    def visit_NamedExpr(self, node) -> None:
        self.visit(node.value)
        s = self.scope
        while s.kind == "comprehension" and s.parent is not None:
            s = s.parent
        self._bind(node.target.id, s)

    def visit_MatchAs(self, node) -> None:
        if node.pattern is not None:
            self.visit(node.pattern)
        if node.name:
            self._bind(node.name)

    def visit_MatchStar(self, node) -> None:
        if node.name:
            self._bind(node.name)

    def visit_MatchMapping(self, node) -> None:
        self._visit_list(node.keys)
        self._visit_list(node.patterns)
        if node.rest:
            self._bind(node.rest)

    def visit_TypeAlias(self, node) -> None:
        self.visit(node.name)  # binds the alias; its value is lazily evaluated, skip it

    # -- annotations are checked only where they run at definition time: before Python 3.14
    # (PEP 649) and without `from __future__ import annotations`; never inside function bodies
    def visit_AnnAssign(self, node) -> None:
        if node.value is not None:
            self.visit(node.value)
        if self.eval_annotations and self.scope.kind in ("module", "class"):
            self.visit(node.annotation)  # module and class annotations run at import time
        self.visit(node.target)

    def visit_arg(self, node) -> None:
        return None

    # -- names
    def visit_Name(self, node) -> None:
        if isinstance(node.ctx, ast.Load):
            self.scope.uses.append((node.id, node.lineno))
        else:
            self._bind(node.id)

    def visit_Call(self, node) -> None:
        f = node.func
        if isinstance(f, ast.Name) and (f.id in _DYNAMIC_CALLS or (f.id in _BARE_DYNAMIC and not node.args)):
            raise _Unsupported(f.id)
        self.generic_visit(node)


def _visible(scope: _Scope, name: str) -> bool:
    """Python's lookup: own scope, then enclosing scopes except class bodies, then builtins."""
    s, first = scope, True
    while s is not None:
        if name in s.bound and (first or s.kind != "class"):
            return True
        first = False
        s = s.parent
    return name in _BUILTINS


def analyze(text: str) -> dict[str, Any] | None:
    """Undefined-name loads and top-level names of one Python source, or None when the file
    does not parse or pulls names in dynamically."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    lazy = sys.version_info >= (3, 14) or any(
        isinstance(n, ast.ImportFrom) and n.module == "__future__" and any(a.name == "annotations" for a in n.names)
        for n in tree.body)
    w = _Walker(eval_annotations=not lazy)
    try:
        w.visit(tree)
    except (_Unsupported, RecursionError):
        return None
    if "__getattr__" in w.module.bound:
        return None
    undefined: dict[str, list[int]] = {}
    bound: set[str] = set()
    for s in w.scopes:
        bound |= s.bound
        for name, line in s.uses:
            if not _visible(s, name):
                undefined.setdefault(name, []).append(line)
    return {"undefined": undefined, "top": set(w.module.bound), "bound": bound}


def introduced(old: str | None, new: str) -> dict[str, Any] | None:
    """What the edit introduced: undefined names whose load count rose, and top-level names it
    removed. None when the new text cannot be checked."""
    after = analyze(new)
    if after is None:
        return None
    before = analyze(old) if old is not None else {"undefined": {}, "top": set(), "bound": set()}
    if before is None:  # old file was unparseable or dynamic: report everything undefined now
        before = {"undefined": {}, "top": set(), "bound": set()}
    was = Counter({k: len(v) for k, v in before["undefined"].items()})
    items = []
    for name, lines in after["undefined"].items():
        if len(lines) > was.get(name, 0):
            was_defined = name in before["bound"] and name not in after["bound"]
            items.append({"name": name, "lines": sorted(lines), "was_defined": was_defined,
                          "suggest": suggest(name, after["bound"] | before["bound"])})
    items.sort(key=lambda i: i["lines"][0])
    removed = sorted(n for n in before["top"] - after["top"] if not n.startswith("__"))
    return {"undefined": items, "removed": removed}


def _one_edit(a: str, b: str) -> bool:
    """True when b is one insertion, deletion, substitution or adjacent swap away from a."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(short) and short[i] == long_[i]:
        i += 1
    return short[i:] == long_[i + 1:]


def suggest(name: str, candidates: set[str], local: set[str] | None = None) -> str | None:
    """A typo's likely target: a name one edit away (the file's own names before builtins),
    else difflib's closest at 0.8. Short names need the one-edit rule; difflib misses them."""
    local = candidates if local is None else local
    pool = [c for c in candidates | (_BUILTINS - _IMPLICIT) if c != name and not c.startswith("__")]
    near = [c for c in pool if _one_edit(name, c)]
    if near and len(name) >= 3:
        near.sort(key=lambda c: (c not in local, c.lower() != name.lower() and len(c) != len(name),
                                 -difflib.SequenceMatcher(None, name, c).ratio(), c))
        return near[0]
    m = difflib.get_close_matches(name, pool, n=1, cutoff=0.8)
    return m[0] if m else None


def _module_names(root: Path, path: Path) -> set[str]:
    rel = path.relative_to(root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    names = {".".join(parts[i:]) for i in range(len(parts))} if parts else set()
    return {n for n in names if n}


def _from_target(root: Path, importer: Path, node: ast.ImportFrom) -> str:
    """Dotted module an ImportFrom names, relative imports resolved against the importer."""
    if not node.level:
        return node.module or ""
    base = importer.parent
    for _ in range(node.level - 1):
        base = base.parent
    try:
        parts = list(base.relative_to(root).parts)
    except ValueError:
        return node.module or ""
    if node.module:
        parts += node.module.split(".")
    return ".".join(parts)


def importers(root: Path, path: Path, removed: list[str], max_files: int = 2000) -> dict[str, list[str]]:
    """Other .py files that import `removed` names from the edited module or use them as
    module.attr. Name match is by word, gated on the file mentioning the module."""
    if not removed:
        return {}
    mods = _module_names(root, path)
    if not mods:
        return {}
    stem = path.stem if path.stem != "__init__" else path.parent.name
    want = set(removed)
    found: dict[str, list[str]] = {}
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fn in sorted(filenames):
            if not fn.endswith(".py"):
                continue
            p = Path(dirpath) / fn
            if p == path:
                continue
            seen += 1
            if seen > max_files:
                return found
            try:
                text = p.read_text(errors="replace")
            except OSError:
                continue
            if stem not in text:
                continue
            try:
                tree = ast.parse(text)
            except (SyntaxError, ValueError):
                continue
            aliases: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    target = _from_target(root, p, node)
                    if target in mods:
                        for a in node.names:
                            if a.name in want:
                                found.setdefault(a.name, []).append(f"{p.relative_to(root)}:{node.lineno}")
                    for a in node.names:  # from pkg import mod  ->  mod.name
                        sub = f"{target}.{a.name}" if target else a.name
                        if sub in mods:
                            aliases.add(a.asname or a.name)
                elif isinstance(node, ast.Import):
                    for a in node.names:
                        if a.name in mods:
                            aliases.add(a.asname or a.name)
            if aliases:
                for node in ast.walk(tree):
                    if isinstance(node, ast.Attribute) and node.attr in want and \
                            ast.unparse(node.value) in aliases:
                        found.setdefault(node.attr, []).append(f"{p.relative_to(root)}:{node.lineno}")
    return found


def _lines(lines: list[int]) -> str:
    uniq = sorted(set(lines))
    shown = ", ".join(map(str, uniq[:3]))
    more = f" and {len(uniq) - 3} more" if len(uniq) > 3 else ""
    return f"line{'s' if len(uniq) > 1 else ''} {shown}{more}"


def render(rel: str, found: dict[str, Any], users: dict[str, list[str]], max_items: int = 5) -> str:
    out = []
    for it in found["undefined"]:
        if it["was_defined"]:
            s = f"- `{it['name']}` is still used ({_lines(it['lines'])}) but this edit removed its definition."
        else:
            s = f"- `{it['name']}` is not defined ({_lines(it['lines'])})."
        if it["suggest"]:
            s += f" Did you mean `{it['suggest']}`?"
        out.append(s)
    for name in found["removed"]:
        where = users.get(name)
        if where:
            shown = ", ".join(where[:3]) + (f" and {len(where) - 3} more" if len(where) > 3 else "")
            out.append(f"- `{name}` was removed here but other files still use it: {shown}.")
    if not out:
        return ""
    extra = f"\n- ({len(out) - max_items} more not shown)" if len(out) > max_items else ""
    return (f"\n{MARK} The edit was applied, but {rel} may now fail at run time:\n"
            + "\n".join(out[:max_items]) + extra)


@register(FLAG)
class EditDiagnostics(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.before: dict[str, tuple[Path, str | None]] = {}
        self.lock = threading.Lock()

    def _path(self, agent, call) -> Path | None:
        if call.name not in EDIT_TOOLS:
            return None
        raw = (call.args or {}).get("path") if isinstance(call.args, dict) else None
        if not isinstance(raw, str) or not raw.endswith(".py"):
            return None
        try:
            return agent.ctx.resolve(raw)
        except Exception:
            return None

    def before_tool(self, agent, call):
        p = self._path(agent, call)
        if p is not None:
            try:
                old = p.read_text(errors="replace") if p.is_file() else None
            except OSError:
                old = None
            with self.lock:
                self.before[call.id] = (p, old)
        return None

    def after_tool(self, agent, call, out, is_error):
        with self.lock:
            entry = self.before.pop(call.id, None)
        if entry is None or is_error:
            return None
        p, old = entry
        try:
            new = p.read_text(errors="replace")
        except OSError:
            return None
        if new == old:
            return None
        self._bump(agent, "edit_diag_runs")
        found = introduced(old, new)
        if found is None:
            self._bump(agent, "edit_diag_skipped")
            return None
        extra = agent.config.extra
        users: dict[str, list[str]] = {}
        if found["removed"] and extra.get("edit_diagnostics.importers", True):
            try:
                users = importers(agent.ctx.workspace.resolve(), p.resolve(), found["removed"],
                                  int(extra.get("edit_diagnostics.max_files", 2000)))
            except (OSError, ValueError):
                users = {}
        try:
            rel = str(p.resolve().relative_to(agent.ctx.workspace.resolve()))
        except ValueError:
            rel = p.name
        note = render(rel, found, users, int(extra.get("edit_diagnostics.max_items", 5)))
        if not note:
            return None
        self._bump(agent, "edit_diag_notes")
        self._bump(agent, "edit_diag_items", note.count("\n- "))
        return (out or "") + note

    @staticmethod
    def _bump(agent, key: str, n: int = 1) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + n
