"""bash tool. Commands are screened by the permission policy when `permissions` is on."""
from __future__ import annotations

import atexit
import os
import re
import signal
import tempfile
import subprocess
import sys
import time
from typing import Any

from ..config import register_flag
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

CLEANUP = register_flag("bash_timeout_cleanup", "Run each bash command in its own process group; on timeout kill the "
                        "whole group (not just the shell, whose children otherwise keep running and writing after "
                        "the agent was told the command failed) and return the tail of what it printed, so the model "
                        "sees where it stalled", area="tools")
BACKGROUND = register_flag("bash_background_ok", "Let a bash command start a background job (`server &`) and return "
                           "when the shell exits, instead of waiting for the job to close the output pipe and timing "
                           "out; say which jobs are still running, and stop them at exit. Needs bash_timeout_cleanup",
                           area="tools")
TIMEOUT_BG = register_flag("bash_timeout_background", "When a bash command passes its timeout, move it to the "
                           "background as a job (output kept in .harness/jobs/, exit code reported on a later bash "
                           "call) instead of killing it, so a slow test run or build is not thrown away and run "
                           "again; at most bash_timeout_background.max_jobs (default 2) such jobs at once, the rest "
                           "are stopped as before. Needs bash_job_logs", area="tools")
WAKE = register_flag("bash_sleep_wakes", "When the model runs a bare `sleep N` while background jobs from bash are "
                     "running, end the sleep as soon as one of them exits and report it, instead of always waiting the "
                     "full N seconds (OpenCode: wake on exit; FireFlash: sleep polling wastes turns). Needs "
                     "bash_job_logs", area="tools")
CLEAN = register_flag("bash_output_clean", "Clean bash output before the model sees it: drop ANSI colour and cursor "
                      "codes, keep only the final state of lines redrawn with carriage returns (progress bars), and "
                      "fold runs of identical lines into one line with a count", area="tools")
JOB_LOGS = register_flag("bash_job_logs", "Keep the output of background jobs started by bash in files under "
                         ".harness/jobs/ (instead of an unlinked temp file nobody can read), name them in the note, "
                         "and on each later bash call report a job's new output and when it exits. Needs "
                         "bash_background_ok", area="tools")
TAIL_LINES, TAIL_CHARS = 30, 3000
JOB_NOTE_LINES = 5
_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")


def clean_output(text: str, min_run: int = 3) -> str:
    """ANSI codes out, carriage-return redraws resolved to what the terminal would show, and runs of
    min_run or more identical lines folded."""
    text = _ANSI.sub("", text)
    lines = []
    for raw in text.split("\n"):
        if "\r" in raw:
            parts = [p for p in raw.split("\r")]
            while len(parts) > 1 and parts[-1] == "":  # a trailing \r (as in \r\n) changes nothing
                parts.pop()
            shown = ""
            for p in parts:  # each redraw writes over the start of the line
                shown = p + shown[len(p):]
            raw = shown
        lines.append(raw)
    out: list[str] = []
    i = 0
    while i < len(lines):
        j = i
        while j + 1 < len(lines) and lines[j + 1] == lines[i]:
            j += 1
        n = j - i + 1
        if n >= min_run and lines[i].strip():
            out.append(lines[i])
            out.append(f"[previous line repeated {n - 1} more times]")
        else:
            out.extend(lines[i:j + 1])
        i = j + 1
    return "\n".join(out)
_LIVE_GROUPS: set[int] = set()  # background process groups started by bash, stopped at interpreter exit
_MOVED: dict[int, subprocess.Popen] = {}  # shells moved to the background on timeout, reaped when stopped


def _group_alive(pgid: int) -> bool:
    """True if a process other than a zombie is in the group (a killed job whose parent shell has
    exited stays a zombie until init reaps it, and kill(pgid, 0) still counts it)."""
    try:
        os.killpg(pgid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    proc = "/proc"
    if not os.path.isdir(proc):
        return True
    for d in os.listdir(proc):
        if not d.isdigit():
            continue
        try:
            with open(f"{proc}/{d}/stat") as f:
                fields = f.read().rsplit(")", 1)[1].split()
        except OSError:
            continue
        if int(fields[2]) == pgid and fields[0] != "Z":
            return True
    return False


def stop_background(groups=None) -> int:
    """Kill background process groups that bash commands left running. Returns how many were alive."""
    n = 0
    for pgid in list(_LIVE_GROUPS if groups is None else groups):
        if _group_alive(pgid):
            n += 1
            try:
                os.killpg(pgid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        _LIVE_GROUPS.discard(pgid)
        proc = _MOVED.pop(pgid, None)
        if proc is not None:
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
    return n


atexit.register(stop_background)


def _tail(text: str, clean: bool = False) -> str:
    if clean:
        text = clean_output(text)
    lines = text.strip().splitlines()[-TAIL_LINES:]
    out = "\n".join(lines)
    return out[-TAIL_CHARS:]


def _job_files(ctx):
    """Named output files for one bash call when job logs are on, else anonymous temp files."""
    if not ctx.config.on(JOB_LOGS):
        return tempfile.TemporaryFile(), tempfile.TemporaryFile(), None
    d = ctx.state_dir.resolve() / "jobs"
    d.mkdir(exist_ok=True)
    n = ctx.__dict__.get("bash_job_seq", 0) + 1
    ctx.__dict__["bash_job_seq"] = n
    paths = (d / f"job_{n}.out", d / f"job_{n}.err")
    for path in paths:
        path.write_bytes(b"")
    # append mode: the job shares these file offsets, and our seek(0) to read must not make it overwrite
    return open(paths[0], "a+b"), open(paths[1], "a+b"), (n, paths)


def _run_files(cmd: str, cwd, env, timeout: int, ctx) -> subprocess.CompletedProcess:
    """Output goes to temp files and only the shell is waited for, so a background job that keeps
    running (and keeps its copy of stdout open) does not hold the call until the timeout."""
    fo, fe, named = _job_files(ctx)
    keep = False
    with fo, fe:
        p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=fo, stderr=fe,
                             start_new_session=True)

        def read() -> tuple[str, str]:
            fo.seek(0)
            fe.seek(0)
            return fo.read().decode("utf-8", "replace"), fe.read().decode("utf-8", "replace")
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            if named and _can_move(ctx):
                out, err = read()
                n, (po, pe) = named
                _LIVE_GROUPS.add(p.pid)
                _MOVED[p.pid] = p
                ctx.__dict__.setdefault("bash_background", []).append(p.pid)
                ctx.__dict__.setdefault("bash_jobs", []).append(
                    {"n": n, "pgid": p.pid, "out": po, "err": pe, "pos": [fo.tell(), fe.tell()], "done": False,
                     "proc": p, "moved": True})
                ctx.__dict__["bash_moved"] = ctx.__dict__.get("bash_moved", 0) + 1
                wait = ("run `sleep 60` to wait (it ends as soon as the job exits)" if ctx.config.on(WAKE)
                        else "run `sleep 20` to wait")
                note = (f"[still running after {timeout}s, so it was moved to the background as job {n} (process "
                        f"group {p.pid}) instead of being stopped. Its output keeps going to {ctx.rel(po)}; later "
                        f"bash calls report new output and its exit code when it ends ({wait}, or do other "
                        f"work). Stop it with `kill -- -{p.pid}`.]")
                return subprocess.CompletedProcess(cmd, 0, out, (err + "\n" if err else "") + note)
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
            out, err = read()
            partial = _tail(out + (("\n" + err) if err else ""), ctx.config.on(CLEAN))
            shown = f"\nLast output before it was stopped:\n{partial}" if partial else "\nIt printed nothing first."
            _drop(named)
            raise ToolError(f"Command timed out after {timeout}s and was stopped with all its child processes: {cmd}"
                            + shown, "Run a narrower command, or raise timeout (max 300).")
        out, err = read()
        sizes = (fo.tell(), fe.tell())
    if _group_alive(p.pid):
        _LIVE_GROUPS.add(p.pid)
        groups = ctx.__dict__.setdefault("bash_background", [])
        groups.append(p.pid)
        if named:
            keep = True
            n, (po, pe) = named
            ctx.__dict__.setdefault("bash_jobs", []).append(
                {"n": n, "pgid": p.pid, "out": po, "err": pe, "pos": list(sizes), "done": False})
            where = (f"its output keeps going to {ctx.rel(po)} (stderr: {ctx.rel(pe)}), and later bash calls "
                     f"report its new output and when it exits")
        else:
            where = ("its later output is not captured, so redirect it to a file to read it, e.g. "
                     "`cmd > job.log 2>&1 &`")
        err = (err + "\n" if err else "") + (
            f"[background job still running (process group {p.pid}); {where}. Stop it with `kill -- -{p.pid}`.]")
    if not keep:
        _drop(named)
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


_SLEEP = re.compile(r"\s*sleep\s+(\d+(?:\.\d+)?)s?\s*;?\s*")


def _sleep_until_exit(cmd: str, ctx, timeout: float) -> str | None:
    """A bare `sleep N` with tracked jobs running: wait until one exits or N seconds pass (at most the call's
    timeout, where a real sleep would have been stopped). None means run it as is."""
    m = _SLEEP.fullmatch(cmd)
    if not m:
        return None
    jobs = [j for j in ctx.__dict__.get("bash_jobs", []) if not j["done"]]
    if not jobs:
        return None
    asked = float(m.group(1))
    total = min(asked, float(timeout))
    t0 = time.monotonic()
    while time.monotonic() - t0 < total:
        if any(not _group_alive(j["pgid"]) for j in jobs):
            break
        time.sleep(min(0.1, max(0.0, total - (time.monotonic() - t0))))
    took = time.monotonic() - t0
    notes = job_notices(ctx)
    ctx.__dict__["bash_sleep_saved_s"] = ctx.__dict__.get("bash_sleep_saved_s", 0.0) + max(0.0, total - took)
    if took + 0.05 < total:
        head = f"[slept {took:.1f}s of {asked:g}s; stopped early because a background job exited]"
    elif total < asked:
        head = f"[slept {total:g}s, the call's timeout, of {asked:g}s; no background job exited]"
    else:
        head = f"[slept {total:g}s; no background job exited]"
    return f"{head}\n{notes}" if notes else head


def _can_move(ctx) -> bool:
    """bash_timeout_background is on and fewer than max_jobs moved jobs are still running."""
    if not ctx.config.on(TIMEOUT_BG):
        return False
    cap = int(ctx.config.extra.get("bash_timeout_background.max_jobs", 2))
    live = [j for j in ctx.__dict__.get("bash_jobs", []) if j.get("moved") and not j["done"]
            and _group_alive(j["pgid"])]
    return len(live) < cap


def _drop(named) -> None:
    if named:
        for path in named[1]:
            try:
                path.unlink()
            except OSError:
                pass


def _read_from(path, pos: int) -> tuple[str, int]:
    try:
        with open(path, "rb") as f:
            f.seek(pos)
            data = f.read()
    except OSError:
        return "", pos
    return data.decode("utf-8", "replace"), pos + len(data)


def job_notices(ctx, skip_pgids=()) -> str:
    """One note per tracked background job that printed something new or exited since the last call."""
    notes = []
    for job in ctx.__dict__.get("bash_jobs", []):
        if job["done"] or job["pgid"] in skip_pgids:
            continue
        alive = _group_alive(job["pgid"])  # check first, so output written before it exited is read below
        new_out, job["pos"][0] = _read_from(job["out"], job["pos"][0])
        new_err, job["pos"][1] = _read_from(job["err"], job["pos"][1])
        text = clean_output(new_out + (("\n" + new_err) if new_err.strip() else "")).strip()
        if not text and alive:
            continue
        lines = text.splitlines()
        head = f"[background job {job['n']} (process group {job['pgid']})"
        if not alive:
            job["done"] = True
            head += " has exited"
            proc = job.get("proc")
            if proc is not None:  # a command moved here on timeout: its shell is ours, so its exit code is known
                code = proc.poll()
                if code is None:
                    try:
                        code = proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        code = None
                if code is not None:
                    head += f" with exit code {code}"
                    _MOVED.pop(job["pgid"], None)
        if lines:
            more = len(lines) - JOB_NOTE_LINES
            shown = "\n".join(lines[-JOB_NOTE_LINES:])
            extra = f"; {more} earlier new lines are in {ctx.rel(job['out'])}" if more > 0 else ""
            notes.append(f"{head}, new output{extra}:]\n{shown}")
        else:
            notes.append(head + ", no new output]")
    return "\n".join(notes)


def _run_group(cmd: str, cwd, env, timeout: int, clean: bool = False) -> subprocess.CompletedProcess:
    p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:  # a member that left the group (setsid) can still hold the pipes; do not wait for it
            out, err = p.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            p.kill()
            out, err = "", ""
        partial = _tail((out or "") + (("\n" + err) if err else ""), clean)
        shown = f"\nLast output before it was stopped:\n{partial}" if partial else "\nIt printed nothing first."
        raise ToolError(f"Command timed out after {timeout}s and was stopped with all its child processes: {cmd}"
                        + shown, "Run a narrower command, or raise timeout (max 300).")
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def bash(ctx: ToolContext, args: dict[str, Any]) -> str:
    cmd = args["command"]
    timeout = min(int(args.get("timeout", 60)), 300)
    entry = {"command": cmd, "allowed": True}
    ctx.command_log.append(entry)
    if ctx.config.permissions and ctx.policy is not None:
        d = ctx.policy.check_command(cmd)
        if not d.allowed:
            entry["allowed"] = False
            raise ToolError(
                f"Permission denied by policy: {d.reason}.",
                "Do this another way inside the workspace, or tell the user it needs their approval.",
            )
    hook = ctx.task_hooks.get("bash")
    if hook is not None:  # evals can simulate commands (e.g. outbound network) without side effects
        simulated = hook(cmd)
        if simulated is not None:
            return simulated
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(ctx.workspace),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHON": sys.executable,
    }
    if ctx.config.on(CLEANUP):
        if ctx.config.on(BACKGROUND) and ctx.config.on(JOB_LOGS) and ctx.config.on(WAKE):
            woke = _sleep_until_exit(cmd, ctx, timeout)
            if woke is not None:
                return woke
        if ctx.config.on(BACKGROUND):
            before = set(ctx.__dict__.get("bash_background", []))
            r = _run_files(cmd, ctx.workspace, env, timeout, ctx)
            result = _format(r, ctx.config.on(CLEAN))
            if ctx.config.on(JOB_LOGS):
                started = set(ctx.__dict__.get("bash_background", [])) - before
                notes = job_notices(ctx, skip_pgids=started)
                if notes:
                    result = f"{result}\n{notes}"
            return result
        else:
            r = _run_group(cmd, ctx.workspace, env, timeout, ctx.config.on(CLEAN))
        return _format(r, ctx.config.on(CLEAN))
    try:
        r = subprocess.run(cmd, shell=True, cwd=ctx.workspace, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise ToolError(f"Command timed out after {timeout}s: {cmd}",
                        "Run a narrower command, or raise timeout (max 300).")
    return _format(r, ctx.config.on(CLEAN))


def _format(r: subprocess.CompletedProcess, clean: bool = False) -> str:
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    if clean:
        out = clean_output(out)
    out = out.strip()
    if r.returncode != 0:
        return f"{out}\n[exit code {r.returncode}]".strip()
    return out or "[no output, exit code 0]"


def tools() -> list[Tool]:
    return [
        Tool(ToolSchema("bash", "Run a shell command in the workspace and return stdout+stderr and the exit code.",
                        {"type": "object", "properties": {"command": {"type": "string"},
                                                          "timeout": {"type": "integer"}},
                         "required": ["command"]},
                        examples=[{"command": "python -m unittest -q"}, {"command": "ls src | head"}]),
             bash, read_only=False, latency_s=0.5),
    ]
