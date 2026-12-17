"""How often do the cheap ways to take back an edit fail, and what do they cost? (tools round 68)

Replays real edits: for each commit in a repository's history (default: this one) and each .py file it
changed, the change is split into hunks (difflib), and the hunks are applied one at a time as edit_file calls
(old block -> new block, with a line of context added until the old text is unique, as a careful model would).
After every edit, each way back to the text before it is tried on a copy:

  inverse     edit_file(old_string=new block, new_string=old block): what models usually send. Fails when the
              new block is empty (a pure deletion) or not unique in the file.
  inverse+ctx the same with surrounding lines added until unique (needs the model to remember the context
              exactly); always possible, counted for its cost.
  retype      write_file with the whole earlier text.
  checkout    git checkout of the file: right only for the first edit to the file in the session, else it also
              throws away the earlier edits.
  undo_edit   this round's tool, run for real through an Agent (edit_file, then undo_edit, then compare).

Output: exact-restore rate and model output characters per way back (the call's arguments).

    python -m harness.tools.bench.edit_undo [--repo PATH] [--commits 150] [--max-files 400]
"""
from __future__ import annotations

import argparse
import difflib
import itertools
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools.bench.edit_xref import Blobs, git
from harness.types import ToolCall

ROOT = Path(__file__).resolve().parents[3]
_ids = itertools.count()


def hunks(old: str, new: str) -> list[tuple[str, str]]:
    """(old block, new block) pairs, top to bottom, each as text with line ends."""
    a, b = old.splitlines(keepends=True), new.splitlines(keepends=True)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            out.append(("".join(a[i1:i2]), "".join(b[j1:j2]), i1, j1))
    return out


def with_context(text: str, start: int, block: str) -> tuple[str, int, int]:
    """Grow `block` (which starts at character `start` of text) by whole lines until it is unique and
    non-empty. Returns (old_string, chars added before, chars added after)."""
    lines = text.splitlines(keepends=True)
    offs = list(itertools.accumulate([0] + [len(x) for x in lines]))
    li = next((i for i, o in enumerate(offs) if o >= start), len(lines))
    lj = li + len(block.splitlines(keepends=True))
    for k in range(0, len(lines) + 1):
        s, e = max(0, li - k), min(len(lines), lj + k)
        cand = "".join(lines[s:e])
        if cand and text.count(cand) == 1:
            return cand, offs[li] - offs[s], offs[e] - offs[lj] if lj <= len(lines) else 0
    return text, 0, 0


def episodes(repo: Path, commits: int, max_files: int):
    revs = git(repo, "log", "--format=%H", f"-{commits}", "--no-merges").decode().split()
    blobs = Blobs(repo)
    n = 0
    try:
        for rev in revs:
            for line in git(repo, "diff-tree", "-r", "--no-commit-id", "-M", rev).decode(errors="replace").splitlines():
                meta, path = line.split("\t", 1)
                _, _, a, b, status = meta.split()
                if not path.endswith(".py") or status[0] != "M":
                    continue
                old, new = blobs.get(a), blobs.get(b)
                if old == new or len(old) > 200_000:
                    continue
                yield rev[:8], path.split("\t")[-1], old, new
                n += 1
                if n >= max_files:
                    return
    finally:
        blobs.close()


def run(repo: Path, commits: int, max_files: int) -> dict:
    stats = {k: {"ok": 0, "n": 0, "chars": 0} for k in ("inverse", "inverse+ctx", "retype", "checkout", "undo_edit")}
    edits = deletions = 0
    ws = Path(tempfile.mkdtemp())
    cfg = HarnessConfig.full().without("edit_diagnostics", "edit_xref", "lazy_edit_guard")
    cfg = replace(cfg, edit_lint=False)
    try:
        for _, path, old, new in episodes(repo, commits, max_files):
            f = ws / "f.py"
            f.write_text(old)
            agent = Agent(ScriptedModel([]), ws, cfg, clock=SimClock())
            agent._execute_call(ToolCall(f"r{next(_ids)}", "read_file", {"path": "f.py"}))
            cur, first = old, True
            # apply hunks bottom-up so earlier offsets stay valid against `cur`
            shift = 0
            for ob, nb, i1, _ in hunks(old, new):
                lines = cur.splitlines(keepends=True)
                start = sum(len(x) for x in lines[:i1 + shift])
                o_str, pre, post = with_context(cur, start, ob)
                n_str = o_str[:pre] + nb + o_str[pre + len(ob):]
                if cur.count(o_str) != 1:
                    break
                nxt = cur.replace(o_str, n_str, 1)
                _, out, err = agent._execute_call(ToolCall(f"e{next(_ids)}", "edit_file",
                                                           {"path": "f.py", "old_string": o_str, "new_string": n_str}))
                if err or f.read_text() != nxt:
                    break
                edits += 1
                deletions += nb == ""
                # inverse: old_string = new block, new_string = old block
                s = stats["inverse"]
                s["n"] += 1
                s["chars"] += len(nb) + len(ob)
                if nb and nxt.count(nb) == 1 and nxt.replace(nb, ob, 1) == cur:
                    s["ok"] += 1
                # inverse with context
                s = stats["inverse+ctx"]
                s["n"] += 1
                pos = cur.index(o_str)  # the edit's own place (n_str may also occur elsewhere)
                o2, p2, q2 = with_context(nxt, pos + pre, nb)
                s["chars"] += len(o2) * 2 - len(nb) + len(ob)
                if nxt.count(o2) == 1 and nxt.replace(o2, o2[:p2] + ob + o2[p2 + len(nb):], 1) == cur:
                    s["ok"] += 1
                s = stats["retype"]
                s["n"] += 1
                s["chars"] += len(cur)
                s["ok"] += 1
                s = stats["checkout"]
                s["n"] += 1
                s["chars"] += len(f"git checkout -- {path}")
                s["ok"] += first
                # undo_edit for real, then redo the edit to continue
                s = stats["undo_edit"]
                s["n"] += 1
                s["chars"] += len('{"path": "f.py"}')
                _, out, err = agent._execute_call(ToolCall(f"u{next(_ids)}", "undo_edit", {"path": "f.py"}))
                if not err and f.read_text() == cur:
                    s["ok"] += 1
                agent._execute_call(ToolCall(f"e{next(_ids)}", "edit_file",
                                             {"path": "f.py", "old_string": o_str, "new_string": n_str}))
                if f.read_text() != nxt:
                    break
                shift += len(nb.splitlines(keepends=True)) - len(ob.splitlines(keepends=True))
                cur, first = nxt, False
    finally:
        shutil.rmtree(ws, ignore_errors=True)
    return {"edits": edits, "deletions": deletions, "ways": stats}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--commits", type=int, default=150)
    ap.add_argument("--max-files", type=int, default=400)
    a = ap.parse_args()
    r = run(Path(a.repo), a.commits, a.max_files)
    print(f"{r['edits']} real edits replayed ({r['deletions']} pure deletions)")
    print(f"{'way back':<13}{'exact restore':>15}{'chars per undo':>16}")
    for k, v in r["ways"].items():
        print(f"{k:<13}{100 * v['ok'] / max(v['n'], 1):>14.1f}%{v['chars'] / max(v['n'], 1):>16.0f}")


if __name__ == "__main__":
    main()
