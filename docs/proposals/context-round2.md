# ws/context round 2: memory folder across sessions and repositories

## What is on the branch
- `harness/context/memory.py`: flag `memory_folder` (area context, default **off** in code). A folder of
  small topic files that lives outside the workspace (`config.extra["context.memory_dir"]`; falls back to
  `<workspace>/.harness/memories`). Tools `memory_view`, `memory_create`, `memory_str_replace`,
  `memory_delete`; paths confined to the folder; 4k chars per file, 50 files. The index (file name + first
  line) goes into the system prompt once at session start and stays frozen for the session, so memory
  edits never break the cached prefix. Memory text and the index are wrapped as untrusted data when
  `injection_guard` is on, because the agent may have saved text it read. The prompt says memories can be
  stale and to trust what it observes over them. Param `context.memory_index=False` drops the index
  (the model lists the folder itself) for the ablation.
- `evals/tasks/orgrelease.py` + `evals/context_memory.py`: a 4-session series. Each session is a new
  repo with the org's `tools/release.py`, which only accepts the org's current channel (written once in a
  random handbook page of ten; the errors do not reveal it). In session 4 the org moved to a new channel,
  so a remembered command is stale and the tool says the old channel was retired.
- `tests/test_context_memory.py`: store safety and caps, index frozen across a resume, noindex variant,
  series smoke test (memory shortens session 2 and is corrected in session 4).

## Evidence (40 series x 3 profiles, paired by seed; results JSON next to this file)
Mean steps per session 1-4, and series cost vs `full` (memory off):

| profile | full | +memory_folder | cost | +memory_folder, no index | cost |
|---|---|---|---|---|---|
| weak | 8.7 / 10.5 / 9.7 / 10.5 | 9.6 / 9.0 / 5.1 / 13.1 | -11% [-17,-5] | 10.3 / 10.1 / 6.3 / 14.3 | -7% [-13,-1] |
| mid | 7.4 / 9.1 / 8.7 / 9.0 | 8.3 / 6.2 / 4.0 / 12.1 | -18% [-24,-12] | 9.2 / 7.2 / 5.1 / 13.2 | -14% |
| strong | 7.1 / 8.2 / 8.1 / 8.4 | 8.1 / 4.0 / 3.2 / 11.4 | -25% [-30,-20] | 9.1 / 5.2 / 4.3 / 12.5 | -21% |

Success was 100% in every arm (the task is easy to finish; it measures cost and steps).
- Memory pays off from the second repo on (strong 8.2 -> 4.0 steps), costs about one step in the first
  session (saving the lesson) and about 3 steps when the memory is stale (try, read the error, look again).
  Net -11% to -25% over a series with one convention change in four sessions.
- The index in the system prompt beats making the model list the folder (about 4 points of cost).
- Workspace notes do not help here (each session is a new repo); turning them off with memory on changes
  nothing (-12% vs -11% weak).
- Weak gains least because (by assumption, in the task file) it forgets to save the lesson 30% of the time
  and skips reading memory 20% of the time. These two rates are assumptions, not measurements.

## Proposal for the lead
1. Merge `memory_folder` with default off in code. Turn it on in `recommended()` only when the CLI or
   embedding app gives a per-user memory dir (e.g. `--memory-dir ~/.harness/memory`), since the point is
   sharing across workspaces; inside one workspace notes already cover it.
2. Register `orgrelease` with ws/evals as a multi-session family, or keep `evals/context_memory.py` as its
   driver (it needs one memory dir shared across the four sessions, which `run_episode` alone does not do).
3. Open question for a live-model check: how often real models save useful, non-task-specific lessons
   unprompted. The sim assumes they do 70-95% of the time when the prompt asks.
