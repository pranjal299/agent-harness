"""Does edit_diagnostics catch what edits break, and stay quiet on edits that break nothing?

No model. Takes real Python files (this repo's harness/ and the standard library), makes one
seeded edit to each, and runs the post-edit check on the before/after text.

Faulty edits (the note should name the broken name):
  typo_use     one load of a bound name gets two adjacent letters swapped
  typo_bind    the only binding of a name gets the typo, so its loads are now undefined
  rename_def   a top-level function is renamed at its def but not at its in-file call sites
  drop_import  an import statement whose name is used is deleted
  cross_file   a top-level function that other repo files import is renamed (importer scan)

Clean edits (any note is a false alarm):
  rename_local  a function-local name renamed consistently inside its function
  add_helper    a new function that calls existing top-level names and builtins
  add_import    a new import and a function that uses it
  drop_unused   a top-level function with no in-file use removed (importer scan off)

Baselines: edit_lint (does the file still parse; catches none of these by construction) and
a whole-file check that reports every undefined name, not just the ones the edit introduced.

    python -m harness.tools.bench.edit_diagnostics [--per-kind 200] [--seed 0]
"""
from __future__ import annotations

import argparse
import ast
import builtins
import random
import sys
import sysconfig
import time
from pathlib import Path

from harness.tools.diagnostics import analyze, importers, introduced, render

REPO = Path(__file__).resolve().parents[3]
FAULTS = ("typo_use", "typo_bind", "rename_def", "drop_import", "cross_file")
CLEAN = ("rename_local", "add_helper", "add_import", "drop_unused")
_BUILTINS = set(dir(builtins))


def corpus(max_bytes: int = 60_000) -> list[tuple[Path, str]]:
    roots = [REPO / "harness", Path(sysconfig.get_paths()["stdlib"])]
    out = []
    for root in roots:
        for p in sorted(root.rglob("*.py")):
            if {"test", "tests", "site-packages", "idlelib", "lib2to3"} & set(p.parts):
                continue
            try:
                t = p.read_text()
            except (OSError, UnicodeDecodeError):
                continue
            if len(t) <= max_bytes and analyze(t) is not None:
                out.append((p, t))
    return out


# ------------------------------------------------------------------ text surgery
def _sub(text: str, lineno: int, col: int, end_col: int, new: str) -> str:
    lines = text.splitlines(keepends=True)
    b = lines[lineno - 1].encode()
    lines[lineno - 1] = (b[:col] + new.encode() + b[end_col:]).decode()
    return "".join(lines)


def _swap(name: str, rng: random.Random) -> str | None:
    if len(name) < 4:
        return None
    idx = [i for i in range(1, len(name) - 1) if name[i] != name[i + 1] and name[i].isalpha() and name[i + 1].isalpha()]
    if not idx:
        return None
    i = rng.choice(idx)
    return name[:i] + name[i + 1] + name[i] + name[i + 2:]


def _parents(tree):
    par = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            par[c] = n
    return par


def _in_annotation(node, par) -> bool:
    while node in par:
        p = par[node]
        if isinstance(p, ast.arg) or (isinstance(p, ast.AnnAssign) and p.annotation is node) or \
                (isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef)) and p.returns is node):
            return True
        node = p
    return False


# ------------------------------------------------------------------ faults
def typo_use(text, rng, info):
    tree = ast.parse(text)
    par = _parents(tree)
    names = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
             and n.id in info["bound"] and n.id not in _BUILTINS and not _in_annotation(n, par)]
    rng.shuffle(names)
    for n in names[:20]:
        new = _swap(n.id, rng)
        if new and new not in info["bound"] and new not in _BUILTINS:
            return _sub(text, n.lineno, n.col_offset, n.end_col_offset, new), {n.id: new}
    return None


def typo_bind(text, rng, info):
    tree = ast.parse(text)
    stores: dict[str, list[ast.Name]] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            stores.setdefault(n.id, []).append(n)
    defs = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    args = {a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments)
            for a in [*n.posonlyargs, *n.args, *n.kwonlyargs, *([n.vararg] if n.vararg else []),
                      *([n.kwarg] if n.kwarg else [])]}
    imports = {(a.asname or a.name).split(".")[0] for n in ast.walk(tree)
               if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    loads = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    cand = [v[0] for k, v in stores.items() if len(v) == 1 and k in loads and k not in defs | args | imports
            and k not in _BUILTINS]
    rng.shuffle(cand)
    for n in cand[:20]:
        new = _swap(n.id, rng)
        if new and new not in info["bound"] and new not in _BUILTINS:
            return _sub(text, n.lineno, n.col_offset, n.end_col_offset, new), {n.id: new}
    return None


def _top_funcs(tree):
    return [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _rename_def(text, node, new):
    line = text.splitlines(keepends=True)[node.lineno - 1]
    key = f"def {node.name}("
    col = line.encode().find(key.encode())
    if col < 0:
        return None
    col += 4
    return _sub(text, node.lineno, col, col + len(node.name.encode()), new)


def rename_def(text, rng, info):
    tree = ast.parse(text)
    loads = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    funcs = [f for f in _top_funcs(tree) if f.name in loads and not f.decorator_list]
    once = [f for f in funcs if sum(1 for g in _top_funcs(tree) if g.name == f.name) == 1]
    rng.shuffle(once)
    for f in once:
        new = f.name + "_impl"
        if new in info["bound"]:
            continue
        out = _rename_def(text, f, new)
        if out:
            return out, {f.name: new}
    return None


def _lazy_annotations(tree) -> bool:
    return sys.version_info >= (3, 14) or any(
        isinstance(n, ast.ImportFrom) and n.module == "__future__" and any(a.name == "annotations" for a in n.names)
        for n in tree.body)


def _runtime_loads(tree) -> set[str]:
    """Loads Python evaluates: annotation-only uses don't count when annotations are lazy, and
    annotations inside function bodies never run."""
    par = _parents(tree)
    lazy = _lazy_annotations(tree)
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            if _in_annotation(n, par):
                if lazy or _in_local_annassign(n, par):
                    continue
            out.add(n.id)
    return out


def _in_local_annassign(node, par) -> bool:
    inside_ann = False
    while node in par:
        p = par[node]
        if isinstance(p, ast.AnnAssign) and p.annotation is node:
            inside_ann = True
        if inside_ann and isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            return True
        node = p
    return False


def drop_import(text, rng, info):
    tree = ast.parse(text)
    loads = _runtime_loads(tree)
    cand = []
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)) and len(n.names) == 1 and n.names[0].name != "*":
            a = n.names[0]
            bound = (a.asname or a.name).split(".")[0]
            others = sum(1 for m in ast.walk(tree) if isinstance(m, (ast.Import, ast.ImportFrom)) and m is not n
                         for b in m.names if (b.asname or b.name).split(".")[0] == bound)
            assigned = any(isinstance(m, ast.Name) and isinstance(m.ctx, ast.Store) and m.id == bound
                           for m in ast.walk(tree))
            if bound in loads and not others and not assigned:
                cand.append((n, bound))
    if not cand:
        return None
    n, bound = rng.choice(cand)
    lines = text.splitlines(keepends=True)
    del lines[n.lineno - 1:n.end_lineno]
    return "".join(lines), {bound: None}


def cross_file_cases(root: Path) -> list[tuple[Path, str, str]]:
    """(module path, its text, a top-level function name that another repo file imports)."""
    imported: dict[tuple[str, str], int] = {}
    for p in sorted((root / "harness").rglob("*.py")) + sorted((root / "tests").rglob("*.py")):
        try:
            tree = ast.parse(p.read_text())
        except (OSError, SyntaxError):
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module and n.level == 0 and n.module.startswith("harness"):
                for a in n.names:
                    imported[(n.module, a.name)] = imported.get((n.module, a.name), 0) + 1
    cases = []
    for p in sorted((root / "harness").rglob("*.py")):
        mod = ".".join(p.relative_to(root).with_suffix("").parts)
        text = p.read_text()
        for f in _top_funcs(ast.parse(text)):
            if (mod, f.name) in imported:
                cases.append((p, text, f.name))
    return cases


# ------------------------------------------------------------------ clean edits
def rename_local(text, rng, info):
    tree = ast.parse(text)
    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    rng.shuffle(funcs)
    for f in funcs[:30]:
        decl = {x for n in ast.walk(f) if isinstance(n, (ast.Global, ast.Nonlocal)) for x in n.names}
        nested_cls = any(isinstance(n, ast.ClassDef) for n in ast.walk(f))
        stores = sorted({n.id for n in ast.walk(f) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} - decl)
        if not stores or nested_cls:
            continue
        name = rng.choice(stores)
        new = name + "_v2"
        if new in info["bound"]:
            continue
        sites = [(n.lineno, n.col_offset, n.end_col_offset) for n in ast.walk(f)
                 if isinstance(n, ast.Name) and n.id == name]
        if any(isinstance(n, ast.arg) and n.arg == name for n in ast.walk(f)):
            continue
        out = text
        for ln, c, e in sorted(sites, reverse=True):
            out = _sub(out, ln, c, e, new)
        return out, {name: new}
    return None


def add_helper(text, rng, info):
    tree = ast.parse(text)
    tops = sorted(f.name for f in _top_funcs(tree) if not f.name.startswith("__"))
    if not tops:
        return None
    a = rng.choice(tops)
    body = f"\n\ndef _bench_helper(items):\n    seen = []\n    for it in sorted(items):\n" \
           f"        seen.append(({a}, len(str(it))))\n    return dict(seen) if seen else None\n"
    return text.rstrip("\n") + "\n" + body, {}


def add_import(text, rng, info):
    body = "\n\nimport json as _bench_json\n\n\ndef _bench_dump(x):\n    return _bench_json.dumps(x, default=str)\n"
    return text.rstrip("\n") + "\n" + body, {}


def drop_unused(text, rng, info):
    tree = ast.parse(text)
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
           {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    allnames = {e.value for n in tree.body if isinstance(n, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets)
        for e in getattr(n.value, "elts", []) if isinstance(e, ast.Constant)}
    cand = [f for f in _top_funcs(tree) if f.name not in used and not f.decorator_list
            and not any(isinstance(n, ast.Global) for n in ast.walk(f))  # its globals may be used elsewhere
            and sum(1 for g in _top_funcs(tree) if g.name == f.name) == 1]
    if not cand:
        return None
    f = rng.choice(cand)
    lines = text.splitlines(keepends=True)
    del lines[f.lineno - 1:f.end_lineno]
    return "".join(lines), {"removed_listed": f.name in allnames}


MUTATORS = {"typo_use": typo_use, "typo_bind": typo_bind, "rename_def": rename_def, "drop_import": drop_import,
            "rename_local": rename_local, "add_helper": add_helper, "add_import": add_import, "drop_unused": drop_unused}


def whole_file(new: str) -> bool:
    r = analyze(new)
    return bool(r and r["undefined"])


def run(per_kind: int = 200, seed: int = 0) -> dict:
    files = corpus()
    rng = random.Random(seed)
    res = {}
    for kind in (*FAULTS[:-1], *CLEAN):
        order = files[:]
        rng.shuffle(order)
        n = hit = suggest_ok = parse_ok = whole = 0
        ms = 0.0
        chars = 0
        for p, text in order:
            if n >= per_kind:
                break
            info = analyze(text)
            got = MUTATORS[kind](text, random.Random(f"{seed}:{kind}:{p}"), info)
            if not got:
                continue
            new, meta = got
            try:
                ast.parse(new)
            except SyntaxError:
                continue
            n += 1
            parse_ok += 1  # edit_lint would accept every one of these
            t0 = time.perf_counter()
            found = introduced(text, new)
            ms += (time.perf_counter() - t0) * 1000
            note = render(p.name, found, {}) if found else ""
            chars += len(note)
            whole += whole_file(new)
            if kind in FAULTS:
                names = set(meta)
                if kind in ("typo_use",):
                    names = set(meta.values())
                hit += any(f"`{x}`" in note for x in names)
                if kind == "typo_use":
                    old_name = next(iter(meta))
                    suggest_ok += f"Did you mean `{old_name}`?" in note
                if kind == "typo_bind":
                    suggest_ok += f"Did you mean `{next(iter(meta.values()))}`?" in note
            else:
                hit += bool(note)
        res[kind] = {"n": n, "flagged": hit, "suggest_ok": suggest_ok, "lint_catches": 0,
                     "whole_file_flags": whole, "ms": ms / max(n, 1), "note_tokens": chars / 4 / max(n, 1)}
    # cross-file: rename an imported function in a repo module, scan the repo for importers
    cases = cross_file_cases(REPO)
    rng.shuffle(cases)
    cases = cases[:per_kind]
    hit = 0
    ms = 0.0
    for p, text, name in cases:
        f = next(f for f in _top_funcs(ast.parse(text)) if f.name == name)
        new = _rename_def(text, f, name + "_impl")
        if new is None:
            continue
        t0 = time.perf_counter()
        found = introduced(text, new) or {"undefined": [], "removed": []}
        users = importers(REPO, p, found["removed"])
        ms += (time.perf_counter() - t0) * 1000
        note = render(p.name, found, users)
        hit += f"`{name}` was removed here but other files still use it" in note
    res["cross_file"] = {"n": len(cases), "flagged": hit, "suggest_ok": 0, "lint_catches": 0,
                         "whole_file_flags": 0, "ms": ms / max(len(cases), 1), "note_tokens": 0}
    res["_corpus"] = len(files)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-kind", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    r = run(a.per_kind, a.seed)
    print(f"corpus: {r.pop('_corpus')} files (harness/ + stdlib, <=60 KB, analyzable)\n")
    print(f"{'edit':<13}{'n':>5}  {'flagged':>9}  {'did-you-mean':>12}  {'edit_lint':>9}  {'whole-file':>10}  "
          f"{'ms/edit':>7}  {'note tok':>8}")
    for kind, v in r.items():
        n = max(v["n"], 1)
        dym = f"{v['suggest_ok'] / n:.0%}" if kind in ("typo_use", "typo_bind") else "-"
        wf = f"{v['whole_file_flags'] / n:.1%}" if kind != "cross_file" else "-"
        label = "faulty" if kind in FAULTS else "clean"
        print(f"{kind:<13}{v['n']:>5}  {v['flagged'] / n:>9.1%}  {dym:>12}  {v['lint_catches'] / n:>9.0%}  "
              f"{wf:>10}  {v['ms']:>7.1f}  {v['note_tokens']:>8.0f}   ({label})")


if __name__ == "__main__":
    main()
