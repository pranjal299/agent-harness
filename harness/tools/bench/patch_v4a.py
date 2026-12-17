"""apply_patch with the V4A format and @@ anchors (tools round 74): placed right, refused, placed wrong?

No model. Edits are made on real code that is not this repo's: the Python standard library's own .py files
(top level of the stdlib folder of the interpreter running the bench). For each edit a random line inside a
def is changed, with k lines of unchanged context above and below (k = 1, 2 or 3), and the patch is written in
the formats models send:

  unified            "@@ -n,m +n,m @@" and the lines, no section heading
  unified+git        the same with the section heading git writes after the second @@ by default: the nearest
                     line above the hunk that starts at column 0 (often the outer class)
  unified+git-py     git's heading with the python diff driver: the nearest def or class line above the hunk,
                     whatever its indentation (not always the one the hunk is in)
  v4a                "*** Begin Patch / *** Update File: f / @@ / lines / *** End Patch", no anchor
  v4a+def            the same with "@@ <innermost def line>" (what Codex-style patches usually carry)
  v4a+chain          "@@ class ..." then "@@ def ..." for every enclosing def and class, outermost first

Two strata: edits whose old lines (context included) occur once in the file, and edits whose old lines occur
more than once (the case a hunk without line numbers cannot place). Arms: apply_patch_v4a off (the round 16
matcher, which ignores everything after @@) and on. Counted per arm: placed right (file equals the expected
file), refused (file unchanged), placed wrong (file changed but not as expected; must be 0).

    python -m harness.tools.bench.patch_v4a [--n 300] [--seed 0]
"""
from __future__ import annotations

import argparse
import os
import random
import re
import shutil
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall

FORMATS = ("unified", "unified+git", "unified+git-py", "v4a", "v4a+def", "v4a+chain")
GIT_DEFAULT = re.compile(r"^[A-Za-z_$]")
GIT_PY = re.compile(r"^[ \t]*((class|(async[ \t]+)?def)[ \t].*)$")
OPENER = re.compile(r"^\s*(async\s+def|def|class)\s")


def stdlib_files() -> list[Path]:
    root = Path(os.__file__).parent
    out = []
    for p in sorted(root.glob("*.py")):
        try:
            t = p.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        if 200 < len(t.splitlines()) < 4000 and "\t" not in t and "\r" not in t:
            out.append(p)
    return out


def enclosing(lines: list[str], i: int) -> list[str]:
    """Header lines of every def/class around line i, outermost first."""
    chain, ind = [], len(lines[i]) - len(lines[i].lstrip())
    for j in range(i - 1, -1, -1):
        ln = lines[j]
        if not ln.strip():
            continue
        d = len(ln) - len(ln.lstrip())
        if d < ind and OPENER.match(ln):
            chain.append(ln.strip())
            ind = d
            if d == 0:
                break
        elif d < ind:
            ind = d if not ln.lstrip().startswith(("#", ")", "]", "}")) else ind
    return chain[::-1]


def occurrences(lines: list[str], block: list[str]) -> int:
    n = len(block)
    return sum(1 for i in range(len(lines) - n + 1) if lines[i:i + n] == block)


def make_edit(rng: random.Random, files: list[Path], want_repeat: bool, tries: int = 4000):
    for _ in range(tries):
        p = rng.choice(files)
        lines = p.read_text().split("\n")
        k = rng.choice((1, 2, 3))
        if want_repeat:
            k = rng.choice((1, 1, 2))
        i = rng.randrange(k + 1, len(lines) - k - 1)
        ln = lines[i]
        if not ln.strip() or ln.strip().startswith(("#", '"', "'")) or not ln.startswith("    ") or ln.endswith("\\"):
            continue
        chain = enclosing(lines, i)
        if not chain or not any(c.startswith(("def", "async def")) for c in chain):
            continue
        old = lines[i - k:i + k + 1]
        if any(not x.strip() for x in (old[0], old[-1])):
            continue
        rep = (occurrences(lines, old) > 1)
        if rep != want_repeat:
            continue
        new_line = ln + "  # edited"
        expected = "\n".join(lines[:i] + [new_line] + lines[i + 1:])
        hunk = [" " + x for x in lines[i - k:i]] + ["-" + ln, "+" + new_line] + [" " + x for x in lines[i + 1:i + k + 1]]
        above = lines[:i - k]
        git = next((x for x in reversed(above) if GIT_DEFAULT.match(x)), "")
        gpy = next((m.group(1) for m in (GIT_PY.match(x) for x in reversed(above)) if m), "")
        spots = [j for j in range(len(lines) - len(old) + 1) if lines[j:j + len(old)] == old]
        chains = {tuple(enclosing(lines, j + k)) for j in spots}
        return {"file": p, "text": "\n".join(lines), "expected": expected, "hunk": hunk, "chain": chain,
                "start": i - k + 1, "k": k, "git": git[:80], "gitpy": gpy[:80], "separable": len(chains) == len(spots)}
    return None


def render(e: dict, fmt: str) -> str:
    n = 2 * e["k"] + 1
    head = f"@@ -{e['start']},{n} +{e['start']},{n} @@"
    body = "\n".join(e["hunk"])
    inner = e["chain"][-1]
    if fmt == "unified":
        return f"--- a/m.py\n+++ b/m.py\n{head}\n{body}\n"
    if fmt in ("unified+git", "unified+git-py"):
        h = e["git"] if fmt == "unified+git" else e["gitpy"]
        return f"--- a/m.py\n+++ b/m.py\n{head} {h}\n{body}\n"
    anchors = {"v4a": ["@@"], "v4a+def": [f"@@ {inner}"], "v4a+chain": [f"@@ {c}" for c in e["chain"]]}[fmt]
    return "*** Begin Patch\n*** Update File: m.py\n" + "\n".join(anchors) + f"\n{body}\n*** End Patch\n"


def run_one(ws: Path, e: dict, fmt: str, on: bool) -> str:
    (ws / "m.py").write_text(e["text"])
    cfg = HarnessConfig.full().with_("apply_patch_tool")
    if not on:
        cfg = cfg.without("apply_patch_v4a")
    cfg = cfg.without("edit_diagnostics", "edit_xref") if hasattr(cfg, "without") else cfg
    a = Agent(ScriptedModel([]), ws, cfg)
    a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))
    a._execute_call(ToolCall("p", "apply_patch", {"patch": render(e, fmt), "path": "m.py"}))
    got = (ws / "m.py").read_text()
    for extra in ws.iterdir():
        if extra.name != "m.py":
            shutil.rmtree(extra, ignore_errors=True) if extra.is_dir() else extra.unlink()
    if got == e["expected"]:
        return "right"
    return "refused" if got == e["text"] else "wrong"


def run(n: int, seed: int) -> dict:
    rng = random.Random(seed)
    files = stdlib_files()
    strata = {"once": [], "repeated": []}
    for name, rep in (("once", False), ("repeated", True)):
        while len(strata[name]) < n:
            e = make_edit(rng, files, rep)
            if e is None:
                break
            strata[name].append(e)
    ws = Path(tempfile.mkdtemp(prefix="v4a-"))
    res: dict = {}
    try:
        for name, edits in strata.items():
            for fmt in FORMATS:
                for on in (False, True):
                    c = {"right": 0, "refused": 0, "wrong": 0}
                    for e in edits:
                        c[run_one(ws, e, fmt, on)] += 1
                    res[(name, fmt, on)] = (c, len(edits))
    finally:
        shutil.rmtree(ws, ignore_errors=True)
    return {"res": res, "files": len(files), "repeated": strata["repeated"]}


def main(n: int = 300, seed: int = 0) -> str:
    out = run(n, seed)
    sep = sum(e["separable"] for e in out["repeated"])
    lines = [f"{out['files']} stdlib files; seed {seed}; repeated edits whose copies sit in different def/class "
             f"chains (the most an anchor can place): {sep}/{len(out['repeated'])}",
             "| old lines occur | format | off: right / refused / wrong | on: right / refused / wrong |",
             "|---|---|---|---|"]
    for name in ("once", "repeated"):
        for fmt in FORMATS:
            (c0, t), (c1, _) = out["res"][(name, fmt, False)], out["res"][(name, fmt, True)]
            lines.append(f"| {name} | {fmt} | {c0['right']}/{t} / {c0['refused']} / {c0['wrong']} | "
                         f"{c1['right']}/{t} / {c1['refused']} / {c1['wrong']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    print(main(a.n, a.seed))
