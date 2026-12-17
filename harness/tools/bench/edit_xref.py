"""Does edit_xref catch edits that misuse another file's API, and stay quiet on real commits?

No model. Two source trees: this repo at HEAD and the click library (a local clone, via git archive).

Part 1, seeded edits. Each makes one change to a real file in the tree and runs the post-edit checks:
  import_typo    a `from M import n` (M in the tree) renamed to a near-miss everywhere in the file, so every
                 name in the file is still bound (a misremembered API name, written consistently)
  attr_typo      one `mod.attr` read on an imported in-tree module gets two letters swapped
  extra_pos      a call to an in-tree function gets one positional argument more than the def takes
  unknown_kw     a call to an in-tree function gets a keyword the def does not have
  missing_arg    a call to an in-tree function loses its last required positional argument
  def_required   a top-level function used from other files gets a new required parameter
  def_drop       a top-level function called with all its positional arguments from other files loses the last
Clean edits (any note is a false alarm):
  def_default    a top-level function gets a new parameter with a default
  good_call      a correct call to an imported in-tree function is appended

Baseline: edit_diagnostics on the same before/after text (undefined names + removed names other files use).

Part 2, replay. Every .py file changed by the last N commits of each tree (this repo's whole history and the most
recent commits of click), checked with the parent text as before, the commit's text as after, and the commit's
tree as the other files. A commit that landed is mostly correct code, so each report is read by hand and counted
as a real problem or a false alarm (the --show flag prints them).

    python -m harness.tools.bench.edit_xref [--per-kind 150] [--commits 150] [--show]
"""
from __future__ import annotations

import argparse
import ast
import random
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
from io import BytesIO
from pathlib import Path

from harness.tools import diagnostics as diag
from harness.tools import xref as x

REPO = Path(__file__).resolve().parents[3]
CLICK = Path("/tmp/r60/ext/click")
FAULTS = ("import_typo", "attr_typo", "extra_pos", "unknown_kw", "missing_arg", "def_required", "def_drop")
CLEAN = ("def_default", "good_call")


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-c", "safe.directory=*", "-C", str(repo), *args], check=True,
                          capture_output=True).stdout


def export(repo: Path, dest: Path) -> Path:
    with tarfile.open(fileobj=BytesIO(git(repo, "archive", "HEAD"))) as t:
        t.extractall(dest, filter="data")
    return dest


# ---- text surgery ----

def _offsets(text: str) -> list[int]:
    out, n = [0], 0
    for line in text.splitlines(keepends=True):
        n += len(line.encode())
        out.append(n)
    return out


def _edit(text: str, spans: list[tuple[int, int, int, int, str]]) -> str:
    """Replace (line, col, end_line, end_col) byte spans, all at once."""
    b = text.encode()
    off = _offsets(text)
    pieces = sorted(((off[l - 1] + c, off[el - 1] + ec, new) for l, c, el, ec, new in spans), reverse=True)
    for s, e, new in pieces:
        b = b[:s] + new.encode() + b[e:]
    return b.decode()


def _swap(name: str, rng: random.Random, avoid: set[str]) -> str | None:
    idx = [i for i in range(1, len(name) - 1) if name[i] != name[i + 1] and name[i].isalpha() and name[i + 1].isalpha()]
    rng.shuffle(idx)
    for i in idx:
        new = name[:i] + name[i + 1] + name[i] + name[i + 2:]
        if new not in avoid:
            return new
    return None


# ---- what a file takes from the tree ----

def bindings(repo: x.Repo, rel: str, tree: ast.Module):
    """(from-imports into the tree, module aliases, callable names -> Sig), skipping names bound twice."""
    count: dict[str, int] = {}
    for n in ast.walk(tree):
        for name in _bound(n):
            count[name] = count.get(name, 0) + 1
    froms, mods, funcs = [], {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            src = x._from_module(repo, rel, node)
            f = repo.module_file(src) if src else None
            info = repo.info(f) if f else None
            if info is None or info.open:
                continue
            for a in node.names:
                if a.name == "*":
                    continue
                sub = repo.module_file(f"{src}.{a.name}") if repo.is_package(f) else None
                local = a.asname or a.name
                if sub:
                    mods[local] = sub
                elif a.name in info.names:
                    froms.append((node, a, f))
                    if info.funcs.get(a.name) is not None:
                        funcs[local] = info.funcs[a.name]
        elif isinstance(node, ast.Import):
            for a in node.names:
                f = repo.module_file(a.name)
                if f and (a.asname or "." not in a.name):
                    mods[a.asname or a.name] = f
    me = x.module_info(tree)
    for name, sig in me.funcs.items():
        if sig is not None:
            funcs.setdefault(name, sig)
    keep = lambda d: {k: v for k, v in d.items() if count.get(k, 0) == 1}
    return froms, keep(mods), keep(funcs), count


def _bound(n: ast.AST) -> list[str]:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [n.name]
    if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
        return [v for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) for v in x._targets(t)]
    if isinstance(n, (ast.Import, ast.ImportFrom)):
        return [a.asname or a.name.split(".")[0] for a in n.names if a.name != "*"]
    if isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
        return x._targets(n.target)
    if isinstance(n, ast.arg):
        return [n.arg]
    if isinstance(n, ast.withitem) and n.optional_vars is not None:
        return x._targets(n.optional_vars)
    if isinstance(n, ast.ExceptHandler) and n.name:
        return [n.name]
    if isinstance(n, ast.NamedExpr):
        return x._targets(n.target)
    return []


def _calls(tree, funcs, mods, repo):
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if any(isinstance(a, ast.Starred) for a in node.args) or any(k.arg is None for k in node.keywords):
            continue
        sig = None
        if isinstance(node.func, ast.Name):
            sig = funcs.get(node.func.id)
        elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                and node.func.value.id in mods:
            info = repo.info(mods[node.func.value.id])
            sig = info.funcs.get(node.func.attr) if info and not info.open else None
        if sig is not None and sig.fits(len(node.args), [k.arg for k in node.keywords]) is None:
            yield node, sig


# ---- seeded edits: return new text or None ----

def import_typo(repo, rel, text, tree, rng):
    froms, _, _, count = bindings(repo, rel, tree)
    froms = [(n, a, f) for n, a, f in froms if a.asname is None and count.get(a.name) == 1 and len(a.name) >= 4]
    if not froms:
        return None
    node, alias, f = rng.choice(froms)
    new = _swap(alias.name, rng, repo.info(f).names | set(count))
    if new is None:
        return None
    spans = [(alias.lineno, alias.col_offset, alias.end_lineno, alias.end_col_offset, new)]
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id == alias.name:
            spans.append((n.lineno, n.col_offset, n.end_lineno, n.end_col_offset, new))
    return _edit(text, spans)


def attr_typo(repo, rel, text, tree, rng):
    _, mods, _, _ = bindings(repo, rel, tree)
    cands = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and isinstance(n.value, ast.Name) \
                and n.value.id in mods and len(n.attr) >= 4 and not n.attr.startswith("__"):
            info = repo.info(mods[n.value.id])
            if info and not info.open and n.attr in info.names:
                cands.append((n, info))
    if not cands:
        return None
    n, info = rng.choice(cands)
    new = _swap(n.attr, rng, info.names)
    if new is None:
        return None
    return _edit(text, [(n.end_lineno, n.end_col_offset - len(n.attr.encode()), n.end_lineno, n.end_col_offset, new)])


def _call_edit(repo, rel, text, tree, rng, want):
    _, mods, funcs, _ = bindings(repo, rel, tree)
    cands = [(n, s) for n, s in _calls(tree, funcs, mods, repo) if want(n, s)]
    if not cands:
        return None
    return rng.choice(cands)


def extra_pos(repo, rel, text, tree, rng):
    got = _call_edit(repo, rel, text, tree, rng, lambda n, s: not s.varargs and len(n.args) == len(s.pos)
                     and not n.keywords)
    if not got:
        return None
    n, _ = got
    if n.args:
        a = n.args[-1]
        return _edit(text, [(a.end_lineno, a.end_col_offset, a.end_lineno, a.end_col_offset, ", None")])
    return _edit(text, [(n.end_lineno, n.end_col_offset - 1, n.end_lineno, n.end_col_offset - 1, "None")])


def unknown_kw(repo, rel, text, tree, rng):
    got = _call_edit(repo, rel, text, tree, rng, lambda n, s: not s.varkw)
    if not got:
        return None
    n, _ = got
    sep = ", " if n.args or n.keywords else ""
    return _edit(text, [(n.end_lineno, n.end_col_offset - 1, n.end_lineno, n.end_col_offset - 1,
                         sep + "bogus_option=True")])


def missing_arg(repo, rel, text, tree, rng):
    got = _call_edit(repo, rel, text, tree, rng, lambda n, s: not n.keywords and 1 <= len(n.args) <= s.required_pos)
    if not got:
        return None
    n, _ = got
    last = n.args[-1]
    if len(n.args) == 1:
        return _edit(text, [(last.lineno, last.col_offset, last.end_lineno, last.end_col_offset, "")])
    prev = n.args[-2]
    return _edit(text, [(prev.end_lineno, prev.end_col_offset, last.end_lineno, last.end_col_offset, "")])


def _top_defs(tree):
    return [s for s in tree.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))
            and x.signature(s) is not None and not s.name.startswith("_")]


def _with_param(text, fn, new_param: str | None, drop_last: bool = False):
    a = fn.args
    pos = a.posonlyargs + a.args
    if drop_last:
        if not pos or len(pos) == 1 and a.vararg is None and not a.kwonlyargs and not a.kwarg:
            pass
        p = pos[-1]
        if len(pos) == 1:
            end = (a.vararg or (a.kwonlyargs[0] if a.kwonlyargs else None) or a.kwarg)
            if end is not None:
                return None  # would need to move the separator; skip
            return _edit(text, [(p.lineno, p.col_offset, p.end_lineno, p.end_col_offset, "")])
        q = pos[-2]
        return _edit(text, [(q.end_lineno, q.end_col_offset, p.end_lineno, p.end_col_offset, "")])
    # insert after the last positional parameter (or its default)
    anchor = None
    if a.defaults and pos:
        anchor = a.defaults[-1]
    elif pos:
        anchor = pos[-1]
    if anchor is None:
        return None
    if a.defaults and "=None" not in new_param and "=" not in new_param:
        return None  # required after a default would not parse
    return _edit(text, [(anchor.end_lineno, anchor.end_col_offset, anchor.end_lineno, anchor.end_col_offset,
                         ", " + new_param)])


def _has_users(repo: x.Repo, rel: str, name: str, others: list[str]) -> bool:
    """Crude: another file names this module's stem, imports something, and has `name(` or `.name(` that is not a
    def (a text check, independent of the resolver under test)."""
    stem = x._dotted_of(repo, rel).rsplit(".", 1)[-1]
    for o in others:
        if o == rel:
            continue
        t = repo.text(o) or ""
        if stem in t and "import" in t and re.search(rf"(?<!def )(?<![\w.]){re.escape(name)}\(|\.{re.escape(name)}\(", t):
            return True
    return False


def def_required(repo, rel, text, tree, rng, others):
    defs = [d for d in _top_defs(tree) if not d.args.defaults and (d.args.posonlyargs + d.args.args)
            and _has_users(repo, rel, d.name, others)]
    if not defs:
        return None
    fn = rng.choice(defs)
    return _with_param(text, fn, "extra_required")


def def_drop(repo, rel, text, tree, rng, others):
    defs = [d for d in _top_defs(tree) if not d.args.defaults and len(d.args.posonlyargs + d.args.args) >= 2
            and not d.args.vararg and _has_users(repo, rel, d.name, others)]
    if not defs:
        return None
    fn = rng.choice(defs)
    return _with_param(text, fn, None, drop_last=True)


def def_default(repo, rel, text, tree, rng, others):
    defs = [d for d in _top_defs(tree) if (d.args.posonlyargs + d.args.args) and not d.args.vararg
            and _has_users(repo, rel, d.name, others)]
    if not defs:
        return None
    return _with_param(text, rng.choice(defs), "extra_option=None")


def good_call(repo, rel, text, tree, rng):
    _, mods, funcs, count = bindings(repo, rel, tree)
    top = {id(n) for n in tree.body}
    froms = {a.asname or a.name for n, a, f in bindings(repo, rel, tree)[0] if id(n) in top}  # module level only
    cands = [(k, s) for k, s in funcs.items() if k in froms]
    if not cands:
        return None
    k, s = rng.choice(sorted(cands, key=lambda c: c[0]))
    args = ", ".join(["None"] * s.required_pos + [f"{p}=None" for p in sorted(s.required_kw)])
    return text.rstrip("\n") + f"\n\n\ndef _bench_probe():\n    return {k}({args})\n"


# ---- running the checks ----

def xref_flags(repo, rel, old, new):
    items = x.introduced(repo, rel, old, new) or []
    callers = x.broken_callers(repo, rel, x.changed_sigs(old, new))
    return items, callers


def diag_flags(root: Path, rel: str, old: str, new: str) -> bool:
    found = diag.introduced(old, new)
    if not found:
        return False
    users = diag.importers(root, root / rel, found["removed"]) if found["removed"] else {}
    return bool(diag.render(rel, found, users))


def seeded(root: Path, per_kind: int, seed: int) -> dict:
    repo = x.Repo(root)
    files = repo.walk()
    rng = random.Random(seed)
    out = {}
    for kind in FAULTS + CLEAN:
        fn = globals()[kind]
        v = {"n": 0, "xref": 0, "diag": 0, "ms": 0.0, "fp_examples": []}
        order = files[:]
        rng.shuffle(order)
        for rel in order:
            if v["n"] >= per_kind:
                break
            text = repo.text(rel)
            try:
                tree = ast.parse(text)
            except (SyntaxError, ValueError):
                continue
            needs_others = kind in ("def_required", "def_drop", "def_default")
            new = fn(repo, rel, text, tree, rng, files) if needs_others else fn(repo, rel, text, tree, rng)
            if new is None or new == text:
                continue
            try:
                ast.parse(new)
            except SyntaxError:
                continue
            t = time.perf_counter()
            items, callers = xref_flags(repo, rel, text, new)
            v["ms"] += (time.perf_counter() - t) * 1000
            v["n"] += 1
            hit = bool(items or callers)
            v["xref"] += hit
            v["diag"] += diag_flags(root, rel, text, new)
            if hit and kind in CLEAN and len(v["fp_examples"]) < 3:
                v["fp_examples"].append((rel, [m for m, _ in items] + callers))
            if not hit and kind in FAULTS:
                v.setdefault("misses", []).append(rel)
        v["ms"] /= max(v["n"], 1)
        out[kind] = v
    return out


class Blobs:
    """Read blobs of a repo through one `git cat-file --batch`, cached by sha."""

    def __init__(self, repo: Path):
        self.p = subprocess.Popen(["git", "-c", "safe.directory=*", "-C", str(repo), "cat-file", "--batch"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.cache: dict[str, str] = {}

    def get(self, sha: str) -> str:
        if sha not in self.cache:
            self.p.stdin.write(sha.encode() + b"\n")
            self.p.stdin.flush()
            head = self.p.stdout.readline().split()
            size = int(head[2])
            data = self.p.stdout.read(size)
            self.p.stdout.read(1)
            self.cache[sha] = data.decode(errors="replace")
        return self.cache[sha]

    def close(self):
        self.p.stdin.close()
        self.p.wait()


def tree_of(repo: Path, rev: str) -> dict[str, str]:
    out = {}
    for line in git(repo, "ls-tree", "-r", rev).decode(errors="replace").splitlines():
        meta, path = line.split("\t", 1)
        mode, kind, sha = meta.split()
        if kind == "blob" and path.endswith(".py"):
            out[path] = sha
    return out


def replay(repo_dir: Path, commits: int) -> dict:
    blobs = Blobs(repo_dir)
    revs = git(repo_dir, "log", "--format=%H %P", f"-n{commits * 3}", "--no-merges", "--", "*.py") \
        .decode().split("\n")
    v = {"commits": 0, "files": 0, "reports": []}
    t0 = time.perf_counter()
    for line in revs:
        parts = line.split()
        if len(parts) != 2 or v["commits"] >= commits:
            continue
        c, p = parts
        new_tree, old_tree = tree_of(repo_dir, c), tree_of(repo_dir, p)
        changed = [f for f, sha in new_tree.items() if old_tree.get(f) != sha]
        if not changed:
            continue
        v["commits"] += 1
        repo = x.Repo(Path("."), read=lambda r, t=new_tree: blobs.get(t[r]) if r in t else None, files=set(new_tree))
        for rel in changed:
            old = blobs.get(old_tree[rel]) if rel in old_tree else None
            new = blobs.get(new_tree[rel])
            v["files"] += 1
            items, callers = xref_flags(repo, rel, old, new)
            for m, lines in items:
                v["reports"].append((c[:9], rel, lines[0], m))
            for cl in callers:
                v["reports"].append((c[:9], rel, 0, cl))
    v["ms_per_file"] = (time.perf_counter() - t0) * 1000 / max(v["files"], 1)
    blobs.close()
    return v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-kind", type=int, default=150)
    ap.add_argument("--commits", type=int, default=150)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp())
    try:
        trees = [("harness", REPO)] + ([("click", CLICK)] if (CLICK / ".git").exists() or CLICK.exists() else [])
        for name, src in trees:
            root = export(src, tmp / name)
            r = seeded(root, a.per_kind, a.seed)
            print(f"\n{name}: seeded edits ({len(x.Repo(root).walk())} .py files)")
            print(f"{'edit':<14}{'n':>5}  {'edit_xref':>9}  {'diagnostics':>11}  {'ms':>6}")
            for kind, v in r.items():
                n = max(v["n"], 1)
                label = "faulty" if kind in FAULTS else "clean"
                print(f"{kind:<14}{v['n']:>5}  {v['xref'] / n:>9.1%}  {v['diag'] / n:>11.1%}  {v['ms']:>6.1f}   ({label})")
                for ex in v["fp_examples"]:
                    print("      false alarm:", ex)
        for name, src in trees:
            rp = replay(src, a.commits)
            print(f"\n{name}: replay of {rp['commits']} commits, {rp['files']} changed .py files, "
                  f"{len(rp['reports'])} reports, {rp['ms_per_file']:.1f} ms per file")
            if a.show:
                for r in rp["reports"]:
                    print("   ", r)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
