# Tools round 91: confined tool hooks

**Flag:** `tool_hooks_confined` (on by default; acts only when `tool_hooks` are configured).
**Files:** harness/tools/hooks.py, harness/tools/sandbox.py (`confine_argv`, a workspace read-only mode and
an optional keep-/tmp mode in the setup script), harness/tools/bench/hook_confine.py,
tests/test_tools_hooks_confined.py, one test in tests/test_tools_hooks.py marked `"confine": "off"`.

## Idea

AEIF/SafeHook (ideas log, Dec 21) found guard hooks that deny a call yet act anyway, fail open, or run on
injected arguments; 16% of 2,639 hook scripts failed open, and a canary got through 24/27 bare hooks vs
0/27 wrapped in Landlock/seccomp. Round 76 already made our guards fail closed. This round confines them:

- a guard (before) hook runs in the same user+mount namespace sandbox as bash: the file system read-only,
  the workspace read-only, secrets of the real home hidden, no network, scratch space on a fresh /dev/shm
  (TMPDIR). The host's /tmp stays visible read-only, since hook scripts often live there;
- after-hooks (formatters, linters that write caches) are not confined unless their config says
  `"confine": "ro"` or `"rw"`; `"network": "host"` keeps the network;
- a model-chosen `{path}` starting with `-` is passed as `./-...`, so it can't be read as an option;
- where user namespaces are not available, hooks run as before (stat `hook_unconfined`).

## Results

Canary hook trying five side effects, then answering "allow":

| hook mode | workspace write | host /tmp write | home write | network | scratch write |
|---|---|---|---|---|---|
| unconfined | yes | yes | yes | yes | yes |
| confined read-only (guard default) | no | no | no | no | yes |
| confined read-write | yes | no | no | no | yes |

Guard decisions are unchanged (a deny still denies; tests). Cost: a trivial guard took 17.8 ms per call
unconfined and 108.8 ms confined (unshare plus the mount setup), on every call the guard matches. Hooks
that must write outside the workspace or need the network set `"confine": "off"` or `"network": "host"`.

18-family evals: identical with and without (138/162, 25.273, 3613); no family configures hooks. Suite
962 OK; efficiency check clean.

## For the lead

If hooks are added to a preset, budget about 0.1 s per guarded call for confinement, or scope guards to
the tools that need them (`"tools": [...]`).
