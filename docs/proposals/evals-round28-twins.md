# ws/evals round 28: one-variable twins (moved files, renamed tools)

Backlog row (intake 27, scheduled for ws/evals): add a twin variant for 3 families (renamed tool, moved file,
changed default) and report the drop (TwinEnv-Bench, arXiv 2612.28863: pass rates halved on the twin).

## What changed in evals/

- `evals/twins.py`: `longread@moved` (docs in documents/, the prompt still says docs/), `needle@moved` (logs in
  records/, the prompt still says logs/), `catalog@renamed` (the three business tools renamed; same descriptions,
  arguments and behaviour). Resolved through `style_family`, not in `FAMILIES`. Twins keep the original's task id,
  so runs pair by seed. The renamed twin also maps the sim's wrong-tool draw, so it confuses tools as often as the
  original.
- Modelled assumption: the scripted agent keeps using the names it knows. It learns a moved folder only from a
  tool result naming a close match (missing_path_hints), and a renamed tool only from a schema in view whose
  description it knows. Once it has learned, the twin translates names both ways and the family's own oracle runs
  unchanged.
- `evals/data/twins_seeds_0-29.md`, `..._100-129.md`; `tests/test_evals_twins.py` (6 tests).
- No changed-default twin yet. A default the oracle depends on (a test command, a config key) needs an error that
  names the new value; that is the next case.

## Result (simulated; 4 configs; 3 profiles; 90 runs a cell; seeds 0-29 / 100-129)

| twin | recommended | without missing_path_hints | without tool_search | without tool_name_resolution |
|---|---|---|---|---|
| longread@moved | no drop (99% both) | -99 pts (99% to 0%) | no drop | no drop |
| needle@moved | -99 pts (99% to 0%) | -99 pts | -99 pts | -99 pts |
| catalog@renamed | no drop (100%) | no drop | no drop (72% / 68% both) | no drop |

- missing_path_hints is what makes a moved file survivable: read_file's "Close matches" line names the new folder.
- needle@moved fails under every config, and the cause is a harness bug: `grep` on a path that does not exist
  returns "No matches for ..." (harness/tools/fs.py, grep walks a missing root and finds nothing). The agent greps
  logs/svc_0.log first, is told there is no entry, and moves on. When a later read_file teaches it records/, it
  never goes back to the services it believes have no entry.
- The renamed tools cost nothing: search_tools results and visible schemas carry the unchanged descriptions.

## Proposal for ws/tools (or the lead: harness/tools/fs.py)

grep, and any search tool with a path argument, should raise "Path not found" for a path that does not exist, with
the same close-match line read_file gives under missing_path_hints. needle@moved is the test case: with the fix it
should match longread@moved, with no drop on the preset.
