"""Do the near-miss path hints name the file the model meant? (missing_path_hints, round 57)

No model. File lists of two real trees (this repo and the standard library). Each wrong path
is made from a real file the way models get paths wrong:
  drop_dir     a middle directory left out        harness/tools/fs.py -> harness/fs.py
  no_prefix    the first directory left out       harness/tools/fs.py -> tools/fs.py
  extra_prefix a guessed root added               harness/tools/fs.py -> src/harness/tools/fs.py
  typo         one letter slipped in the stem     fs.py -> fz.py (swap, drop, add or change)
  plural       a trailing s added or dropped      util.py -> utils.py
Measured: the real file is the first suggestion / among the 3 shown / not shown.

New files (no suggestion wanted): an existing directory plus a new name from a word list and
the directory's usual extension, as when a model creates a module or test. Measured: how
often read_file's miss would carry suggestions anyway, and how often write_file would add the
near-duplicate note (floor 0.85).

    python -m harness.tools.bench.path_hints [--per-kind 300] [--seed 0]
"""
from __future__ import annotations

import argparse
import random
import sysconfig
import time
from collections import Counter
from pathlib import Path, PurePosixPath

from harness.tools.paths import list_files, similar_paths

REPO = Path(__file__).resolve().parents[3]
KINDS = ("drop_dir", "no_prefix", "extra_prefix", "typo", "plural")
HELD_OUT_KINDS = ("sibling_dir", "case", "sep_swap", "two_typos")  # written after the scorer; tuned on once
FRESH_KINDS = ("dir_typo", "no_ext")  # written before that tuning; no_ext was 0% and then fixed
WORDS = ("ledger", "beacon", "harvest", "quartz", "lantern", "meadow", "orbit", "pigment", "ripple", "summit",
         "thicket", "voyage", "walrus", "zephyr", "anchor", "bramble", "cobalt", "dune", "ember", "fjord",
         "glacier", "hollow", "inlet", "juniper", "kestrel", "lagoon", "marble", "nectar", "oasis", "prairie")


def mutate(path: str, kind: str, rng: random.Random, existing: set[str]) -> str | None:
    p = PurePosixPath(path)
    parts = list(p.parts)
    if kind == "drop_dir":
        if len(parts) < 3:
            return None
        del parts[rng.randrange(1, len(parts) - 1)]
        out = "/".join(parts)
    elif kind == "no_prefix":
        if len(parts) < 2:
            return None
        out = "/".join(parts[1:])
    elif kind == "extra_prefix":
        out = rng.choice(("src", "lib", "app")) + "/" + path
    elif kind == "typo":
        stem = p.stem
        if len(stem) < 4:
            return None
        i = rng.randrange(1, len(stem) - 1)
        op = rng.choice(("swap", "drop", "add", "change"))
        letters = "abcdefghijklmnopqrstuvwxyz"
        if op == "swap" and stem[i] != stem[i + 1]:
            stem2 = stem[:i] + stem[i + 1] + stem[i] + stem[i + 2:]
        elif op == "drop":
            stem2 = stem[:i] + stem[i + 1:]
        elif op == "add":
            stem2 = stem[:i] + rng.choice(letters) + stem[i:]
        else:
            stem2 = stem[:i] + rng.choice([c for c in letters if c != stem[i]]) + stem[i + 1:]
        out = str(p.with_name(stem2 + p.suffix))
    elif kind == "plural":
        stem = p.stem
        if len(stem) < 3:
            return None
        stem2 = stem[:-1] if stem.endswith("s") else stem + "s"
        out = str(p.with_name(stem2 + p.suffix))
    elif kind == "sibling_dir":
        if len(parts) < 2:
            return None
        parent = str(p.parent)
        grand = str(p.parent.parent)
        sibs = sorted({str(PurePosixPath(e).parent) for e in existing
                       if str(PurePosixPath(e).parent.parent) == grand and str(PurePosixPath(e).parent) != parent})
        if not sibs:
            return None
        out = f"{rng.choice(sibs)}/{p.name}"
    elif kind == "case":
        stem = p.stem
        flipped = stem.lower() if stem != stem.lower() else (stem.upper() if len(stem) <= 6 else stem.capitalize())
        if flipped == stem:
            return None
        out = str(p.with_name(flipped + p.suffix))
    elif kind == "sep_swap":
        stem = p.stem
        if "_" in stem:
            stem2 = stem.replace("_", "-")
        elif "-" in stem:
            stem2 = stem.replace("-", "_")
        else:
            return None
        out = str(p.with_name(stem2 + p.suffix))
    elif kind == "two_typos":
        once = mutate(path, "typo", rng, existing)
        if not once:
            return None
        out = mutate(once, "typo", rng, existing | {path})
        if not out:
            return None
    elif kind == "dir_typo":
        dirs = [i for i, d in enumerate(parts[:-1]) if len(d) >= 4]
        if not dirs:
            return None
        i = rng.choice(dirs)
        d = parts[i]
        j = rng.randrange(1, len(d) - 1)
        parts[i] = d[:j] + d[j + 1:]
        out = "/".join(parts)
    elif kind == "no_ext":
        if not p.suffix:
            return None
        out = str(p.with_suffix(""))
    else:
        raise ValueError(kind)
    return out if out not in existing else None


def new_paths(files: list[str], n: int, rng: random.Random) -> list[str]:
    by_dir: dict[str, Counter] = {}
    for f in files:
        p = PurePosixPath(f)
        by_dir.setdefault(str(p.parent), Counter())[p.suffix] += 1
    dirs = sorted(d for d, c in by_dir.items() if sum(c.values()) >= 3)
    existing = set(files)
    out = []
    while len(out) < n and dirs:
        d = rng.choice(dirs)
        ext = by_dir[d].most_common(1)[0][0]
        a, b = rng.sample(WORDS, 2)
        name = rng.choice((f"{a}", f"{a}_{b}", f"test_{a}", f"{a}_{b}_utils"))
        path = (f"{name}{ext}" if d == "." else f"{d}/{name}{ext}")
        if path not in existing:
            out.append(path)
    return out


def run_tree(files: list[str], per_kind: int, seed: int) -> dict:
    rng = random.Random(seed)
    existing = set(files)
    res = {}
    for kind in (*KINDS, *HELD_OUT_KINDS, *FRESH_KINDS):
        order = files[:]
        rng.shuffle(order)
        c = Counter()
        t = 0.0
        for f in order:
            if c["n"] >= per_kind:
                break
            wrong = mutate(f, kind, rng, existing)
            if not wrong:
                continue
            c["n"] += 1
            c["ambiguous"] += sum(1 for g in files if PurePosixPath(g).name == PurePosixPath(f).name) > 1
            t0 = time.perf_counter()
            got = similar_paths(files, wrong, 3)
            t += time.perf_counter() - t0
            c["top1"] += bool(got) and got[0] == f
            c["top3"] += f in got
            c["any"] += bool(got)
        c["ms"] = 1000 * t / max(c["n"], 1)
        res[kind] = c
    c = Counter()
    for p in new_paths(files, per_kind, rng):
        c["n"] += 1
        c["read_hint"] += bool(similar_paths(files, p, 3))
        c["write_note"] += bool(similar_paths(files, p, 3, floor=0.85))
    res["new_file"] = c
    return res


def show(title: str, files: list[str], r: dict) -> None:
    print(f"{title}: {len(files)} files")
    print(f"  {'wrong path':<13}{'n':>5}  {'first':>7}  {'in top 3':>8}  {'any hint':>8}  {'same name elsewhere':>19}  {'ms':>6}")
    for kind in (*KINDS, *HELD_OUT_KINDS, *FRESH_KINDS):
        if kind == HELD_OUT_KINDS[0]:
            print("  held out (tuned on once):")
        if kind == FRESH_KINDS[0]:
            print("  fresh (never tuned on):")
        c = r[kind]
        n = max(c["n"], 1)
        print(f"  {kind:<13}{c['n']:>5}  {c['top1'] / n:>7.1%}  {c['top3'] / n:>8.1%}  {c['any'] / n:>8.1%}  "
              f"{c['ambiguous'] / n:>19.1%}  {c['ms']:>6.1f}")
    c = r["new_file"]
    n = max(c["n"], 1)
    print(f"  {'new file':<13}{c['n']:>5}  read_file miss with hints {c['read_hint'] / n:.1%}; "
          f"write_file near-duplicate note {c['write_note'] / n:.1%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-kind", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    for title, root in (("this repo", REPO), ("stdlib", Path(sysconfig.get_paths()["stdlib"]))):
        files = [f for f in list_files(root) if "site-packages" not in f and not f.endswith((".pyc",))]
        show(title, files, run_tree(files, a.per_kind, a.seed))


if __name__ == "__main__":
    main()
