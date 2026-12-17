"""Near-miss paths: name the file the model probably meant (tools round 57).

A study of repository-scale coding (arXiv 2608.16630, "The Working Set of a Coding Agent")
found agents that cannot find a file they need sometimes create it instead (Haiku fabricated
the missing file in 3 of 8 trials) and recommends that a missing read come back as a clear
error. Ours already does, but it only says "use list_dir or grep" (a step spent searching),
and edit_file's error says "use write_file to create a new file", which points the model at
exactly that fabrication when it only got the directory or one letter wrong.

With the flag on:
  * read_file, edit_file and apply_patch on a path that does not exist: the error names up to
    3 existing paths it was probably meant to be (same file name in another directory, a
    missing or extra leading directory, a one-letter slip, another extension), and edit_file's
    "create it" hint is dropped when there is a close match.
  * write_file that creates a new file: when an existing file is a very close match, a note
    says so, and adds that the model looked for this path earlier if it did (the write stays).

Extras: path_hints.max_files (20000) caps the workspace scan; path_hints.max (3).
Measured by harness/tools/bench/path_hints.py.
"""
from __future__ import annotations

import difflib
import os
import threading
from pathlib import PurePosixPath

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("missing_path_hints", "When read_file, edit_file or apply_patch get a path that does not exist, "
                     "name the existing files it was probably meant to be (other directory, missing prefix, typo, "
                     "extension); note when write_file creates a near-duplicate of an existing file", area="tools")

READERS = ("read_file", "edit_file", "apply_patch")
NOT_FOUND = "File not found: "
SKIP_DIRS = {".git", "__pycache__", ".harness", "node_modules", ".venv", "venv", ".tox", ".mypy_cache"}
_EXT_FAMILY = [{".yml", ".yaml"}, {".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs"}, {".md", ".rst", ".txt"},
               {".json", ".jsonc", ".json5"}, {".cfg", ".ini", ".toml"}, {".htm", ".html"}, {".jpg", ".jpeg"}]


def list_files(root, max_files: int = 20000) -> list[str]:
    out: list[str] = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
        rel = os.path.relpath(dp, root)
        for fn in sorted(fns):
            out.append(fn if rel == "." else f"{rel}/{fn}".replace(os.sep, "/"))
            if len(out) >= max_files:
                return out
    return out


def _one_edit(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    s, l_ = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(s) and s[i] == l_[i]:
        i += 1
    return s[i:] == l_[i + 1:]


def _norm(stem: str) -> str:
    return stem.lower().replace("-", "_")


def _dl(a: str, b: str, cap: int = 3) -> int:
    """Damerau-Levenshtein distance (adjacent swaps count once), capped."""
    if abs(len(a) - len(b)) >= cap:
        return cap
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if prev2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        prev2, prev = prev, cur
    return min(prev[-1], cap)


def _same_family(e1: str, e2: str) -> bool:
    return e1 != e2 and any(e1 in f and e2 in f for f in _EXT_FAMILY)


def score(want: str, have: str) -> float:
    """How likely `have` (an existing relative path) is what `want` meant. 0 = not a candidate."""
    w, h = PurePosixPath(want), PurePosixPath(have)
    if want == have:
        return 0.0
    wp, hp = w.parts, h.parts
    # a missing or extra leading directory: src/app/x.py for app/x.py, or the other way round
    if len(hp) > len(wp) and hp[-len(wp):] == wp:
        return 1.0 - 0.02 * (len(hp) - len(wp))
    if len(wp) > len(hp) and wp[-len(hp):] == hp and len(hp) >= 2:
        return 0.95 - 0.02 * (len(wp) - len(hp))
    same_dir = w.parent == h.parent
    if not w.suffix and h.suffix and h.stem == w.name:
        return 0.9 if same_dir else 0.7  # extension left off: harness/tools/fs for harness/tools/fs.py
    if w.suffix == h.suffix and _norm(w.stem) == _norm(h.stem) and w.stem != h.stem:
        return 0.92 if same_dir else 0.8  # README.md for readme.md, my-file for my_file
    if w.name == h.name:  # right file name, wrong directory
        common = len(set(w.parent.parts) & set(h.parent.parts))
        return 0.85 + 0.02 * min(common, 4) - 0.01 * abs(len(wp) - len(hp))
    if w.stem == h.stem and (same_dir or len(wp) == 1) and _same_family(w.suffix, h.suffix):
        return 0.9 if same_dir else 0.75
    if same_dir and w.suffix == h.suffix and len(w.stem) >= 3 and _one_edit(w.stem.lower(), h.stem.lower()):
        return 0.88
    if same_dir and w.suffix == h.suffix and (w.stem.rstrip("s") == h.stem.rstrip("s")) and w.stem != h.stem:
        return 0.86  # plural slip: util/utils
    if w.suffix == h.suffix and len(w.stem) >= 4 and (_one_edit(w.stem.lower(), h.stem.lower())
                                                     or w.stem.lower() == h.stem.lower()):
        return 0.7  # typo and wrong directory
    if same_dir and w.suffix == h.suffix:
        if len(w.stem) >= 6 and _dl(_norm(w.stem), _norm(h.stem)) <= 2:
            return 0.65  # two slips in a longer name
        r = difflib.SequenceMatcher(None, w.stem.lower(), h.stem.lower()).ratio()
        if r >= 0.85 and len(w.stem) >= 6:
            return 0.6 + 0.2 * (r - 0.85) / 0.15
    return 0.0


def similar_paths(files: list[str], want: str, k: int = 3, floor: float = 0.6) -> list[str]:
    want = want.replace("\\", "/")
    while want.startswith("./"):
        want = want[2:]
    scored = [(score(want, f), f) for f in files]
    scored = [x for x in scored if x[0] >= floor]
    scored.sort(key=lambda x: (-x[0], len(x[1]), x[1]))
    return [f for _, f in scored[:k]]


@register(FLAG)
class MissingPathHints(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.missing_reads: set[str] = set()
        self.new_writes: dict[str, str] = {}
        self.lock = threading.Lock()

    def _files(self, agent) -> list[str]:
        return list_files(agent.ctx.workspace, int(agent.config.extra.get("path_hints.max_files", 20000)))

    def _rel(self, agent, raw: str) -> str | None:
        try:
            p = agent.ctx.resolve(raw)
            return str(p.resolve().relative_to(agent.ctx.workspace.resolve())).replace(os.sep, "/")
        except Exception:
            return None

    def before_tool(self, agent, call):
        if call.name == "write_file" and isinstance(call.args, dict) and isinstance(call.args.get("path"), str):
            rel = self._rel(agent, call.args["path"])
            if rel is not None and not (agent.ctx.workspace / rel).exists():
                with self.lock:
                    self.new_writes[call.id] = rel
        return None

    def after_tool(self, agent, call, out, is_error):
        k = int(agent.config.extra.get("path_hints.max", 3))
        if call.name in READERS and is_error and out and NOT_FOUND in out.splitlines()[0]:
            raw = (call.args or {}).get("path", "") if isinstance(call.args, dict) else ""
            rel = self._rel(agent, raw) if isinstance(raw, str) and raw else None
            if rel is None:
                return None
            with self.lock:
                self.missing_reads.add(rel)
            near = similar_paths(self._files(agent), rel, k)
            self._bump(agent, "path_hint_misses")
            if not near:
                return None
            self._bump(agent, "path_hint_suggested")
            first = out.splitlines()[0]
            listed = ", ".join(near)
            hint = (f"Did you mean {listed}? " if len(near) == 1 else f"Close matches: {listed}. ")
            if call.name == "edit_file":
                hint += "Edit the existing file rather than creating a new one, unless a new file is what you want."
            else:
                hint += "Use list_dir or grep if none of these is it."
            return f"{first}\n{hint}"
        if call.name == "write_file":
            with self.lock:
                rel = self.new_writes.pop(call.id, None)
                was_missing = rel in self.missing_reads if rel else False
            if rel is None or is_error:
                return None
            near = [f for f in similar_paths(self._files(agent), rel, k, floor=0.85) if f != rel]
            if not near:  # a new file after a missing read is often just what was asked; say nothing
                return None
            self._bump(agent, "path_hint_new_file_notes")
            parts = []
            if near:
                parts.append(f"an existing file has a very similar path: {', '.join(near)}")
            if was_missing:
                parts.append("you looked for this path earlier and it was missing")
            note = (f"\n[path] Created {rel} as a new file, but " + " and ".join(parts) +
                    ". If the task meant an existing file, change that one and remove this one.")
            return (out or "") + note
        return None

    @staticmethod
    def _bump(agent, key: str, n: int = 1) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + n
