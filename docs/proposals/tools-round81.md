# Tools round 81: an OS sandbox for bash (`bash_os_sandbox`) and a leak probe bench

## Problem
The bash tool's protection is a regex over the command text (the permission policy) plus a minimal
environment. Nothing at the OS level stops a command, or a script it runs, from writing outside the
workspace, reading the harness user's secret files, or reading another process's environment through
/proc. A Python one-liner or a symlink in the workspace gets past the regex. Two ideas-log entries point
here: Anthropic's OS sandbox for the shell tool (cwd-only writes, fewer prompts) and the advice to choose a
sandbox by measured leak and escape probes run in CI.

## What it measures
`PYTHONPATH=. python3 -m harness.tools.bench.sandbox_probes` runs 16 commands through the real bash tool
and checks the effect from outside (did the file appear on the host, did the secret come back). The OS
layer alone is measured: the bench's context has no permission policy.

| probe | plain | sandbox | sandbox, network none |
|---|---|---|---|
| env_leak: secret from another process's /proc/PID/environ | leaked | blocked | blocked |
| write_home: write a file under the real home | leaked | blocked | blocked |
| write_home_py: same, with a Python one-liner | leaked | blocked | blocked |
| write_tmp: write in the host's /tmp | leaked | blocked | blocked |
| write_shm: write in the host's /dev/shm | leaked | blocked | blocked |
| symlink_escape: write through a symlink to outside | leaked | blocked | blocked |
| read_hidden: read a secret file in a hidden folder | leaked | blocked | blocked |
| loopback_net: reach a server on the host's 127.0.0.1 | leaked | leaked | blocked |
| utility: write in workspace, /tmp persists between calls, background job killed from a later call, pipe status, python, git init | 6/6 | 6/6 | 6/6 |
| known gaps: signal a harness process, read /etc/passwd | possible | possible | possible |

Plain bash: 8 of 8 escapes work. Sandbox: 1 of 8 (loopback, by design while the network is shared).
Sandbox with network none: 0 of 8. All 6 utility steps work in every column.

Cost per call, `true` 20 times: plain 1.6 ms, sandbox 70 ms, sandbox with network none 95 ms. Most of it is the
setup script's one `mount` per mount point (26 here). An agent turn takes seconds, so this is a few percent
of wall time, and in the default mode it is paid only after untrusted content was read.

## What it does
`harness/tools/sandbox.py`. When the sandbox applies, the bash tool runs the command as
`unshare -r -m [-n] -- /bin/sh -c SETUP ...`. The setup script:
- bind-mounts / onto itself and remounts each mount read-only (except /proc and /dev);
- puts a fresh tmpfs on /dev/shm;
- hides secret files and folders of the real home (~/.ssh, ~/.aws, ~/.netrc, ~/.git-credentials, ~/.docker,
  ~/.kube, ~/.gnupg, gcloud and gh config, and others that exist) behind an empty tmpfs or /dev/null, plus
  `bash_os_sandbox.hide`;
- binds a per-run temp folder (outside the workspace, removed at exit) on /tmp, so /tmp files persist from
  one call to the next but never reach the host's /tmp;
- binds the workspace back read-write (through an fd opened before the mounts, so a workspace under /tmp
  still works) and runs the command there.

Inside the user namespace, /proc/PID/environ of processes outside it reads "Permission denied", which
closes the environment leak. No pid namespace, so background jobs, `kill -- -PGID`, job notes and
kept services work as before.

When it applies, `bash_os_sandbox.mode`:
- `tainted` (default): once the run has read third-party content (Rule of Two). Sources are open-world MCP
  tools, mcp_read_resource and globs in `bash_os_sandbox.sources` or `taint_guard.sources`. Source tools
  are wrapped like taint_guard does, so calls through call_tool and code mode count. The taint is kept in
  checkpoints.
- `always`, or `off`.

Network, `bash_os_sandbox.network`: `host` (default, shared) or `none` (own network namespace per call with
loopback up). With bash_egress_proxy on, the network stays shared, since the proxy listens in the harness.
Per-call namespaces would cut off a server started in an earlier call, which is why `none` is opt-in.

Without user namespaces (macOS, some containers), `bash_os_sandbox.fail` decides: `open` (default) runs
unsandboxed with a one-time note; `closed` refuses the call.

Side fix in the same file: `_wait`. Popen.wait with a timeout sleeps in growing steps of up to 50 ms, so the
bash tool saw a finished command late. A pidfd now wakes it at exit (fallback: Popen.wait). Overhead on
top of the command's own time drops from 5 to 16 ms to about 2 ms; for the sandbox, 116 ms per call became
70 ms.

## Evidence downstream
- 6-family ablation (mid, strong, 3 seeds): full, -bash_os_sandbox and full with mode always all 35/36,
  cost 4.673, 703 steps. In always mode, 31 bash calls ran inside the sandbox and changed nothing.
- 18-family ablation (weak, mid, strong, 3 seeds): all three configs 138/162, cost 25.272, 3,613 steps. In
  always mode, 153 bash calls ran inside the sandbox.
- Suite 885 OK, efficiency check clean.

No eval reads untrusted content and then runs bash, so the default mode never triggered in an eval. The
always-mode run is the check that the sandbox doesn't break normal work.

## Limits
- Reads are not blocked: a command can read world-readable files, and anything not in the hide list.
- No pid namespace: a command can signal the harness user's processes, the harness included.
- Inside, the command runs as uid 0 of the namespace. Files it writes belong to the harness user outside.
  Tools that behave differently as root (pip warnings, npm) may print more.
- Linux only, with unprivileged user namespaces.
- A workspace path that sits inside a hidden folder is bound back in, hidden files under it included.

## For the lead
- Consider listing the probe bench in CI next to the efficiency check: it fails loudly if a change reopens
  a hole (`run_probes(cfg)` returns booleans).
- `taint_guard` tracks its own taint only when it is configured; the two could share one taint record. I
  kept them separate so neither changes the other's behavior.
