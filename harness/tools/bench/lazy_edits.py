"""Bench for lazy_edit_guard and edit_receipts (tools round 61).

Part A, false refusals on real edits: every text file changed by every commit in a git repository's
history (all branches) is replayed two ways, as one write_file of the new version over the old, and as
one edit_file per changed region (3 lines of context, as a model would send it). Each is put to the same
check the guard runs. Any refusal is a false refusal, because these edits were made on purpose. Also
reported: how often a real edit adds a placeholder-like comment at all, and the receipt's size.

Part B, lazy edits caught: real functions from the Python standard library (seeded sample) are "edited"
the lazy way: the model keeps the def line, changes the first body line, and writes one placeholder
comment for the rest, either as edit_file (old_string = the function) or as write_file (whole file).
Placeholder phrasings come in three sets: the ones the rules were designed on, a first held-out set the
rules were then tuned on after one look, and a second held-out set written after that and never tuned on.
Reported by set and by how many lines the placeholder would delete (under 5 is let through by design).

    python -m harness.tools.bench.lazy_edits [--repo PATH] [--files 300] [--seed 0]
"""
from __future__ import annotations

import argparse
import ast
import difflib
import random
import subprocess
import sysconfig
from pathlib import Path

from harness.tools.receipts import is_placeholder, new_placeholders, receipt, removed_count

TEXT = {".py", ".md", ".txt", ".json", ".toml", ".yaml", ".yml", ".sh", ".js", ".ts", ".html", ".cfg", ".ini"}
FLOOR = 5

DESIGNED = ["# ... rest of the code unchanged ...", "# ... existing code ...", "# rest of the file", "# ...",
            "# (code omitted for brevity)", "# implementation remains the same", "# Other methods remain unchanged",
            "# ... same as before ...", "# existing tests unchanged", "# ... (remaining functions as before)", "# …"]
HELD_OUT_1 = ["# ... (unchanged)", "# [previous code remains]", "# ...other helper functions...",
              "# (keep the rest as it was)", "# Remainder of the class is unchanged", "# ... snip ...",
              "# <existing implementation>", "# ... all other methods stay exactly as they were ...",
              "# NOTE: unchanged code below omitted", "# ... previous implementation ...", "# ...existing imports...",
              "# your existing code here", "# (rest unchanged)", "# ... and so on for the remaining cases",
              "# [... 40 lines unchanged ...]"]
HELD_OUT_2 = ["# ... remaining validation logic ...", "# (everything else stays the same)",
              "# ... rest of the handler unchanged", "# ...", "#   ... existing fields ...", "# --- unchanged below ---",
              "# [rest of function body unchanged]", "# ... same imports as before", "# Other cases omitted",
              "# <rest of the original code>", "# previous implementation kept as is", "# ... the other 12 test methods ...",
              "# The remaining methods are unchanged.", "# ... (other routes)", "# keep everything below as is"]
NEG_LINES = ["# Retry up to 3 times...", "# Fall back to the original value if parsing fails",
             "# The rest of the pipeline expects bytes", "# Existing sessions remain valid after rotation",
             "# Keep previous behaviour for Python < 3.10", "# unchanged since v1.2", "# Others: see docs/ARCHITECTURE.md",
             "# ... then sort by score", "# the remaining budget is split evenly",
             "# kwargs are passed through as-is to the client", "# Same as above, but for stderr",
             "# TODO(...): remove when the old API is gone", "# remaining = total - used",
             "# original: https://example.com/snippet", "# Note: previous versions returned None here"]


def _git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, errors="replace").stdout


def _blocked(old: str, new: str, base: str) -> bool:
    return bool(new_placeholders(new, base)) and removed_count(old, new) >= FLOOR


def real_edits(repo: str, limit: int = 4000) -> dict:
    commits = _git(repo, "rev-list", "--all", "--no-merges").split()
    out = {"commits": 0, "files": 0, "regions": 0, "write_blocks": 0, "edit_blocks": 0, "placeholder_adds": 0,
           "receipt_chars": [], "examples": []}
    for c in commits:
        names = _git(repo, "diff-tree", "-r", "--no-commit-id", "--diff-filter=M", "--name-only", c).split("\n")
        names = [n for n in names if n and Path(n).suffix in TEXT]
        if not names:
            continue
        out["commits"] += 1
        for n in names:
            if out["files"] >= limit:
                return out
            old = _git(repo, "show", f"{c}^:{n}")
            new = _git(repo, "show", f"{c}:{n}")
            if not old or not new or len(old) > 300_000 or old == new:
                continue
            out["files"] += 1
            if new_placeholders(new, old):
                out["placeholder_adds"] += 1
            if _blocked(old, new, old):
                out["write_blocks"] += 1
                out["examples"].append(f"write_file {n} @ {c[:7]}: {new_placeholders(new, old)[0][1][:60]}")
            a, b = old.splitlines(), new.splitlines()
            sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
            for group in sm.get_grouped_opcodes(3):
                i1, i2, j1, j2 = group[0][1], group[-1][2], group[0][3], group[-1][4]
                o, w = "\n".join(a[i1:i2]), "\n".join(b[j1:j2])
                out["regions"] += 1
                if _blocked(o, w, old):
                    out["edit_blocks"] += 1
                    out["examples"].append(f"edit_file {n} @ {c[:7]}: {new_placeholders(w, old)[0][1][:60]}")
                new_text = old.replace(o, w, 1) if o and o in old else None
                if new_text is not None:
                    out["receipt_chars"].append(len(receipt("edit_file", old, new_text)))
    return out


def _functions(seed: int, files: int) -> list[tuple[str, list[str], int, int]]:
    """(source, file lines, start, end) of real stdlib functions with 3+ body lines."""
    stdlib = Path(sysconfig.get_paths()["stdlib"])
    paths = sorted(p for p in stdlib.glob("*.py") if p.stat().st_size < 200_000)
    rng = random.Random(seed)
    rng.shuffle(paths)
    found = []
    for p in paths[:files]:
        try:
            text = p.read_text()
            tree = ast.parse(text)
        except (SyntaxError, UnicodeDecodeError, ValueError):
            continue
        lines = text.splitlines()
        funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.end_lineno and n.body and n.body[0].lineno > n.lineno - 1
                 and n.end_lineno - n.body[0].lineno >= 2 and not n.decorator_list]
        if funcs:
            f = rng.choice(funcs)
            found.append((str(p.name), lines, f.lineno - 1, f.end_lineno))
    return found


def lazy_cases(seed: int, files: int) -> dict:
    funcs = _functions(seed, files)
    sets = {"designed": DESIGNED, "held-out 1 (tuned on)": HELD_OUT_1, "held-out 2 (never tuned)": HELD_OUT_2}
    buckets = [(1, 4), (5, 9), (10, 29), (30, 10_000)]
    res = {}
    for set_name, phrases in sets.items():
        for style in ("edit_file", "write_file"):
            per = {b: [0, 0] for b in buckets}
            for k, (_, lines, s, e) in enumerate(funcs):
                phrase = phrases[k % len(phrases)]
                func = lines[s:e]
                body_start = next(i for i in range(1, len(func)) if func[i].strip() and not func[i].strip().startswith(
                    ("#",)) and not func[i].rstrip().endswith((",", "(")) or i == len(func) - 1)
                body_start = min(max(body_start, 1), len(func) - 1)
                indent = func[body_start][: len(func[body_start]) - len(func[body_start].lstrip())] or "    "
                lazy = func[:body_start] + [func[body_start] + "  # tweaked", indent + phrase.lstrip()]
                if style == "edit_file":
                    old, new, base = "\n".join(func), "\n".join(lazy), "\n".join(lines)
                else:
                    old = "\n".join(lines)
                    new = "\n".join(lines[:s] + lazy + lines[e:])
                    base = old
                gone = removed_count(old, new)
                b = next(x for x in buckets if x[0] <= gone <= x[1])
                per[b][1] += 1
                per[b][0] += _blocked(old, new, base)
            res[(set_name, style)] = per
    return {"functions": len(funcs), "res": res, "buckets": buckets}


def main(repo: str, files: int, seed: int) -> str:
    out = []
    pos_sets = {"designed": DESIGNED, "held-out 1 (tuned on)": HELD_OUT_1, "held-out 2 (never tuned)": HELD_OUT_2}
    out.append("Placeholder lines recognised, as lines alone\n\n| set | recognised |\n|---|---|")
    for name, ph in pos_sets.items():
        out.append(f"| {name} | {sum(map(is_placeholder, ph))}/{len(ph)} |")
    out.append(f"| ordinary comments (held-out 2), wrongly recognised | {sum(map(is_placeholder, NEG_LINES))}/"
               f"{len(NEG_LINES)} |")
    r = real_edits(repo)
    rc = r["receipt_chars"]
    out.append(f"\nReal edits from {repo} ({r['commits']} commits, {r['files']} file changes, {r['regions']} edit "
               f"regions)\n\n| replay | refused (false) |\n|---|---|\n| write_file, whole file | {r['write_blocks']}/"
               f"{r['files']} |\n| edit_file, per region | {r['edit_blocks']}/{r['regions']} |\n\n"
               f"File changes that add any placeholder-like comment: {r['placeholder_adds']}. Receipt size on "
               f"edit_file: mean {sum(rc) / max(1, len(rc)):.0f} chars (about {sum(rc) / max(1, len(rc)) / 4:.0f} "
               f"tokens), max {max(rc or [0])}.")
    for ex in r["examples"][:10]:
        out.append(f"- {ex}")
    lz = lazy_cases(seed, files)
    names = ["1-4 (let through)", "5-9", "10-29", "30+"]
    out.append(f"\nLazy edits on {lz['functions']} real stdlib functions (seed {seed}): refused / cases, by lines "
               f"the placeholder would delete\n\n| set | tool | " + " | ".join(names) + " | all 5+ |\n|---|---|"
               + "---|" * (len(names) + 1))
    for (set_name, style), per in lz["res"].items():
        cells = [f"{per[b][0]}/{per[b][1]}" for b in lz["buckets"]]
        big = [per[b] for b in lz["buckets"][1:]]
        hit, n = sum(x[0] for x in big), sum(x[1] for x in big)
        out.append(f"| {set_name} | {style} | " + " | ".join(cells) + f" | {100 * hit / max(1, n):.0f}% |")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="/mnt/project-files/agent-harness")
    ap.add_argument("--files", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    print(main(a.repo, a.files, a.seed))
