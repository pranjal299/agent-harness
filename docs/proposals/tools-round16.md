# Tools round 16: apply_patch with lenient hunk matching

**Flag:** `apply_patch_tool` (default **off**). Parameter: `apply_patch.strict` (exact matches only).
**Files:** `harness/tools/patch.py`, `harness/tools/fs.py` (small change), `harness/tools/bench/patch_fuzz.py`, `tests/test_tools_patch.py`.

## Idea

From the research log (open-source harnesses watch, Aider): models edit more reliably in unified
diffs, and a lenient patch apply recovers most of the diffs a strict apply throws away (Aider
reports 9x more edit errors without leniency). The tool takes a diff for one file and, for each
hunk, finds the old side in the file in steps that stop at the first unique match:

1. exactly, matched on **whole lines**;
2. ignoring per-line whitespace while keeping indentation relative to the hunk (the round 11 matcher);
3. with one context line dropped from either end, as long as other context still anchors the hunk,
   and the hunk either removes/replaces a line or keeps context on both sides of a bare insertion.

`@@` numbers are ignored. A line with no prefix counts as context, and if that fails the context
lines are retried whole (a space-indented line whose diff prefix was dropped parses one space
short). All hunks apply or none, then the usual stale-read and lint checks run.

## Eval: `python -m harness.tools.bench.patch_fuzz`

200 spans from the repo's own sources, each sent as a diff with 2 context lines and wrong `@@`
numbers, with one kind of mistake per row. "wrong" means the file changed but not as intended.

| mistake | strict apply | lenient apply |
|---|---|---|
| exact | 200/200 ok, 0 wrong | 200/200 ok, 0 wrong |
| no_space (context lost its leading space) | 26/200 ok, 0 wrong | 199/200 ok, 0 wrong |
| indent_off (whole hunk +4 spaces) | 0/200 ok, 0 wrong | 200/200 ok, 0 wrong |
| wrong_context (one context line slightly off) | 0/193 ok, 0 wrong | 193/193 ok, 0 wrong |
| dropped_line (must not apply) | 0/148 ok, 0 wrong | 0/148 ok, 0 wrong |
| other_file (must not apply) | 0/186 ok, 0 wrong | 0/186 ok, 0 wrong |
| insert (pure insertion) | 179/200 ok, 0 wrong | 179/200 ok, 0 wrong |
| insert_wrong_context | 0/167 ok, 0 wrong | 153/167 ok, 0 wrong |
| dropped_only_line (must not apply) | 0/22 ok, 0 wrong | 0/22 ok, 0 wrong |

Leniency recovers 719 more correct edits and writes **0 wrong files**. The 21 rejected exact
insertions are the bench's fault: its inserted `pass` line is not valid Python at those spots and
the lint check refuses the write, as it should.

### How the zero-wrong result was reached (each step kept because the bench showed it)

- Trimming *all* context let a hunk with a forgotten `-` line land on a lookalike: 19 wrong. Limiting
  the trim to one context line brought it to 4.
- Those 4 were lookalike blocks (a duplicated decorator line, a doubled `return out`). Keeping blank
  edge lines as anchors in the whitespace matcher (`keep_blank_edges`) brought it to 0.
- A unit test then showed a new failure: a forgotten `-` line in a *replacement* turns the hunk into a
  bare insertion, and trimming its last context line let it land beside the line it meant to
  replace. New rule: a bare insertion keeps context on both sides after a trim. This costs nothing
  on replacements and recovers 153/167 insertions with one wrong context line.
- Substring matching let a blank context line match the tail of any line, so strict mode itself
  wrote 2 wrong files (and lenient 5) on `dropped_only_line`. Matching on whole lines fixed both.

## Effect on the agent evals

None measurable: the flag is off by default and the simulated tasks' scripted models never call
`apply_patch`. The efficiency check reports no regressions and the suite passes (167 tests). I left
it off because every extra tool adds schema tokens on each call, and the gain is only visible with
a real model that chooses diffs. **Proposal for the lead:** turn it on in a live-model eval and keep
it only if edit success rises; the bench says it is safe to try.

## Finding for the next round

`edit_fuzz` shows that `edit_file` writes 19 wrong files on `dropped_line` even in strict mode. It is
likely the same substring problem: an `old_string` that starts or ends with a blank line can match
mid-line. Round 17 will test anchoring such edges to line boundaries in `edit_file`.
