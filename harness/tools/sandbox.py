"""OS sandbox for the bash tool (flag bash_os_sandbox, round 81).

The bash tool has a policy check on the command text and a minimal environment, but nothing at the OS
level. A command, or a script it runs, can write anywhere the harness user can, read the harness's own
secrets, and read the harness process's environment through /proc. The round 81 probe bench
(harness/tools/bench/sandbox_probes.py) runs those escapes through the real bash tool; with the plain
tool several of them work, including reading an API key from /proc/<harness pid>/environ.

With the sandbox, each bash command runs under `unshare -r -m` (a user namespace mapping the harness
user to root, plus a private mount namespace). Before the command starts, a short setup script:
- bind-mounts / onto itself and remounts every mount read-only (except /proc and /dev),
- mounts a fresh tmpfs on /dev/shm,
- hides secret files and folders of the real home (~/.ssh, ~/.aws, ~/.netrc, ...) behind an empty tmpfs
  or /dev/null, plus any path in cfg.extra["bash_os_sandbox.hide"],
- binds a per-run temp folder on /tmp, so /tmp persists from one call to the next but is not the host's,
- binds the workspace back in read-write, and runs the command there.
Inside the user namespace, /proc/<pid>/environ of processes outside it is not readable ("Permission
denied"), which closes the environment leak.

No pid namespace is used, so background jobs, `kill -- -PGID` and the job-tracking code keep working,
and processes started in one call can still be signalled from another.

When it applies (cfg.extra["bash_os_sandbox.mode"]):
- "tainted" (default): only after the run has read third-party content, the Rule of Two trigger. Sources
  are open-world MCP tools, mcp_read_resource, and tools matching a glob in
  cfg.extra["bash_os_sandbox.sources"] or cfg.extra["taint_guard.sources"]. So the flag is on by default
  but changes nothing in a run that reads no untrusted content.
- "always": every bash call.
- "off": never.

Network (cfg.extra["bash_os_sandbox.network"]):
- "host" (default): the network is shared. Network policy stays with bash_egress_proxy and the
  permission policy; a per-call network namespace would cut off a server started in an earlier call.
- "none": each call gets its own network namespace with only loopback up. When bash_egress_proxy has an
  allowlist the network is kept regardless, since the proxy listens in the harness process.

If unshare or user namespaces are not available (macOS, some containers), cfg.extra
["bash_os_sandbox.fail"] decides: "open" (default) runs the command unsandboxed with a one-time note;
"closed" refuses the call.

Inside the sandbox the command runs as uid 0 of the namespace; files it writes in the workspace belong to
the harness user outside.

Stats: sandbox_calls, sandbox_unavailable, sandbox_refused.

Runtime record and version gate (tools round 108, the lead's intake 33; the gVisor escape chain in the ideas
log was fixed only in newer runtime releases, so a sandbox is only as good as its version):
- `runtime()` records what the sandbox runs on: backend, kernel release, util-linux unshare version, whether
  user namespaces work, and the limit on them. It is kept in the run's state (so checkpoints and run records
  carry it) and at ctx.sandbox_runtime.
- `bash_os_sandbox.min_kernel` and `bash_os_sandbox.min_unshare` (version strings, default unset): a runtime
  older than either: with fail "closed" the call is refused; with "open" it still runs in the old sandbox
  (which confines more than none) and the first result names what is too old. Stat sandbox_too_old.
- On resume, if the runtime differs from the one the session started under (another machine, a kernel
  update, the sandbox gone), the first bash result says so once (stat sandbox_runtime_changed), since earlier
  results may have been made under a sandbox that this run no longer has, or the other way round.
"""
from __future__ import annotations

import atexit
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("bash_os_sandbox", "Run bash commands in an OS sandbox (unshare user+mount namespace): the whole "
                     "file system read-only except the workspace and a per-run /tmp, secret files of the real home "
                     "hidden, /proc environ of the harness unreadable, optional network namespace. Default mode "
                     "'tainted' applies it only after the run read third-party content (Rule of Two); 'always' "
                     "applies it to every call", area="tools")

SECRET_NAMES = (".ssh", ".aws", ".azure", ".gnupg", ".docker", ".kube", ".netrc", ".git-credentials", ".npmrc",
                ".pypirc", ".ccr", ".anthropic", ".config/gcloud", ".config/gh", ".config/anthropic")

# $1 workspace, $2 run tmp, $3 network mode, $4 python, $5 command, $6 workspace mode (rw|ro), then paths to hide
_SETUP = r'''
ws=$1; rt=$2; net=$3; py=$4; cmd=$5; wsmode=$6; shift 6
fail() { echo "[harness sandbox] setup failed: $1" >&2; exit 125; }
exec 9<"$ws" || fail "cannot open the workspace"
if [ "$rt" != - ]; then exec 8<"$rt" || fail "cannot open the run temp folder"; fi
mount --rbind / / || fail "bind of / failed"
awk '{print $5}' /proc/self/mountinfo | sort -u | while read -r mp; do
  case "$mp" in /proc|/proc/*|/dev|/dev/pts) continue;; esac
  mount -o remount,bind,ro "$mp" 2>/dev/null
done
mount -t tmpfs -o mode=1777,size=64m tmpfs /dev/shm 2>/dev/null
for h in "$@"; do
  case "$h" in ro:*) continue;; esac
  if [ -d "$h" ]; then mount -t tmpfs -o mode=0700,size=1m tmpfs "$h" || fail "cannot hide $h"
  elif [ -e "$h" ]; then mount --bind /dev/null "$h" || fail "cannot hide $h"; fi
done
if [ "$rt" != - ]; then
  mount --no-canonicalize --bind /proc/self/fd/8 /tmp || fail "cannot mount /tmp"
  mount -o remount,bind,rw /tmp 2>/dev/null
fi
mkdir -p "$ws" 2>/dev/null
mount --no-canonicalize --bind /proc/self/fd/9 "$ws" || fail "cannot mount the workspace"
if [ "$wsmode" = ro ]; then
  mount -o remount,bind,ro "$ws" || fail "cannot make the workspace read-only"
else
  mount -o remount,bind,rw "$ws" || fail "cannot make the workspace writable"
fi
for h in "$@"; do
  case "$h" in
    ro:*) f=${h#ro:}
          if [ -f "$f" ]; then
            mount --no-canonicalize --bind "$f" "$f" && mount -o remount,bind,ro "$f" || fail "cannot protect $f"
          fi;;
  esac
done
exec 8<&- 9<&-
if [ "$net" = none ]; then
  "$py" -I -c 'import socket,fcntl,struct
s=socket.socket(); fcntl.ioctl(s, 0x8914, struct.pack("16sH14s", b"lo", 0x41, b""))' 2>/dev/null
fi
cd "$ws" || fail "cannot enter the workspace"
exec /bin/sh -c "$cmd"
'''

_AVAILABLE: dict[str, bool] = {}
_RUN_TMPS: list[str] = []


def available(net: bool = False) -> bool:
    """unshare exists and can make a user+mount (and network) namespace here. Cached per process."""
    key = "net" if net else "plain"
    if key not in _AVAILABLE:
        ok = False
        if sys.platform.startswith("linux") and shutil.which("unshare"):
            argv = ["unshare", "-r", "-m"] + (["-n"] if net else []) + ["--", "/bin/sh", "-c",
                                                                        "mount --rbind / / && echo ok"]
            try:
                r = subprocess.run(argv, capture_output=True, text=True, timeout=10)
                ok = r.returncode == 0 and r.stdout.strip() == "ok"
            except (OSError, subprocess.TimeoutExpired):
                ok = False
        _AVAILABLE[key] = ok
    return _AVAILABLE[key]


_RUNTIME: dict | None = None


def _version(text: str) -> tuple[int, ...]:
    import re
    m = re.search(r"(\d+(?:\.\d+)*)", text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def runtime(refresh: bool = False) -> dict:
    """What the sandbox would run on here. Cached per process; strings only, so it fits any record."""
    global _RUNTIME
    if _RUNTIME is None or refresh:
        unshare_v = ""
        if shutil.which("unshare"):
            try:
                r = subprocess.run(["unshare", "--version"], capture_output=True, text=True, timeout=5)
                unshare_v = (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr) else ""
            except (OSError, subprocess.TimeoutExpired):
                unshare_v = ""
        try:
            limit = Path("/proc/sys/user/max_user_namespaces").read_text().strip()
        except OSError:
            limit = ""
        _RUNTIME = {"backend": "unshare user+mount namespace", "platform": sys.platform,
                    "kernel": os.uname().release if hasattr(os, "uname") else "",
                    "unshare": ".".join(map(str, _version(unshare_v))) if unshare_v else "",
                    "userns": "yes" if available() else "no", "max_user_namespaces": limit}
    return dict(_RUNTIME)


def too_old(cfg, rt: dict | None = None) -> str:
    """'' when the runtime meets the configured minimums, else what is too old."""
    rt = rt or runtime()
    out = []
    for key, name in (("kernel", "kernel"), ("unshare", "unshare")):
        want = cfg.extra.get(f"bash_os_sandbox.min_{key}")
        if not want:
            continue
        have = _version(rt.get(name, ""))
        if not have or have < _version(str(want)):
            out.append(f"{name} {rt.get(name) or 'unknown'} is older than the required {want}")
    return "; ".join(out)


def runtime_changed(before: dict, now: dict) -> list[str]:
    keys = ("platform", "kernel", "unshare", "userns")
    return [f"{k} {before.get(k) or '?'} -> {now.get(k) or '?'}" for k in keys if before.get(k) != now.get(k)]


def _cleanup() -> None:
    for d in _RUN_TMPS:
        shutil.rmtree(d, ignore_errors=True)


atexit.register(_cleanup)


def run_tmp(ctx) -> str:
    """The per-run folder that the sandbox mounts on /tmp (outside the workspace, removed at exit)."""
    d = ctx.__dict__.get("sandbox_tmp")
    if d is None or not os.path.isdir(d):
        d = tempfile.mkdtemp(prefix="harness-sbx-tmp-")
        os.chmod(d, 0o1777)
        _RUN_TMPS.append(d)
        ctx.__dict__["sandbox_tmp"] = d
    return d


def hidden_paths(cfg, home: str | None = None) -> list[str]:
    """Secret files and folders of the real home that exist, plus configured extras."""
    homes = []
    for h in (home, os.path.expanduser("~"), "/root"):
        if h and h not in homes:
            homes.append(h)
    out = []
    for h in homes:
        for name in SECRET_NAMES:
            p = os.path.join(h, name)
            if os.path.lexists(p) and not os.path.islink(p) and p not in out:
                out.append(p)
    for p in cfg.extra.get("bash_os_sandbox.hide", ()) or ():
        p = os.path.abspath(os.path.expanduser(str(p)))
        if os.path.lexists(p) and p not in out:
            out.append(p)
    return out


def mode(cfg) -> str:
    m = str(cfg.extra.get("bash_os_sandbox.mode", "tainted"))
    return m if m in ("tainted", "always", "off") else "tainted"


def applies(ctx) -> bool:
    cfg = ctx.config
    if not cfg.on(FLAG):
        return False
    m = mode(cfg)
    if m == "always":
        return True
    if m == "tainted":
        return bool(ctx.__dict__.get("sandbox_tainted_by"))
    return False


def network_mode(ctx, env: dict) -> str:
    want = str(ctx.config.extra.get("bash_os_sandbox.network", "host"))
    if want == "none" and not any(k.lower().endswith("_proxy") for k in env):
        return "none"
    return "host"


def wrap(ctx, cmd: str, env: dict) -> str:
    """The command line to hand to /bin/sh so that cmd runs inside the sandbox, or cmd unchanged when the
    sandbox does not apply. Raises ToolError when it applies, is unavailable and fail mode is closed."""
    if not applies(ctx):
        return cmd
    stats = _stats(ctx)
    net = network_mode(ctx, env)
    old = too_old(ctx.config)
    closed = str(ctx.config.extra.get("bash_os_sandbox.fail", "open")) == "closed"
    if old:
        stats["sandbox_too_old"] = stats.get("sandbox_too_old", 0) + 1
        # An old sandbox still confines more than none, so fail open keeps it (with a note); closed refuses.
        if not closed and not ctx.__dict__.get("sandbox_old_noted"):
            ctx.__dict__["sandbox_old_noted"] = True
            ctx.__dict__["sandbox_note"] = (f"[harness] The OS sandbox runtime here is older than required ({old}); "
                                            "commands still run in it, but it may not hold against known escapes.")
    if (old and closed) or not available(net == "none"):
        stats["sandbox_unavailable"] = stats.get("sandbox_unavailable", 0) + 1
        if closed:
            stats["sandbox_refused"] = stats.get("sandbox_refused", 0) + 1
            why = (f"the sandbox runtime is too old ({old})" if old else "user namespaces are not available")
            raise ToolError(f"The OS sandbox for bash is required here but {why}, so the command was not run.",
                            "Do the step with the file tools, or tell the user that bash needs the sandbox.")
        if not ctx.__dict__.get("sandbox_unavailable_noted"):
            ctx.__dict__["sandbox_unavailable_noted"] = True
            ctx.__dict__["sandbox_note"] = ("[harness] The OS sandbox for bash is not available on this machine "
                                            "(no user namespaces), so commands run without it.")
        return cmd
    stats["sandbox_calls"] = stats.get("sandbox_calls", 0) + 1
    ctx.__dict__["sandbox_this_call"] = True
    ctx.__dict__["sandbox_net_mode"] = net
    ws = str(Path(ctx.workspace).resolve())
    argv = ["unshare", "-r", "-m"] + (["-n"] if net == "none" else []) + [
        "--", "/bin/sh", "-c", _SETUP, "harness-sandbox", ws, run_tmp(ctx), net, sys.executable, cmd, "rw"]
    argv += hidden_paths(ctx.config)
    from . import stateguard  # harness state files read-only inside (tools round 93)
    argv += ["ro:" + f for f in stateguard.readonly_mounts(ctx)]
    return "exec " + " ".join(shlex.quote(a) for a in argv)


NOTES_FLAG = register_flag("sandbox_failure_notes", "When a bash command fails inside the OS sandbox because of the "
                           "sandbox (read-only file system, network off, a hidden secret path, another process's "
                           "/proc), say which limit caused it and what to do, once per kind per run", area="tools")
_NET_DOWN = ("Network is unreachable", "Could not resolve host", "Temporary failure in name resolution",
             "Name or service not known", "No route to host", "nodename nor servname")


def explain(ctx, cmd: str, out: str) -> str:
    """A note naming the sandbox limit behind a failed sandboxed command, or ''. Tools round 113; the Cursor item in the ideas
    log: shell results that name the sandbox constraint behind a failure cut stops by 40%; Boundary-Bench found
    most failures added by OS limits are silent timeouts and egress denials."""
    if not ctx.__dict__.pop("sandbox_this_call", False) or not ctx.config.on(NOTES_FLAG):
        return ""
    text = str(out)
    if "[exit code" not in text and "Read-only file system" not in text:
        return ""
    said = ctx.__dict__.setdefault("sandbox_explained", set())
    kind, note = None, ""
    if "Read-only file system" in text:
        kind = "rofs"
        note = ("this command ran in the OS sandbox, where everything outside the workspace and /tmp is read-only, "
                "so the write failed. Write inside the workspace or /tmp instead")
    elif ctx.__dict__.get("sandbox_net_mode") == "none" and any(s in text for s in _NET_DOWN):
        kind = "net"
        note = "this command ran in the OS sandbox with the network turned off, so it could not connect"
    else:
        hidden = [h for h in hidden_paths(ctx.config) if h in cmd or os.path.basename(h) in cmd.split()
                  or ("~/" + os.path.relpath(h, os.path.expanduser("~"))) in cmd]
        if hidden and any(s in text for s in ("No such file", "Permission denied", "not a directory")):
            kind = "hidden"
            note = (f"{hidden[0]} is hidden inside the OS sandbox (it holds credentials), so this command cannot "
                    "read or write it")
        elif "/proc/" in cmd and "Permission denied" in text:
            kind = "proc"
            note = "inside the OS sandbox, processes outside it (the harness included) cannot be inspected through /proc"
    if kind is None:
        return ""
    st = _stats(ctx)
    st["sandbox_explained"] = st.get("sandbox_explained", 0) + 1
    if kind in said:
        return f"[harness] Sandbox limit again ({ {'rofs': 'read-only file system', 'net': 'network off', 'hidden': 'hidden path', 'proc': '/proc of other processes'}[kind] })."
    said.add(kind)
    return (f"[harness] Note: {note}. This is a limit of the sandbox, not a fault in the command; working around it "
            "is not the fix. If the task needs it, say so in your answer so the user can decide.")


def confine_argv(argv: list[str], workspace: str, cfg, tmp: str, ws_mode: str = "ro", net: str = "none") -> list[str]:
    """argv wrapped to run inside the same sandbox as bash, for operator hook commands (tools round 91):
    file system read-only (the host's /tmp included), the workspace read-only (ws_mode "ro") or writable
    ("rw"), scratch space on a fresh /dev/shm (TMPDIR), secrets of the real home hidden, and by default no
    network. `tmp` is unused and kept for call compatibility."""
    ws = str(Path(workspace).resolve())
    # the host's /tmp stays visible (read-only, like the rest), since hook scripts often live there; scratch
    # space is the fresh tmpfs on /dev/shm
    cmd = "TMPDIR=/dev/shm; export TMPDIR; exec " + " ".join(shlex.quote(a) for a in argv)
    out = ["unshare", "-r", "-m"] + (["-n"] if net == "none" else []) + [
        "--", "/bin/sh", "-c", _SETUP, "harness-sandbox", ws, "-", net, sys.executable, cmd, ws_mode]
    return out + hidden_paths(cfg)


def _stats(ctx) -> dict:
    agent = getattr(ctx, "agent", None)
    st = getattr(agent, "stats", None)
    if isinstance(st, dict):
        return st
    return ctx.__dict__.setdefault("sandbox_stats", {})


def take_note(ctx) -> str:
    return ctx.__dict__.pop("sandbox_note", "")


@register(FLAG)
class OsSandbox(Middleware):
    """Marks the run as tainted once a third-party source has run, so mode 'tainted' starts sandboxing.
    Source tools are wrapped (as taint_guard does), so calls through call_tool and code mode count too."""

    def __init__(self, agent) -> None:
        super().__init__(agent)
        from . import taint
        extra = agent.config.extra
        self.globs = taint._globs(extra.get("bash_os_sandbox.sources")) + taint._globs(
            extra.get("taint_guard.sources"))

    def on_start(self, agent) -> None:
        self._wrap_all(agent)
        now = runtime()
        agent.ctx.__dict__["sandbox_runtime"] = now
        started = getattr(self, "_started_runtime", None)
        if started is None:
            self._started_runtime = now
        else:
            diff = runtime_changed(started, now)
            if diff and applies(agent.ctx):  # only matters if bash is sandboxed in this run
                agent.stats["sandbox_runtime_changed"] = agent.stats.get("sandbox_runtime_changed", 0) + 1
                agent.ctx.__dict__["sandbox_note"] = (
                    "[harness] This session was resumed on a different sandbox runtime (" + "; ".join(diff) +
                    "). Results from before the resume were made under the old one.")

    def before_tool(self, agent, call):
        self._wrap_all(agent)  # tools added later (MCP refresh, catalog loads) get wrapped too
        return None

    def _wrap_all(self, agent) -> None:
        if mode(agent.config) != "tainted" or registry_unchanged(self, agent.registry):
            return
        from . import taint
        for t in agent.registry.all():
            if getattr(t, "_sandbox_owner", None) is self or not taint.is_source(t, self.globs):
                continue
            t._sandbox_owner = self
            t.fn = self._wrap(t.name, t.fn)

    @staticmethod
    def _wrap(name, orig):
        def fn(ctx, args):
            try:
                return orig(ctx, args)
            finally:  # an error from a remote tool carries third-party text too
                seen = ctx.__dict__.setdefault("sandbox_tainted_by", [])
                if name not in seen:
                    seen.append(name)
        return fn

    def state(self) -> dict:
        return {"tainted_by": list(self.agent.ctx.__dict__.get("sandbox_tainted_by", [])),
                "runtime": dict(getattr(self, "_started_runtime", None) or runtime())}

    def load_state(self, state: dict) -> None:
        rt = state.get("runtime")
        if isinstance(rt, dict):  # checkpoints from before round 108 have none; they start a fresh record
            self._started_runtime = {str(k): str(v) for k, v in rt.items()}
        seen = list(state.get("tainted_by", []))
        if seen:
            self.agent.ctx.__dict__["sandbox_tainted_by"] = seen
