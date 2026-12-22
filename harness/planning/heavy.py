"""Heavy mode: several independent attempts at the whole task, then one pick.

Sample-prune-select (ByteDance Trae Agent; "heavy" modes in Grok and Kimi): run N attempts in
separate copies of the workspace, drop the ones the task's own check rejects, and keep one. With
an executable verifier the pick is mechanical: the first attempt whose check passes, ties broken
by fewer steps. Without one (or when none passes) it falls back to the first attempt that
finished, else the one that ran longest. The chosen copy replaces the workspace.

In the default mode attempts run concurrently, so wall-clock time is the slowest attempt and cost is the sum. This is
an outer driver, not middleware: it wraps whole runs. `heavy_run` takes a factory so callers (the
CLI, the bench) decide how each attempt's model and clock are built.

Measured in harness/planning/bench/heavy.py on bugfix_hard as cost per solved task.
"""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass
class Attempt:
    index: int
    result: Any
    workspace: Path
    verified: bool | None = None
    note: str = ""
    extra: dict = field(default_factory=dict)


def pick(attempts: list[Attempt]) -> Attempt:
    passing = [a for a in attempts if a.verified]
    if passing:
        return min(passing, key=lambda a: (a.result.steps, a.index))
    finished = [a for a in attempts if a.result.finished]
    if finished:
        return finished[0]
    return max(attempts, key=lambda a: (a.result.steps, -a.index))


LESSONS_HEAD = ("[harness] An earlier attempt at this task did not succeed. You start again from the original "
                "files. What that attempt found (check it before relying on it):")


def abstract_attempts(attempts: list[Attempt], max_items: int = 12) -> str:
    """A short note from earlier attempts for a fresh retry (round 31, SAGE: a second attempt from a
    plan abstracted from the first, Salesforce arXiv 2511.05931). Built from the transcripts without
    a model call: the calls that failed (tool, arguments, first line of the error), the files each
    attempt wrote, and how it ended. Only facts the runs observed, no advice."""
    failed: list[str] = []
    wrote: list[str] = []
    ends: list[str] = []
    for a in attempts:
        msgs = getattr(a.result, "messages", None) or []
        calls = {c.id: c for m in msgs for c in getattr(m, "tool_calls", [])}
        for m in msgs:
            if m.role != "tool":
                continue
            c = calls.get(m.tool_call_id)
            if c is None:
                continue
            if m.meta.get("error"):
                # short one-line arguments only: an edit's old or new text copied into the note reads like
                # file contents the new attempt has not seen (round 31: that cost bugfix_hard runs)
                args = ", ".join(f"{k}={str(v)[:40]}" for k, v in list((c.args or {}).items())
                                 if "\n" not in str(v) and k not in ("content", "old_string", "new_string", "patch"))

                first = next((ln for ln in m.content.splitlines() if ln.strip()), "error")[:140]
                line = f"{c.name}({args}) -> {first}"
                if line not in failed:
                    failed.append(line)
            elif c.name in ("write_file", "edit_file", "apply_patch", "create_file") and (c.args or {}).get("path"):
                if c.args["path"] not in wrote:
                    wrote.append(str(c.args["path"]))
        r = a.result
        ends.append(f"attempt {a.index + 1}: " + ("finished, but the task's check failed" if r.finished
                                                  else f"stopped ({(r.error or 'unknown')[:80]})"))
    parts = [LESSONS_HEAD]
    if failed:
        parts.append("Calls that failed:\n" + "\n".join(f"- {x}" for x in failed[-max_items:]))
    if wrote:
        parts.append("Files it had changed (not kept): " + ", ".join(wrote[-max_items:]))
    parts.append("How it ended: " + "; ".join(ends))
    return "\n".join(parts)


def heavy_run(workspace: Path, n: int, run_one: Callable[..., tuple[Any, dict]],
              verify: Callable[[Path], tuple[bool, str]] | None = None,
              stop_on_pass: bool = False,
              hint_from: Callable[[list[Attempt]], str] | None = None) -> tuple[Attempt, list[Attempt]]:
    """Run `n` attempts on copies of `workspace`; copy the chosen one back and return it.

    run_one(k, ws_k) runs attempt k in ws_k and returns (RunResult, extra metrics).
    stop_on_pass: run attempts one after another and stop at the first that passes `verify`
    (retry mode: cheaper, but wall-clock is the sum of the attempts run).
    hint_from: called with the attempts so far before each later attempt; its text is passed as a
    third argument, run_one(k, ws_k, hint) (round 31, e.g. abstract_attempts)."""
    workspace = Path(workspace)
    root = Path(tempfile.mkdtemp(prefix="heavy-"))
    attempts: list[Attempt] = []
    try:
        for k in range(n):
            ws_k = root / f"a{k}"
            shutil.copytree(workspace, ws_k, symlinks=True)
            if hint_from is not None and k > 0:
                res, extra = run_one(k, ws_k, hint_from(attempts))
            else:
                res, extra = run_one(k, ws_k)
            a = Attempt(k, res, ws_k, extra=extra)
            if verify is not None:
                a.verified, a.note = verify(ws_k)
            attempts.append(a)
            if stop_on_pass and a.verified:
                break
        best = pick(attempts)
        for child in list(workspace.iterdir()):
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        for child in best.workspace.iterdir():
            dest = workspace / child.name
            if child.is_dir() and not child.is_symlink():
                shutil.copytree(child, dest, symlinks=True)
            else:
                shutil.copy2(child, dest, follow_symlinks=False)
        return best, attempts
    finally:
        shutil.rmtree(root, ignore_errors=True)
