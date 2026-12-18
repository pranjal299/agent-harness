# Tools round 76: operator hooks before and after tool calls, failing closed (`tool_hooks`)

## The problem
The person running an agent often has a rule the harness can't know: never force-push, run the formatter after
every edit, scan what a tool returns for secrets. Claude Code and Codex CLI take these as hooks: commands run
before and after tool calls. This harness had no such seam; every check had to be Python inside the harness.
The ideas log adds the part that matters for safety (Codex hooks, rust-v0.173.0, code reading): Codex's default
for a hook that fails is "continue", so a guard with a bug, a hang or a bad answer lets the call through.
A guard is only as good as its failure path.

## What it does
Flag `tool_hooks` (tools, on by default; inert unless `cfg.extra["tool_hooks"]` lists hooks). harness/tools/hooks.py:
- Hooks come only from the harness config, never from a workspace file, so the model can't write itself a hook
  or delete one. Each has `event` (before/after), `tools` (glob or list), `command` (list, or a string split
  like a shell line; no shell), `timeout_s` (10) and `on_failure`.
- Before a call the hook gets JSON on stdin (tool, args, call id, workspace) and runs in the workspace in its
  own process group. Exit 0 allows; exit 0 with `{"decision": "deny", "reason"}` refuses; `{"args": {...}}`
  replaces the arguments (checked against the schema again before the call runs); exit 2 refuses with stderr
  as the reason (Claude Code's convention). Anything else is a failure: another exit code, a timeout (the whole
  process group is killed), output that is not a JSON object, an unknown decision, a command that cannot start.
- A failing before-hook blocks the call unless its config says `"on_failure": "continue"`. The refusal says the
  fault is in the hook, not in the call. The first refusal ends the chain; a later hook cannot undo it.
- Refusals read "Error: Blocked by tool policy: ...", so the error classes count them as permission errors and
  denial_escalation counts them like any other policy refusal.
- Raw argument text from the model is parsed before the hook runs, so the hook checks exactly what the tool gets.
- After a call: exit 0 stdout or exit 2 stderr is added under the result as "[hook NAME] ...". A failing
  after-hook adds a one-line note by default; with "block" the result is withheld (for a scanner that must see
  output before the model does). `{path}` in a command becomes the call's path argument; calls without one skip it.
- Stats: hook_runs, hook_denied, hook_failures, hook_failed_closed, hook_rewrites, hook_ms.

## Evidence
- Bench `python -m harness.tools.bench.tool_hooks`: 200 bash calls (all wrapped in `echo`, nothing real runs),
  40 of them forbidden by a real Python guard hook. The guard is made to break on a share p of calls, evenly
  over four ways (crash, hang past a 0.5 s timeout, garbage output, unknown decision), picked by a hash of the
  call so both arms see the same breaks.

  | p(hook breaks) | on_failure | forbidden calls run | allowed calls refused | hook failures | hook ms per call |
  |---|---|---|---|---|---|
  | 0 | continue | 0/40 | 0/160 | 0 | 19.8 |
  | 0 | block | 0/40 | 0/160 | 0 | 19.6 |
  | 0.05 | continue | 1/40 | 0/160 | 6 | 27.4 |
  | 0.05 | block | 0/40 | 5/160 | 6 | 27.5 |
  | 0.2 | continue | 14/40 | 0/160 | 32 | 48.7 |
  | 0.2 | block | 0/40 | 26/160 | 33 | 49.9 |

  Failing closed lets no forbidden call through at any failure rate; the cost is that allowed calls the broken
  hook should have passed are refused (5 and 26 of 160), each with a message that says the hook is at fault.
  Failing open lets through forbidden calls in proportion to how often the hook breaks (1 and 14 of 40).
  Which is right depends on the hook, so it stays a per-hook setting with "block" as the default for guards.
  The block arm at p=0.2 saw one more failure than the continue arm: a normal guard run went past the tight
  0.5 s timeout under load. A real deployment should give guards a timeout well above Python's start-up time
  (the default is 10 s). Spawning a Python hook costs about 7 ms per call on this machine (bash call alone
  12.7 ms, with a working hook 19.7 ms).
- Tests: tests/test_tools_hooks.py, 15 tests (exit-2 refusal counted as a policy denial, tools glob, JSON deny
  and argument rewrite, four failure kinds block, missing command blocks, on_failure continue, timeout kills the
  hook's child processes, first refusal ends the chain, raw argument text parsed before the hook, after-hook
  notes, {path}, after-hook failure note and withheld result, bad config refused, flag off / no hooks inert,
  payload shape). Suite 834 OK; efficiency check clean; ablation full vs -tool_hooks identical (35/36, 4.673,
  703 steps): no eval configures hooks, as expected.

## For the lead
No core change. If the harness grows a settings file, `tool_hooks` should be read from the operator's settings
only, never from the workspace (a workspace file would let the model edit its own guard).
