"""Cross-file checks after a Python edit (flag edit_xref, tools round 64).

edit_diagnostics catches names an edit leaves undefined inside one file. It misses the facts an edit takes
from other files: the name it imports, the attribute it reads off a module, the arguments a function takes.
A model that misremembers an in-repo API (`from .utils import parse_conifg`, `cfg.load_sttings()`,
`render(page, theme)` when render takes one argument) writes code that parses, binds every name it uses,
and fails only when run. "The Working Set of a Coding Agent" (arXiv 2608.16630, in the ideas log) calls such
missing facts coherence debt: an edit fails exactly where a fact it needs was in neither the context nor the
model's memory, and it says to check those facts against what the agent writes rather than what it read.

After edit_file, write_file or apply_patch succeeds on a .py file, this middleware resolves the file's imports
that point into the workspace (absolute, relative, and `src/` layouts) and reports, for problems the edit
introduced only:

  * `from M import n` where M has no top-level n and no submodule n
  * `m.attr` where m is an imported in-workspace module that has no attr
  * calls to in-workspace functions (imported, `m.f(...)`, or top-level in the same file) whose arguments
    cannot fit the def: too many positional arguments, an unknown keyword, a required argument missing
  * when the edit changed a top-level function's parameters, calls in other files that fit the old
    parameters and not the new ones (scan capped by edit_xref.max_files, default 2000)

It stays quiet where it cannot know: a module with a star import, a module __getattr__ or globals() writes;
decorated functions (a decorator can change the signature) other than functools caches; calls with *args or
**kwargs; names rebound anywhere in the file. Nothing is refused; the edit stays applied.
"""
from __future__ import annotations

import ast
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ..config import register_flag
from ..middleware import Middleware, register
from .diagnostics import EDIT_TOOLS, SKIP_DIRS, suggest

FLAG = register_flag("edit_xref", "After a Python edit, check what it takes from other workspace files: imported "
                     "names, module attributes and call arguments against the defs, plus callers elsewhere broken by "
                     "a changed signature; only problems the edit introduced", area="tools")

MARK = "[cross-file]"
_SAFE_DECORATORS = {"cache", "lru_cache", "functools.cache", "functools.lru_cache"}


# ---- signatures ----

@dataclass(frozen=True)
class Sig:
    pos: tuple[str, ...]          # positional parameters, in order
    posonly: int                  # how many of pos are positional-only
    required_pos: int             # how many of pos have no default
    kwonly: tuple[str, ...]
    required_kw: frozenset[str]
    varargs: bool
    varkw: bool

    def fits(self, n_pos: int, keywords: list[str]) -> str | None:
        """Why a call with n_pos positional arguments and these keyword names cannot bind, or None."""
        if n_pos > len(self.pos) and not self.varargs:
            return f"takes {len(self.pos)} positional argument{'s' * (len(self.pos) != 1)} but the call gives {n_pos}"
        filled = set(self.pos[:n_pos])
        named = set(self.pos[self.posonly:]) | set(self.kwonly)
        for k in keywords:
            if k in filled:
                return f"gets `{k}` both by position and by keyword"
            if k not in named and not self.varkw:
                return f"has no parameter `{k}`"
            filled.add(k)
        missing = [p for p in self.pos[: self.required_pos] if p not in filled]
        missing += sorted(self.required_kw - filled)
        if missing:
            return f"needs `{missing[0]}`" + (f" and {len(missing) - 1} more" if len(missing) > 1 else "")
        return None

    def show(self) -> str:
        parts = list(self.pos) + (["*args"] if self.varargs else (["*"] if self.kwonly else [])) + \
            list(self.kwonly) + (["**kwargs"] if self.varkw else [])
        return "(" + ", ".join(parts) + ")"


def signature(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> Sig | None:
    for d in fn.decorator_list:
        target = d.func if isinstance(d, ast.Call) else d
        if ast.unparse(target) not in _SAFE_DECORATORS:
            return None
    a = fn.args
    pos = [x.arg for x in a.posonlyargs + a.args]
    kw_req = frozenset(x.arg for x, dflt in zip(a.kwonlyargs, a.kw_defaults) if dflt is None)
    return Sig(tuple(pos), len(a.posonlyargs), len(pos) - len(a.defaults), tuple(x.arg for x in a.kwonlyargs),
               kw_req, a.vararg is not None, a.kwarg is not None)


# ---- modules ----

@dataclass
class ModuleInfo:
    names: set[str] = field(default_factory=set)
    funcs: dict[str, Sig | None] = field(default_factory=dict)  # top-level defs (None: signature unknown)
    open: bool = False  # star import, module __getattr__, globals() writes: names can come from anywhere


def _targets(t: ast.AST) -> list[str]:
    if isinstance(t, ast.Name):
        return [t.id]
    if isinstance(t, (ast.Tuple, ast.List)):
        return [n for e in t.elts for n in _targets(e)]
    if isinstance(t, ast.Starred):
        return _targets(t.value)
    return []


def module_info(tree: ast.Module) -> ModuleInfo:
    info = ModuleInfo()
    defs_seen: dict[str, int] = {}

    def visit(stmts: list[ast.stmt]) -> None:
        for s in stmts:
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
                info.names.add(s.name)
                defs_seen[s.name] = defs_seen.get(s.name, 0) + 1
                info.funcs[s.name] = signature(s)
                if s.name == "__getattr__":
                    info.open = True
            elif isinstance(s, ast.ClassDef):
                info.names.add(s.name)
            elif isinstance(s, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                for t in (s.targets if isinstance(s, ast.Assign) else [s.target]):
                    info.names.update(_targets(t))
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                for a in s.names:
                    if a.name == "*":
                        info.open = True
                    else:
                        info.names.add(a.asname or a.name.split(".")[0])
            elif isinstance(s, (ast.For, ast.AsyncFor)):
                info.names.update(_targets(s.target))
                visit(s.body + s.orelse)
            elif isinstance(s, (ast.With, ast.AsyncWith)):
                for it in s.items:
                    if it.optional_vars is not None:
                        info.names.update(_targets(it.optional_vars))
                visit(s.body)
            elif isinstance(s, ast.If):
                visit(s.body + s.orelse)
            elif isinstance(s, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                visit(s.body + s.orelse + s.finalbody)
                for h in s.handlers:
                    if h.name:
                        info.names.add(h.name)
                    visit(h.body)
            elif isinstance(s, ast.Match):
                for case in s.cases:
                    visit(case.body)
    visit(tree.body)
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("globals", "exec"):
            info.open = True
        elif isinstance(n, ast.Global):
            info.names.update(n.names)
        elif isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name):
            info.names.add(n.target.id)
    for name, k in defs_seen.items():
        if k > 1:
            info.funcs[name] = None  # defined twice (version branches): signature unknown
    assigned = {x for s in ast.walk(tree) if isinstance(s, (ast.Assign, ast.AnnAssign, ast.AugAssign))
                for t in (s.targets if isinstance(s, ast.Assign) else [s.target]) for x in _targets(t)}
    for s in ast.walk(tree):
        if isinstance(s, (ast.Import, ast.ImportFrom)):
            assigned.update(a.asname or a.name.split(".")[0] for a in s.names)
    for name in list(info.funcs):
        if name in assigned:
            info.funcs[name] = None  # rebound by assignment or import
    return info


class Repo:
    """What the check needs from a source tree: whether a file exists and its text."""

    def __init__(self, root: Path, read: Callable[[str], str | None] | None = None,
                 files: set[str] | None = None) -> None:
        self.root = root
        self._read = read
        self._files = files
        self._cache: dict[str, tuple[ast.Module, ModuleInfo] | None] = {}

    def exists(self, rel: str) -> bool:
        return rel in self._files if self._files is not None else (self.root / rel).is_file()

    def text(self, rel: str) -> str | None:
        if self._read is not None:
            return self._read(rel)
        try:
            return (self.root / rel).read_text(errors="replace")
        except OSError:
            return None

    def info(self, rel: str) -> ModuleInfo | None:
        if rel not in self._cache:
            t = self.text(rel)
            try:
                tree = ast.parse(t) if t is not None else None
            except (SyntaxError, ValueError):
                tree = None
            self._cache[rel] = (tree, module_info(tree)) if tree is not None else None
        got = self._cache[rel]
        return got[1] if got else None

    def module_file(self, dotted: str) -> str | None:
        parts = dotted.split(".")
        for base in ("", "src/"):
            stem = base + "/".join(parts)
            for cand in (stem + ".py", stem + "/__init__.py"):
                if self.exists(cand):
                    return cand
        return None

    def is_package(self, rel: str) -> bool:
        return rel.endswith("/__init__.py") or rel == "__init__.py"

    def walk(self) -> list[str]:
        if self._files is not None:
            return sorted(f for f in self._files if f.endswith(".py"))
        out = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for fn in sorted(filenames):
                if fn.endswith(".py"):
                    out.append(str((Path(dirpath) / fn).relative_to(self.root)))
        return out


def _dotted_of(repo: Repo, rel: str) -> str:
    """The dotted module name of a file, as an absolute import would write it."""
    parts = list(Path(rel).with_suffix("").parts)
    if parts and parts[0] == "src":
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _from_module(repo: Repo, rel: str, node: ast.ImportFrom) -> str | None:
    if not node.level:
        return node.module
    pkg = _dotted_of(repo, rel).split(".") if rel else []
    if not repo.is_package(rel):
        pkg = pkg[:-1]
    drop = node.level - 1
    if drop > len(pkg):
        return None
    base = pkg[: len(pkg) - drop] if drop else pkg
    return ".".join(base + ([node.module] if node.module else []))


# ---- checking one file ----

def _hint(name: str, names: set[str]) -> str | None:
    h = suggest(name, names)
    return h if h in names else None


@dataclass
class FileFacts:
    problems: dict[tuple[str, str], list[int]]            # (message key, message) -> lines
    funcs: dict[str, Sig | None]                          # this file's own top-level defs


def check_file(repo: Repo, rel: str, text: str) -> FileFacts | None:
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    me = module_info(tree)
    problems: dict[tuple[str, str], list[int]] = {}

    def add(key: str, msg: str, line: int) -> None:
        problems.setdefault((key, msg), []).append(line)

    # names bound more than once in the file can mean anything: leave them alone
    bound_count: dict[str, int] = {}
    for n in ast.walk(tree):
        names: list[str] = []
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [n.name]
        elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            names = [x for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) for x in _targets(t)]
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            names = [a.asname or a.name.split(".")[0] for a in n.names if a.name != "*"]
        elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
            names = _targets(n.target)
        elif isinstance(n, ast.arg):
            names = [n.arg]
        elif isinstance(n, ast.withitem) and n.optional_vars is not None:
            names = _targets(n.optional_vars)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names = [n.name]
        elif isinstance(n, ast.NamedExpr):
            names = _targets(n.target)
        for x in names:
            bound_count[x] = bound_count.get(x, 0) + 1

    mod_alias: dict[str, tuple[str, str]] = {}      # local name -> (dotted, file)
    func_alias: dict[str, tuple[str, Sig]] = {}      # local name -> (where, sig)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                f = repo.module_file(a.name)
                if f is None:
                    continue
                if a.asname:
                    mod_alias[a.asname] = (a.name, f)
                elif "." not in a.name:
                    mod_alias[a.name] = (a.name, f)
        elif isinstance(node, ast.ImportFrom):
            src = _from_module(repo, rel, node)
            if not src:
                continue
            f = repo.module_file(src)
            if f is None:
                continue
            info = repo.info(f)
            for a in node.names:
                if a.name == "*":
                    continue
                local = a.asname or a.name
                sub = repo.module_file(f"{src}.{a.name}") if repo.is_package(f) else None
                if sub is not None:
                    mod_alias[local] = (f"{src}.{a.name}", sub)
                    continue
                if info is None or info.open:
                    continue
                if a.name not in info.names:
                    hint = _hint(a.name, info.names)
                    add(f"import:{src}:{a.name}", f"`{a.name}` is imported from {src}, which has no `{a.name}`"
                        + (f"; did you mean `{hint}`?" if hint else "."), node.lineno)
                elif info.funcs.get(a.name) is not None:
                    func_alias[local] = (f"{src}.{a.name}", info.funcs[a.name])

    for name, sig in me.funcs.items():
        if sig is not None and bound_count.get(name, 0) == 1:
            func_alias.setdefault(name, (name, sig))
    mod_alias = {k: v for k, v in mod_alias.items() if bound_count.get(k, 0) == 1}
    func_alias = {k: v for k, v in func_alias.items() if bound_count.get(k, 0) == 1}

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in mod_alias \
                and isinstance(node.ctx, ast.Load):
            dotted, f = mod_alias[node.value.id]
            info = repo.info(f)
            if info is None or info.open or node.attr.startswith("__"):
                continue
            if node.attr not in info.names and not (repo.is_package(f) and repo.module_file(f"{dotted}.{node.attr}")):
                hint = _hint(node.attr, info.names)
                add(f"attr:{dotted}:{node.attr}", f"`{node.value.id}.{node.attr}`: {dotted} has no `{node.attr}`"
                    + (f"; did you mean `{hint}`?" if hint else "."), node.lineno)
        elif isinstance(node, ast.Call):
            if any(isinstance(x, ast.Starred) for x in node.args) or any(k.arg is None for k in node.keywords):
                continue
            target = None
            if isinstance(node.func, ast.Name) and node.func.id in func_alias:
                shown = node.func.id
                target = func_alias[node.func.id]
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                    and node.func.value.id in mod_alias:
                dotted, f = mod_alias[node.func.value.id]
                info = repo.info(f)
                sig = info.funcs.get(node.func.attr) if info is not None and not info.open else None
                if sig is not None:
                    shown = f"{node.func.value.id}.{node.func.attr}"
                    target = (f"{dotted}.{node.func.attr}", sig)
            if target is None:
                continue
            where, sig = target
            why = sig.fits(len(node.args), [k.arg for k in node.keywords])
            if why:
                add(f"call:{where}:{why}", f"`{shown}(...)` {why}; {where} is def {sig.show()}", node.lineno)
    return FileFacts(problems, me.funcs)


def introduced(repo: Repo, rel: str, old: str | None, new: str) -> list[tuple[str, list[int]]] | None:
    after = check_file(repo, rel, new)
    if after is None:
        return None
    before = check_file(repo, rel, old) if old is not None else None
    base = {k[0]: len(v) for k, v in before.problems.items()} if before else {}
    out = []
    for (key, msg), lines in after.problems.items():
        if len(lines) > base.get(key, 0):
            out.append((msg, sorted(lines)))
    return out


def changed_sigs(old: str | None, new: str) -> dict[str, tuple[Sig, Sig]]:
    try:
        a = module_info(ast.parse(old)) if old is not None else None
        b = module_info(ast.parse(new))
    except (SyntaxError, ValueError):
        return {}
    if a is None:
        return {}
    return {n: (a.funcs[n], b.funcs[n]) for n in b.funcs
            if a.funcs.get(n) is not None and b.funcs[n] is not None and a.funcs[n] != b.funcs[n]}


def broken_callers(repo: Repo, rel: str, changed: dict[str, tuple[Sig, Sig]], max_files: int = 2000) -> list[str]:
    """Calls elsewhere that fit a function's old parameters but not its new ones."""
    if not changed:
        return []
    dotted = _dotted_of(repo, rel)
    stem = dotted.rsplit(".", 1)[-1]
    out = []
    for i, other in enumerate(repo.walk()):
        if i >= max_files:
            break
        if other == rel:
            continue
        text = repo.text(other)
        if not text or stem not in text or not any(n in text for n in changed):
            continue
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            continue
        local_fn: dict[str, str] = {}
        local_mod: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                src = _from_module(repo, other, node)
                if src == dotted:
                    for a in node.names:
                        if a.name in changed:
                            local_fn[a.asname or a.name] = a.name
                elif src and any(f"{src}.{a.name}" == dotted for a in node.names):
                    local_mod.update(a.asname or a.name for a in node.names if f"{src}.{a.name}" == dotted)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    if a.name == dotted and (a.asname or "." not in a.name):
                        local_mod.add(a.asname or a.name)
        if not local_fn and not local_mod:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if any(isinstance(x, ast.Starred) for x in node.args) or any(k.arg is None for k in node.keywords):
                continue
            name = None
            if isinstance(node.func, ast.Name) and node.func.id in local_fn:
                name = local_fn[node.func.id]
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                    and node.func.value.id in local_mod and node.func.attr in changed:
                name = node.func.attr
            if name is None:
                continue
            old, new = changed[name]
            kws = [k.arg for k in node.keywords]
            if old.fits(len(node.args), kws) is None and (why := new.fits(len(node.args), kws)):
                out.append(f"{other}:{node.lineno} calls `{name}`, which now {why}")
    return out


def render(rel: str, items: list[tuple[str, list[int]]], callers: list[str], max_items: int = 5) -> str:
    lines = []
    for msg, where in items:
        shown = ", ".join(map(str, sorted(set(where))[:3]))
        lines.append(f"- line{'s' if len(set(where)) > 1 else ''} {shown}: {msg}")
    for c in callers:
        lines.append(f"- {c}.")
    if not lines:
        return ""
    more = f"\n- ({len(lines) - max_items} more not shown)" if len(lines) > max_items else ""
    return (f"\n{MARK} The edit was applied, but what {rel} takes from other files does not match them:\n"
            + "\n".join(lines[:max_items]) + more)


@register(FLAG)
class EditXref(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.before: dict[str, tuple[Path, str | None]] = {}
        self.lock = threading.Lock()

    def _path(self, agent, call) -> Path | None:
        if call.name not in EDIT_TOOLS or not isinstance(call.args, dict):
            return None
        raw = call.args.get("path")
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
            root = agent.ctx.workspace.resolve()
            rel = str(p.resolve().relative_to(root))
        except (OSError, ValueError):
            return None
        if new == old:
            return None
        repo = Repo(root)
        stats = agent.stats
        stats["edit_xref_runs"] = stats.get("edit_xref_runs", 0) + 1
        items = introduced(repo, rel, old, new) or []
        extra = agent.config.extra
        callers = broken_callers(repo, rel, changed_sigs(old, new), int(extra.get("edit_xref.max_files", 2000)))
        note = render(rel, items, callers, int(extra.get("edit_xref.max_items", 5)))
        if not note:
            return None
        stats["edit_xref_notes"] = stats.get("edit_xref_notes", 0) + 1
        stats["edit_xref_items"] = stats.get("edit_xref_items", 0) + len(items) + len(callers)
        return (out or "") + note
