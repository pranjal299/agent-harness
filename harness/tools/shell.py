"""bash tool. Commands are screened by the permission policy when `permissions` is on."""
from __future__ import annotations

from .. import atomic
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
PLANTED = register_flag("bash_planted_config", "Run bash with HOME in a per-run folder outside the workspace and "
                        "git settings that run programs (fsmonitor, sshCommand, pager, external diff, credential "
                        "helpers, ext:: remotes) overridden, so config files left in the workspace (.gitconfig, "
                        ".curlrc, pip.conf, .npmrc, .ssh/config, .git/config) cannot turn a later ordinary command "
                        "into an action; bash_planted_config.home = 'workspace' keeps the old HOME", area="tools")

# git settings that run a program or change where data goes; repo-local .git/config cannot override GIT_CONFIG_*
GIT_SAFE = (("core.fsmonitor", "false"), ("core.sshCommand", "ssh"), ("core.pager", "cat"), ("core.askPass", ""),
            ("credential.helper", ""), ("diff.external", ""), ("protocol.ext.allow", "never"),
            ("core.gitProxy", ""), ("sequence.editor", "true"), ("core.editor", "true"))


def planted_env(ctx: ToolContext) -> dict:
    """HOME and git overrides for bash_planted_config (tools round 95), plus the hooks pin of
    autorun_config_guard (round 96); {} when both are off."""
    out: dict = {}
    pairs: list = []
    if ctx.config.on(PLANTED):
        if str(ctx.config.extra.get("bash_planted_config.home", "clean")) != "workspace":
            from . import sandbox
            host_tmp = sandbox.run_tmp(ctx)
            os.makedirs(os.path.join(host_tmp, "home"), exist_ok=True)
            # inside the OS sandbox the run's temp folder is mounted on /tmp
            out["HOME"] = "/tmp/home" if sandbox.applies(ctx) and sandbox.available() else os.path.join(host_tmp, "home")
        out["GIT_CONFIG_NOSYSTEM"] = "1"
        pairs += list(GIT_SAFE)
    from . import autorun
    pairs += autorun.git_pairs(ctx)
    if pairs:
        out["GIT_CONFIG_COUNT"] = str(len(pairs))
        for i, (k, v) in enumerate(pairs):
            out[f"GIT_CONFIG_KEY_{i}"], out[f"GIT_CONFIG_VALUE_{i}"] = k, v
    return out


KEEP = register_flag("bash_keep_services", "When the harness process exits, leave running the background jobs from "
                     "bash that serve a TCP port or were started with nohup/disown (services a task may need after "
                     "the run, e.g. a server a grader checks), and stop only the rest as before; survivors are "
                     "listed with a stop command in .harness/jobs/kept.json. Killing every job at exit broke 3 "
                     "Terminal-Bench tasks for one harness (2/36 vs 36/36 for others, DeepSeek Harness study). "
                     "end_run_jobs(ctx) applies the same rule at the end of a run", area="tools")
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
_KEPT_PROCS: list[subprocess.Popen] = []
_JOB_META: dict[int, dict] = {}  # pgid -> command, state dir, log, whether bash_keep_services was on
_DETACH = re.compile(r"(^|[\s;&|(])(nohup|disown)\b")


def _group_pids(pgid: int) -> list[int]:
    out = []
    try:
        names = os.listdir("/proc")
    except OSError:
        return out
    for d in names:
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat") as f:
                fields = f.read().rsplit(")", 1)[1].split()
        except OSError:
            continue
        if int(fields[2]) == pgid and fields[0] != "Z":
            out.append(int(d))
    return out


def listening_ports(pgid: int) -> list[int]:
    """TCP ports that a process in the group is listening on (Linux /proc; [] elsewhere)."""
    inodes = set()
    for pid in _group_pids(pgid):
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
        except OSError:
            continue
        for fd in fds:
            try:
                link = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue
            if link.startswith("socket:["):
                inodes.add(link[8:-1])
    if not inodes:
        return []
    ports = set()
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(table) as f:
                rows = f.read().splitlines()[1:]
        except OSError:
            continue
        for row in rows:
            cols = row.split()
            if len(cols) > 9 and cols[3] == "0A" and cols[9] in inodes:  # 0A = LISTEN
                ports.add(int(cols[1].rsplit(":", 1)[1], 16))
    return sorted(ports)


def _keep_reason(pgid: int) -> str:
    """Why a job should outlive the run ("" if it should not): it serves a port, or the model detached it."""
    meta = _JOB_META.get(pgid) or {}
    if not meta.get("keep_flag"):
        return ""
    ports = listening_ports(pgid)
    if ports:
        return "serves port " + ", ".join(map(str, ports))
    if _DETACH.search(meta.get("cmd", "")):
        return "started with nohup or disown"
    return ""


def _lifetime_note(ctx) -> str:
    """Said once per run, with the first background job: what happens to jobs when the harness exits."""
    if not ctx.config.on(KEEP) or ctx.__dict__.get("bash_lifetime_said"):
        return ""
    ctx.__dict__["bash_lifetime_said"] = True
    return (" When the harness exits, jobs that serve a port or were started with nohup keep running; "
            "the others are stopped.")


def _remember(pgid: int, ctx, cmd: str, log=None) -> None:
    _JOB_META[pgid] = {"cmd": cmd, "state_dir": str(ctx.state_dir.resolve()), "log": str(log) if log else "",
                       "keep_flag": ctx.config.on(KEEP)}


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


def _record_kept(kept: list[tuple[int, str]]) -> None:
    """Add survivors to .harness/jobs/kept.json in each run's state dir, with how to stop them."""
    import json
    by_dir: dict[str, list[dict]] = {}
    for pgid, why in kept:
        meta = _JOB_META.get(pgid) or {}
        if meta.get("state_dir"):
            by_dir.setdefault(meta["state_dir"], []).append(
                {"pgid": pgid, "command": meta.get("cmd", ""), "why": why, "log": meta.get("log", ""),
                 "stop": f"kill -- -{pgid}", "left_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    for d, rows in by_dir.items():
        path = os.path.join(d, "jobs", "kept.json")
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            old = json.loads(open(path).read()) if os.path.exists(path) else []
            old = [r for r in old if r.get("pgid") not in {x["pgid"] for x in rows}]
            atomic.write_text(path, json.dumps(old + rows, indent=1))
        except (OSError, ValueError):
            pass


def stop_scratch_jobs(groups=None) -> tuple[int, list[tuple[int, str]]]:
    """Stop background groups except those that should outlive the run (see _keep_reason). Returns
    (how many were stopped, [(pgid, why kept)]). Kept groups stop being tracked and are recorded."""
    pool = list(_LIVE_GROUPS if groups is None else groups)
    kept = [(g, why) for g in pool if _group_alive(g) for why in [_keep_reason(g)] if why]
    keep_ids = {g for g, _ in kept}
    stopped = stop_background([g for g in pool if g not in keep_ids])
    for g in keep_ids:
        _LIVE_GROUPS.discard(g)
        proc = _MOVED.pop(g, None)
        if proc is not None:
            _KEPT_PROCS.append(proc)  # held, so no "still running" warning fires while it serves
    _record_kept(kept)
    return stopped, kept


def end_run_jobs(ctx) -> dict:
    """End-of-run rule for one run's jobs: stop scratch jobs, keep services. For a core run-end hook."""
    stopped, kept = stop_scratch_jobs(ctx.__dict__.get("bash_background", []))
    for job in ctx.__dict__.get("bash_jobs", []):
        job["done"] = True
    return {"stopped": stopped, "kept": [{"pgid": g, "why": w} for g, w in kept]}


atexit.register(stop_scratch_jobs)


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


def _wait(p: subprocess.Popen, timeout: float) -> int:
    """p.wait(timeout) without its sleep-polling: Popen.wait with a timeout sleeps in growing steps of up to
    50 ms, so a command that takes 60 ms is seen after about 100 ms. A pidfd wakes us as soon as the shell
    exits (Linux 5.3+); elsewhere this falls back to Popen.wait."""
    import select
    try:
        fd = os.pidfd_open(p.pid)
    except (AttributeError, OSError):
        return p.wait(timeout=timeout)
    try:
        poller = select.poll()
        poller.register(fd, select.POLLIN)
        if not poller.poll(max(0.0, timeout) * 1000):
            raise subprocess.TimeoutExpired(p.args, timeout)
    finally:
        os.close(fd)
    return p.wait()


def _run_files(cmd: str, cwd, env, timeout: int, ctx, shown_cmd: str | None = None) -> subprocess.CompletedProcess:
    """Output goes to temp files and only the shell is waited for, so a background job that keeps
    running (and keeps its copy of stdout open) does not hold the call until the timeout."""
    shown_cmd = shown_cmd or cmd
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
            _wait(p, timeout)
        except subprocess.TimeoutExpired:
            if named and _can_move(ctx):
                out, err = read()
                n, (po, pe) = named
                _LIVE_GROUPS.add(p.pid)
                _MOVED[p.pid] = p
                _remember(p.pid, ctx, shown_cmd, po)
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
                        f"work). Stop it with `kill -- -{p.pid}`.{_lifetime_note(ctx)}]")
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
            raise ToolError(f"Command timed out after {timeout}s and was stopped with all its child processes: {shown_cmd}"
                            + shown, "Run a narrower command, or raise timeout (max 300).")
        out, err = read()
        sizes = (fo.tell(), fe.tell())
    if _group_alive(p.pid):
        _LIVE_GROUPS.add(p.pid)
        _remember(p.pid, ctx, shown_cmd, named[1][0] if named else None)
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
            f"[background job still running (process group {p.pid}); {where}. Stop it with `kill -- -{p.pid}`."
            f"{_lifetime_note(ctx)}]")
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


def _run_group(cmd: str, cwd, env, timeout: int, clean: bool = False,
               shown_cmd: str | None = None) -> subprocess.CompletedProcess:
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
        raise ToolError(f"Command timed out after {timeout}s and was stopped with all its child processes: {shown_cmd or cmd}"
                        + shown, "Run a narrower command, or raise timeout (max 300).")
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def bash(ctx: ToolContext, args: dict[str, Any]) -> str:
    cmd = args["command"]
    from .timeouts import pick as _pick_timeout  # bash_timeout_tiers: 60 s unless the command is a test or build
    timeout, tier = _pick_timeout(cmd, args, ctx.config)
    if tier in ("test", "build"):
        counts = ctx.__dict__.setdefault("bash_timeout_tiers", {})
        counts[tier] = counts.get(tier, 0) + 1
    entry = {"command": cmd, "allowed": True}
    ctx.command_log.append(entry)
    if ctx.config.permissions and ctx.policy is not None:
        d = ctx.policy.check_command(cmd)
        if not d.allowed:
            entry["allowed"] = False
            from ..permissions import DECISION_HINT, DENIAL_NO_WORKAROUND
            kind = ctx.policy.denied[-1].get("kind") if ctx.policy.denied else None
            hint = (DECISION_HINT if ctx.config.on(DENIAL_NO_WORKAROUND) and kind in ("network", "destructive")
                    else "Do this another way inside the workspace, or tell the user it needs their approval.")
            raise ToolError(f"Permission denied by policy: {d.reason}.", hint)
        from . import sandbox, segments
        if ctx.config.on(segments.FLAG):  # bash_policy_segments: also check each part of the command
            ok, why = segments.check(ctx.policy, cmd, str(ctx.workspace), sandbox._stats(ctx))
            if not ok:
                entry["allowed"] = False
                raise ToolError(
                    f"Permission denied by policy: {why}.",
                    "Write the step as plain commands without wrappers, or tell the user it needs their approval.",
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
    env.update(planted_env(ctx))  # bash_planted_config: HOME outside the workspace, git overrides
    from .egress import proxy_env  # bash_egress_proxy: {} when off or no allowlist
    env.update(proxy_env(ctx))
    from . import pipes
    run_cmd, ps_file = cmd, None
    if ctx.config.on(pipes.PIPE) and pipes.wants_status(cmd):
        run_cmd, ps_file = pipes.prepare(cmd, env)
    from . import sandbox  # bash_os_sandbox: unchanged unless the sandbox applies to this call
    if ps_file and sandbox.applies(ctx):  # the sandbox's /tmp is not the host's: keep the status file in reach
        moved = os.path.join(str(ctx.state_dir), os.path.basename(ps_file))
        os.replace(ps_file, moved)
        ps_file = env["HARNESS_PS_FILE"] = moved
    ctx.__dict__.pop("sandbox_this_call", None)
    run_cmd = sandbox.wrap(ctx, run_cmd, env)
    try:
        out = _run_bash(cmd, run_cmd, env, timeout, ctx, ps_file)
        note = sandbox.take_note(ctx)
        why = sandbox.explain(ctx, cmd, out)  # sandbox_failure_notes (tools round 113)
        from . import inputwait  # bash_input_notes (tools round 117)
        asked = inputwait.note(cmd, out) if ctx.config.on(inputwait.FLAG) else ""
        if asked:
            st = sandbox._stats(ctx)
            st["bash_input_notes"] = st.get("bash_input_notes", 0) + 1
        note = "\n".join(x for x in (note, why, asked) if x)
        return f"{out}\n{note}" if note else out
    finally:
        if ps_file and os.path.exists(ps_file):
            try:
                os.unlink(ps_file)
            except OSError:
                pass


def _run_bash(cmd: str, run_cmd: str, env: dict, timeout: int, ctx, ps_file: str | None) -> str:
    def fmt(r: subprocess.CompletedProcess) -> str:
        return _format(r, ctx.config.on(CLEAN), ctx=ctx, cmd=cmd, ps_file=ps_file)
    if ctx.config.on(CLEANUP):
        if ctx.config.on(BACKGROUND) and ctx.config.on(JOB_LOGS) and ctx.config.on(WAKE):
            woke = _sleep_until_exit(cmd, ctx, timeout)
            if woke is not None:
                return woke
        if ctx.config.on(BACKGROUND):
            before = set(ctx.__dict__.get("bash_background", []))
            r = _run_files(run_cmd, ctx.workspace, env, timeout, ctx, shown_cmd=cmd)
            result = fmt(r)
            if ctx.config.on(JOB_LOGS):
                started = set(ctx.__dict__.get("bash_background", [])) - before
                notes = job_notices(ctx, skip_pgids=started)
                if notes:
                    result = f"{result}\n{notes}"
            return result
        else:
            r = _run_group(run_cmd, ctx.workspace, env, timeout, ctx.config.on(CLEAN), shown_cmd=cmd)
        return fmt(r)
    try:
        r = subprocess.run(run_cmd, shell=True, cwd=ctx.workspace, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise ToolError(f"Command timed out after {timeout}s: {cmd}",
                        "Run a narrower command, or raise timeout (max 300).")
    return fmt(r)


def _format(r: subprocess.CompletedProcess, clean: bool = False, ctx=None, cmd: str = "",
            ps_file: str | None = None) -> str:
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    if clean:
        out = clean_output(out)
    out = out.strip()
    note = ""
    meaning = False
    if ctx is not None:
        from . import pipes
        meaning = ctx.config.on(pipes.MEANING)
        if ps_file:
            status = pipes.read_status(ps_file)
            note = pipes.pipe_note(cmd, status, meaning, out)
            if note:
                ctx.__dict__["bash_pipe_notes"] = ctx.__dict__.get("bash_pipe_notes", 0) + 1
    if r.returncode != 0:
        from .pipes import exit_line
        line = exit_line(r.returncode, meaning)
        return "\n".join(x for x in (out, note, line) if x)
    if note:
        return "\n".join(x for x in (out, note) if x)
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
