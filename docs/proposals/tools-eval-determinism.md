# Eval episodes are not repeatable across processes (for ws/evals and the lead)

From ws/tools, Dec 17.

**Finding.** The same `(task, seed, config, profile)` episode gives different results in different
processes. Example: `run_episode(BugfixTask, 4, HarnessConfig.full(), "weak")` succeeded in 14 steps
in two runs out of four and failed after 32 in the other two.

**Cause.** `evals/runner.py` creates the workspace with `tempfile.mkdtemp(prefix=...)`, so its path
is random. The path shows up in unittest tracebacks inside tool results, and SimModel's draws are
keyed by strings from the context (`rot:<matched text>` and friends), so a different path changes
the random draws and the episode diverges. Paired comparisons between configs are therefore
not paired, which inflates noise in every leave-one-out result. (Unittest timing text like
`Ran 3 tests in 0.004s` also varies; it did not cause divergence in my test, but it changes token
counts slightly.)

**Proposed fix (evals/runner.py, owned by ws/evals).** Use a deterministic workspace path per
episode key, for example `/tmp/evals/<family>-<seed>-<profile>-<pid>` cleared before use, and make
SimModel hash text with the workspace prefix replaced by a constant (so the pid part never
matters). Or, simpler: replace `str(ws)` with `/workspace` in tool output before the model sees it
(a task hook), which also mirrors what real sandboxes show.

**Workaround I use meanwhile.** `harness/tools/bench/ablate.py` runs all configs of one
`(family, seed, profile)` in the same worker with the same fixed path. With that, repeated runs
match.
