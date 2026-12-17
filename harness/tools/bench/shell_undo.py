"""How often can a bash mistake be taken back, and what does each way back cost? (tools round 69)

Each scenario copies a real repository's tracked files into a fresh workspace, commits them (so git is there
to fall back on), makes a little uncommitted work in three .py files (as an agent mid-task would have), then
runs one command of a kind agents get wrong:

  sed_global   sed -i 's/\\bself\\b/cls/g' over five .py files (one may hold uncommitted work)
  rm_file      rm of one .py file
  rm_dir       rm -rf of a source directory
  truncate     grep x F > F (the shell empties F before grep reads it)
  checkout     git checkout -- . (throws away uncommitted work)
  mv           mv F to a new name
  codegen      cp -r of a directory into out/
  retab        sed -i 's/    /\\t/g' over three files

and then tries each way back on a copy, checking that every file is byte-for-byte as before the command:

  inverse   the command a model would send to reverse it (sed back, mv back, rm -rf out, ...); none exists
            for rm, truncate or checkout
  checkout  git checkout -- <changed tracked files> plus git clean of files the command made: right only
            when none of the changed files held uncommitted work
  retype    write_file of every changed file's earlier text: always right if all of it is still in
            context, counted for its cost (and the rm_dir/checkout cases are files the model may never have read)
  undo      this round's undo_edit() with no path, run for real through an Agent

Also reported: what the snapshots cost per bash call (median, p95, first) on each repository.

    python -m harness.tools.bench.shell_undo [--repo PATH ...] [--variants 4] [--seed 0]
"""
from __future__ import annotations

import argparse
import itertools
import random
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import undo as u
from harness.types import ToolCall

ROOT = Path(__file__).resolve().parents[3]
KINDS = ["sed_global", "rm_file", "rm_dir", "truncate", "checkout", "mv", "codegen", "retab"]
WAYS = ["inverse", "checkout", "retype", "undo"]
_ids = itertools.count()


def sh(cmd: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "-c", cmd], cwd=cwd, capture_output=True, text=True)


def files(ws: Path) -> dict[str, bytes]:
    out = {}
    for p in ws.rglob("*"):
        rel = p.relative_to(ws)
        if rel.parts[0] in (".git", ".harness") or "__pycache__" in rel.parts or not p.is_file():
            continue
        out[str(rel)] = p.read_bytes()
    return out


def make_ws(repo: Path, rng: random.Random) -> tuple[Path, list[str]]:
    ws = Path(tempfile.mkdtemp(prefix="shundo-"))
    tracked = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True,
                             text=True).stdout.split("\0")
    for rel in filter(None, tracked):
        src = repo / rel
        if src.is_file() and not src.is_symlink():
            dst = ws / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    sh("git init -q && git add -A && git -c user.email=b@x -c user.name=b commit -qm base", ws)
    py = sorted(str(p.relative_to(ws)) for p in ws.rglob("*.py") if ".git" not in p.parts and p.stat().st_size > 200)
    dirty = rng.sample(py, 3)
    for i, rel in enumerate(dirty):  # uncommitted work: a changed line and an added one
        p = ws / rel
        lines = p.read_text().splitlines(keepends=True)
        k = rng.randrange(len(lines))
        lines.insert(k, f"# work in progress {i}\n")
        p.write_text("".join(lines))
    return ws, py


def command(kind: str, ws: Path, py: list[str], rng: random.Random) -> tuple[str, str | None]:
    """(the mistaken command, the inverse a model would send or None)."""
    dirs = sorted({str(Path(p).parent) for p in py if str(Path(p).parent) != "."})
    if kind == "sed_global":
        fs = " ".join(rng.sample(py, 5))
        return f"sed -i 's/\\bself\\b/cls/g' {fs}", f"sed -i 's/\\bcls\\b/self/g' {fs}"
    if kind == "rm_file":
        return f"rm {rng.choice(py)}", None
    if kind == "rm_dir":
        return f"rm -rf {rng.choice(dirs)}", None
    if kind == "truncate":
        f = rng.choice(py)
        return f"grep -v TODO {f} > {f}", None
    if kind == "checkout":
        return "git checkout -- .", None
    if kind == "mv":
        f = rng.choice(py)
        g = str(Path(f).with_name("renamed_" + Path(f).name))
        return f"mv {f} {g}", f"mv {g} {f}"
    if kind == "codegen":
        d = rng.choice(dirs)
        return f"mkdir -p out && cp -r {d} out/", "rm -rf out"
    if kind == "retab":
        fs = " ".join(rng.sample(py, 3))
        return f"sed -i 's/    /\\t/g' {fs}", f"sed -i 's/\\t/    /g' {fs}"
    raise ValueError(kind)


def changed(before: dict[str, bytes], after: dict[str, bytes]) -> tuple[list[str], list[str]]:
    """(paths whose earlier text must come back, paths the command made)."""
    back = sorted(k for k in before if after.get(k) != before[k])
    made = sorted(k for k in after if k not in before)
    return back, made


def copy(ws: Path) -> Path:
    dst = Path(tempfile.mkdtemp(prefix="shundo-way-"))
    shutil.copytree(ws, dst, symlinks=True, dirs_exist_ok=True)
    return dst


def run(repos: list[Path], variants: int, seed: int) -> dict:
    rng = random.Random(seed)
    res = {}
    for repo in repos:
        stats = {k: {w: [0, 0, 0] for w in WAYS} for k in KINDS}  # exact, tried, chars
        snaps, firsts = [], []
        for kind, _ in itertools.product(KINDS, range(variants)):
            ws, py = make_ws(repo, rng)
            try:
                cmd, inverse = command(kind, ws, py, rng)
                a = Agent(ScriptedModel([]), ws, HarnessConfig.full(), clock=SimClock())
                t0 = time.perf_counter()
                a._execute_call(ToolCall(f"w{next(_ids)}", "bash", {"command": "true"}))  # first snapshot
                firsts.append(a.stats.get("edit_undo_snapshot_ms", 0))
                before = files(ws)
                ms0, n0 = a.stats.get("edit_undo_snapshot_ms", 0), a.stats.get("edit_undo_snapshots", 0)
                a._execute_call(ToolCall(f"w{next(_ids)}", "bash", {"command": cmd}))
                n = a.stats.get("edit_undo_snapshots", 0) - n0
                snaps.append((a.stats.get("edit_undo_snapshot_ms", 0) - ms0) / max(n, 1))
                after = files(ws)
                back, made = changed(before, after)
                if not back and not made:
                    continue  # the command changed nothing here
                head = {k: v for k, v in files_at_head(ws).items()}
                # inverse
                st = stats[kind]["inverse"]
                st[1] += 1
                if inverse:
                    w = copy(ws)
                    sh(inverse, w)
                    st[0] += files(w) == before
                    st[2] += len(inverse)
                    shutil.rmtree(w, True)
                # checkout of changed tracked files plus clean of new ones
                st = stats[kind]["checkout"]
                st[1] += 1
                tracked = [k for k in back if k in head]
                if tracked or made:
                    w = copy(ws)
                    if tracked:
                        subprocess.run(["git", "checkout", "--", *tracked], cwd=w, capture_output=True)
                    for k in made:
                        (w / k).unlink(missing_ok=True)
                    sh("find . -path ./.git -prune -o -type d -empty -print | xargs -r rmdir 2>/dev/null; true", w)
                    st[0] += files(w) == before
                    st[2] += len("git checkout -- " + " ".join(tracked)) + sum(len(k) + 4 for k in made)
                    shutil.rmtree(w, True)
                # retype: every changed file's earlier text, plus an rm for each new file
                st = stats[kind]["retype"]
                st[1] += 1
                st[0] += 1
                st[2] += sum(len(before[k]) + len(k) for k in back) + sum(len(k) + 4 for k in made)
                # undo, for real
                st = stats[kind]["undo"]
                st[1] += 1
                _, out, err = a._execute_call(ToolCall(f"w{next(_ids)}", "undo_edit", {}))
                st[0] += (not err) and files(ws) == before
                st[2] += len("undo_edit{}")
                del t0
            finally:
                shutil.rmtree(ws, True)
        res[str(repo)] = {"stats": stats, "snap_ms": snaps, "first_ms": firsts}
    return res


def files_at_head(ws: Path) -> dict[str, bytes]:
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ws, capture_output=True, text=True).stdout.split("\0")
    return {n: b"" for n in names if n}


def report(res: dict) -> str:
    lines = []
    for repo, r in res.items():
        lines.append(f"\n{repo}")
        lines.append(f"{'kind':<11}" + "".join(f"{w:>16}" for w in WAYS))
        tot = {w: [0, 0, 0] for w in WAYS}
        for kind, row in r["stats"].items():
            cells = []
            for w in WAYS:
                e, t, c = row[w]
                for i, v in enumerate((e, t, c)):
                    tot[w][i] += v
                cells.append(f"{e}/{t} {c // max(t, 1):>6}c" if t else "-")
            lines.append(f"{kind:<11}" + "".join(f"{x:>16}" for x in cells))
        lines.append(f"{'all':<11}" + "".join(
            f"{100 * e / max(t, 1):>7.1f}% {c // max(t, 1):>6}c" for e, t, c in (tot[w] for w in WAYS)))
        s = sorted(r["snap_ms"])
        if s:
            p95 = s[min(len(s) - 1, int(0.95 * len(s)))]
            lines.append(f"snapshot per bash call: median {statistics.median(s):.1f} ms, p95 {p95:.1f} ms; "
                         f"first snapshot median {statistics.median(r['first_ms']):.0f} ms")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", action="append", type=Path)
    ap.add_argument("--variants", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    print(report(run(a.repo or [ROOT], a.variants, a.seed)))


if __name__ == "__main__":
    main()
