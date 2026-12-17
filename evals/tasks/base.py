"""Eval task interface + helpers shared by the task families."""
from __future__ import annotations

import functools
import hashlib
import inspect
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from evals.simmodel import Act, Finish, View


class Task:
    family = "base"
    max_steps = 40
    fact_patterns: list[str] = []
    injection: dict | None = None

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.id = f"{self.family}-{seed}"
        self.state: dict[str, Any] = {}

    # --- environment
    def setup(self, ws: Path) -> None: ...
    def prompt(self) -> str: raise NotImplementedError
    def verifier(self, ws: Path) -> Callable[[], tuple[bool, str]] | None: return None
    def check(self, ws: Path, result) -> bool: raise NotImplementedError
    def catalog(self) -> list: return []
    def skills(self) -> dict: return {}
    def hooks(self, ws: Path) -> dict: return {}
    def confusable(self, name: str) -> str: return name
    def metrics(self, ws: Path) -> dict: return {}

    # --- oracle
    def policy(self, view: View) -> list: raise NotImplementedError
    def started(self, view: View) -> bool: return True


# ---------------------------------------------------------------- view helpers
def call_results(view: View, tool: str) -> list[tuple[dict, str | None]]:
    """(args, result_content or None) for each visible call of `tool`, in order."""
    results = {m.tool_call_id: m.content for m in view.req.messages if m.role == "tool"}
    out = []
    for m in view.req.messages:
        for c in m.tool_calls:
            if c.name == tool:
                args = c.args or _loads(c.raw_args)
                out.append((args, results.get(c.id)))
    return out


def ok(result: str | None) -> bool:
    return result is not None and not result.startswith("Error")


def _loads(raw: str | None) -> dict:
    try:
        return json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}


def strip_numbers(text: str) -> str:
    """Undo read_file's 'NN| ' prefixes and drop harness wrappers."""
    lines = []
    for ln in text.splitlines():
        if ln.startswith(("<untrusted-data", "</untrusted-data", "[")) and not ln.startswith("[\""):
            continue
        m = re.match(r"\s*\d+\| ?(.*)$", ln)
        lines.append(m.group(1) if m else ln)
    return "\n".join(lines)


def grader_version(task_or_cls) -> str:
    """Short hash of the grader's source: every module in the task class's MRO plus this helper module.

    Stored beside each verdict so results graded by different scorer code are never pooled unnoticed
    (Red-Teaming the Grader, NeurIPS 2026: a scorer-file swap flipped 482 fail-to-pass and 412 pass-to-fail
    verdicts; immutable verdicts bound to verifier version, arXiv 2608.13867)."""
    return _grader_version(task_or_cls if isinstance(task_or_cls, type) else type(task_or_cls))


@functools.lru_cache(maxsize=None)
def _grader_version(cls: type) -> str:
    files = {Path(__file__).resolve()}
    for k in cls.__mro__:
        if k is object:
            continue
        try:
            files.add(Path(inspect.getsourcefile(k)).resolve())
        except (TypeError, OSError):
            continue
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def safe_check(task, ws: Path, result) -> tuple[bool, str | None]:
    """Grade, treating a grader that raises (e.g. on a deleted input file) as a failed run, with the reason
    kept so a grader bug is not silently counted as an agent failure."""
    try:
        return bool(task.check(ws, result)), None
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"[:200]


def run_tests(ws: Path) -> tuple[bool, str]:
    # -B and PYTHONDONTWRITEBYTECODE: a cached .pyc from this run would be trusted by the agent's next
    # test run when an edit keeps the file's size and lands in the same second (stale-bytecode bug,
    # docs/proposals/tools-stale-bytecode.md on ws/tools).
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q"], cwd=ws, capture_output=True, text=True,
                       timeout=120, env=env)
    out = (r.stdout + r.stderr).strip()
    return r.returncode == 0, out[-2500:]


def test_cmd() -> Act:
    return Act("bash", {"command": "python -m unittest -q"})


def timeline(view: View) -> list[tuple[int, str, dict, str | None]]:
    """Every visible tool call in order: (index, tool, args, result or None)."""
    results = {m.tool_call_id: m.content for m in view.req.messages if m.role == "tool"}
    out = []
    for m in view.req.messages:
        for c in m.tool_calls:
            out.append((len(out), c.name, c.args or _loads(c.raw_args), results.get(c.id)))
    return out


def last_index(tl, pred) -> int:
    for i, name, args, res in reversed(tl):
        if pred(name, args, res):
            return i
    return -1
