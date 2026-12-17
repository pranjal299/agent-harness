# Tools round 75: a repeated tool result points to the copy already in context (`result_dedup`)

## The problem
Agents repeat calls: they re-read a file read ten steps ago, re-run a test that still fails the same way,
poll a status file or a build. Each repeat puts the whole output into the context again, and every later
request pays for it again. Tool output is most of an agent's input (AgentDiet, arXiv 2509.23586: about 63% of
an average SWE-bench Verified trajectory's tokens are tool messages), and Agency (arXiv 2611.12122, ideas log)
found mechanical, near-lossless tool-output compaction (exact-match dedup, line pointers, whitespace and
header stripping) gave a 0.95 cost ratio on its own. Claude Code answers a re-read of an unchanged file with a
short note for the same reason.

## What it does
Flag `result_dedup` (tools, on by default; inert unless a result repeats). harness/tools/dedup.py, the last
after_tool middleware, so it sees the final text the model would get:
- A successful result of at least `result_dedup.min_chars` (400) characters that matches an earlier result
  word for word (durations and timestamps aside, using the loop detector's normalize_observation) is replaced
  by one line: "[harness] Same output as your earlier bash call (id c7, 212 lines), which is still above;
  nothing in it changed." A different call that returned the same text also gets its arguments named; a match
  that differs only in timings says "apart from timings".
- It only points at a copy that is still in the conversation, word for word: the earlier tool message must
  still begin with exactly that text (a status footer or harness note appended after it is fine). A result
  that context management cleared, evicted, spilled or summarized away is never pointed at; the repeat then
  gets its full output and becomes the copy later repeats point to. If the original is cleared after the
  pointer was written, the clearing note already says to re-run the call, which brings the full output back.
- Errors are never folded; parallel calls in one batch never point at each other; the tool still runs, so
  read state, receipts and ledgers see the real call. Line-level pointers (the other half of Agency's idea)
  are left out: an agent that edits files needs the exact text in one place.
- The pointer line has no "N calls ago" in it, so a call repeated with the same arguments gives the same line
  every time and the loop detector still sees a run.
- Checkpoints keep its table (state/load_state). Stats: dedup_hits, dedup_chars_saved.

## Evidence
- Ablation, all 18 eval families, profiles weak/mid/strong, 3 seeds (162 episodes per arm): full 138/162,
  cost 25.272, 3,613 steps; full without result_dedup 138/162, cost 25.479, 3,626 steps. Same success, cost
  -0.8%, loop detections 56 both. It fired 25 times (longread 12, benchreport_bp 9, benchreport 3,
  bugfix_hard 1); benchreport_bp cost -4.4%, bugfix_hard -1.6%, longread -0.6%, every other family identical.
  The simulated models rarely repeat a call, so this is a floor, not an estimate for real models.
  The standard 6-family ablation: 35/36 both, cost 4.673 vs 4.676, 703 steps both.
- Bench `python -m harness.tools.bench.result_dedup`, scripted repeat patterns on real files (the json.decoder
  module, a real failing unittest run). Tokens sent to the model over the run, off vs on:

  | pattern | off | on | saved | peak context off / on |
  |---|---|---|---|---|
  | re-read a 364-line module twice more | 27,696 | 23,888 | 13.7% | 5,327 / 3,423 |
  | re-run a failing test after edits that don't fix it (x3) | 23,765 | 21,605 | 9.1% | 3,519 / 2,799 |
  | poll an unchanged status file 6 times, then once after it changes | 33,029 | 22,988 | 30.4% | 5,284 / 3,264 |
  | read, edit one line, read again (must not fold) | 11,544 | 11,544 | 0% | same |

  In the poll case the read after the change gets the full new output; in the edit case nothing is folded.
  This bench measures the context, not whether a real model copes with the pointer line.
- Loop detector: a call repeated six times with the same output was flagged once with the flag on and twice
  with it off. The detector compares observations, and the first repeat now differs from the original (it is
  the pointer line), so a run is noticed one call later. See the lead note.
- Tests: tests/test_tools_dedup.py, 13 tests (re-read folds and points at the original, flag off, changed
  file not folded, short output left alone, cleared original not pointed at and the new copy used, appended
  note still matches, summarized-away original, errors never folded, timings, different arguments named,
  identical pointer on repeats, checkpoint round trip, min_chars). Suite 819 OK; efficiency check clean.
- One lead-owned test changed: tests/test_harness.py test_clearing_and_compaction_keep_task filled the window
  with twelve identical files, which result_dedup now folds, so the window never filled. The files now have
  distinct contents (same sizes); the test checks the same thing.

## For the lead
1. tests/test_harness.py: the fixture change above (two lines, contents only).
2. Optional: the loop detector could hash the original output instead of what the model sees. result_dedup
   leaves the normalized output's hash on the call as `call._obs_key`; LoopDetector.observe could use it when
   present, which removes the one-call delay. Not needed for correctness.
3. A real-model run would show whether models act on the pointer line as intended (expected: yes; Claude
   Code ships the same idea for file re-reads). Needs an API key and Pranjal's yes for that run.
