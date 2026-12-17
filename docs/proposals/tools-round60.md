# Round 60: `bash_timeout_tiers`

## What it does

When the model leaves `timeout` out of a bash call, the default now depends on what the command runs:

| Tier | Examples | Default |
|---|---|---|
| test | `pytest`, `python -m unittest`, `go test`, `npm test`, `make check`, `uv run pytest`, `./run_tests.sh` | 180 s |
| build | `pip install`, `npm ci`, `cargo build`, `make`, `docker build`, `npm run build`, `git clone` | 300 s |
| default | everything else, plus watch, serve and dev modes (`npm run dev`, `jest --watch`, `tsc -w`, `runserver`) and anything ending in `&` | 60 s |

The command is split into statements and pipe stages with the round-58 parser, wrappers are looked through (`npx`, `uv run`, `poetry run`, `bundle exec`, `npm run <script>`, `python -m <module>`, `timeout N`, `VAR=x`, `sudo`, `env`), and the longest tier among the stages wins (`pip install x && pytest` is a build). An explicit `timeout` always wins. Tier values can be changed with the extras `bash_timeout_tiers.test`, `.build` and `.default`, each capped at 300.

Code: `harness/tools/timeouts.py`, called from `bash()` in `harness/tools/shell.py`. Flag `bash_timeout_tiers`, on by default; per-run counts in `ctx.bash_timeout_tiers`.

## Why

Cline gives long-running commands a longer default and builds longer still. Freehand (log, arXiv 2612.02442) found a fixed 30 s timeout caused 334 polls. TraceLab's bash study (Univ. of Washington, July 2026) found Python runs are 3.7% of bash calls but more than half of bash execution time, so the slow minority is where a flat default bites. Models usually leave the timeout out, so the default is what they get.

## Evidence

Bench: `python3 -m harness.tools.bench.timeout_tiers`.

Sorting, on 62 realistic agent commands written after the rules and never tuned on: test 20/20, build 18/18, default (including 9 watch, serve, dev and background commands) 24/24.

Episodes through the real bash tool, time scaled down 30x (60 s = 2 s real). Nine scenarios: a quick test, slow passing and failing tests (100 s, 150 s), a very slow test (240 s, past the test tier), an install (120 s), a build (200 s), a hung test, a dev server started in the foreground, and `ls`. The scripted agent omits `timeout`; on a timeout it reruns once with 300 s, on a move to the background it waits with `sleep` (at most 5 times) and then kills the job. Same policy in every arm.

| Default | Long command | Runs thrown away | Bash calls | Model time | Learned result | Time on never-ending commands |
|---|---|---|---|---|---|---|
| fixed 60 s | kill | 7 | 25 | 1864 s | 7/7 | 721 s |
| tiered | kill | 3 | 21 | 1861 s | 7/7 | 841 s |
| fixed 60 s | background | 0 | 41 | 1563 s | 7/7 | 722 s |
| tiered | background | 0 | 32 | 1681 s | 7/7 | 842 s |

- With kills, tiers save 4 of 7 thrown-away runs and 4 calls. Total time is flat: the time saved on reruns is spent waiting longer on the hung test (180 s before the kill instead of 60 s). The very slow test is worse with tiers (killed at 180 s, then rerun), because the agent's rerun starts from zero.
- With bash_timeout_background on, tiers cut bash calls 41 to 32 (22% fewer turns, each a full model call) and the time on commands that finish is the same (841 vs 839 s). The extra 118 s is all the hung test.
- The cost of tiers is exactly that: a test run that hangs now holds the call up to 180 s, a hung install up to 300 s. Watch and dev modes are kept at 60 s for that reason, and the dev-server scenario shows no change.

Checks: full suite 651 OK; efficiency check clean; scripted ablation (full vs -bash_timeout_tiers, 4 families x 2 profiles x 3 seeds) identical at 23/24, cost 0.6838, 229 steps. The scripted families never run a command longer than 60 s, so the flag never changes a timeout there.

## Limits

- Episode durations and the agent's reaction policy are chosen, not measured from traces. The sorting numbers are measured; the episode numbers show the mechanism and the trade-off, not a field rate.
- The hang cost is real wall time for the user. A hard ceiling per session for hung commands would be a separate change.
- A custom test entry point with no recognizable name (`./ci.sh`) stays at 60 s.
