# Tools round 74: apply_patch takes the Codex V4A format and uses @@ anchors (`apply_patch_v4a`)

## The problem
apply_patch (round 16, off by default until a real model judges it) takes a unified diff and ignores
everything after "@@". Two things follow:
- GPT models are trained on Codex's V4A patch format ("*** Begin Patch / *** Update File: path / @@ def f(): /
  lines / *** End Patch"; VS Code Copilot gives GPT models apply_patch for this reason, per the ideas log). The
  round 16 matcher happens to apply many V4A hunks anyway (the stray "*** End Patch" line is trimmed as one
  wrong context line), but it throws away the part of the format that carries information: the @@ anchor.
- A hunk whose lines occur more than once in the file cannot be placed and is refused. In the standard
  library, the old lines of a random 3-to-7-line hunk repeat often enough that this is a common refusal, and
  both formats models send already say where the hunk goes: V4A's "@@ def name(...)" lines, and the section
  heading git writes after the second @@ ("@@ -12,7 +12,8 @@ def name(...)").
- A unified diff for two files ("+++ b/a.py" then "+++ b/b.py") had all its hunks applied to the last file
  named; the round 16 code only kept the last path.

## What it does
Flag `apply_patch_v4a` (on by default; nothing changes unless apply_patch is offered). In harness/tools/patch.py:
- The parser reads V4A: Update File, Add File (creates the file; refused if it exists), End of File, and
  nested "@@" anchors on consecutive lines. Delete File and Move to are refused with a note to use the shell,
  where the permission and undo layers see them. parse_hunks keeps its old return shape, so the per-file
  middlewares (undo, receipts, lazy-edit guard, secret restore) find the file in a V4A patch too.
- A patch that names several files is refused with the list ("This patch changes 2 files (m.py, n.py) ...
  Send one apply_patch call for each file"), and nothing is written.
- Anchors are used only when a hunk does not match exactly once in the whole file, so every patch that
  applied before applies the same way:
  - V4A anchors name the block the hunk is in: the anchor line, through the next line indented no deeper (a
    header that spans lines is followed to where its brackets close). Nested anchors narrow the block.
  - git's section heading names the line before the hunk, not the block around it (git takes the nearest
    line above the hunk that its driver accepts). The hunk must start after a line beginning with the heading
    and before the next line git would have used instead: a def or class line at any depth for an indented
    heading (the python driver), a column-0 line for a column-0 heading that is not a def (the default
    driver), the later of the two for a column-0 def or class (either driver).
  - Every place the hunk's old lines stand is counted across all the regions the anchor can name; if more than
    one is covered, the hunk is refused ("still leaves 2 places where the hunk fits; add more context lines,
    or the enclosing class as another @@ line before it"). An anchor that is not a line in the file is named
    in the error.
  - End of File restricts a repeated hunk to the end of the file.
- The tool description adds one sentence about the format and about anchors (only when the flag is on).

## Evidence
Bench `python -m harness.tools.bench.patch_v4a --n 300 --seed S`, no model. Real code that is not this repo's:
the Python 3.13 standard library (113 top-level .py files). Each edit changes one line inside a def, with 1 to
3 lines of context, written in six formats; 300 edits whose old lines occur once and 300 whose old lines occur
more than once. Off is the round 16 matcher.

Old lines occur once: 300/300 placed right in every format, off and on, all three seeds (V4A included: the
old matcher already got these). Old lines occur more than once (placed right / refused / placed wrong, on;
off refuses all of them):

| format | seed 0 | seed 1 | seed 2 (held out) |
|---|---|---|---|
| unified, no heading | 0 / 300 / 0 | 0 / 300 / 0 | 0 / 300 / 0 |
| unified, git default heading | 176 / 124 / 0 | 154 / 146 / 0 | 156 / 144 / 0 |
| unified, git python-driver heading | 201 / 99 / 0 | 188 / 112 / 0 | 193 / 107 / 0 |
| V4A, no anchor | 0 / 300 / 0 | 0 / 300 / 0 | 0 / 300 / 0 |
| V4A, innermost def | 203 / 97 / 0 | 188 / 112 / 0 | 202 / 98 / 0 |
| V4A, class and def chain | 267 / 33 / 0 | 244 / 56 / 0 | 254 / 46 / 0 |
| most an anchor can place (copies in different def/class chains) | 269 | 250 | 259 |

- With the full chain of anchors, 97 to 99% of the hunks an anchor can place get placed; the rest are refused,
  never misplaced. With the innermost def alone, about two thirds; git headings, about half to two thirds.
- Placed wrong is 0 in all 10,800 runs. It was not on the first version: the git python-driver heading misplaced
  4 of 600 hunks on seeds 0 and 1 (it read the heading as the enclosing block, and a heading shared by two
  defs, such as subprocess.py's two _execute_child, let a region that held two copies drop out as
  "ambiguous" so the other region won). Both fixes (heading = the line before; count copies across all
  regions) were made after seeing seeds 0 and 1; seed 2 was run once, after.
- An earlier sample also showed a class header spread over several lines ("class X(\n    Base,\n):") ending
  the block at its closing line; fixed by following the header's brackets.
- Tests: tests/test_tools_patch_v4a.py, 19 tests (update, nested anchors, an anchor naming two places refused,
  git heading as the line before, heading ignored with the flag off, unknown anchor named, End of File, Add
  File and its lint check, existing file not overwritten, two files refused in both formats, Delete/Move
  refused, undo covers a V4A patch, description per flag). The round 16 tests and fuzz bench are unchanged.
- Suite 806 OK; efficiency check clean. Ablation: full vs -apply_patch_v4a identical (35/36, 4.676, 703 steps;
  apply_patch is off in full). With apply_patch on (full+apply_patch_tool), the flag adds the description
  sentence: 35/36 both, cost 4.729 to 4.743 over 36 episodes (+0.3%), same steps; the simulated model never
  calls apply_patch, so the gain can only show on a real model, which is also where apply_patch itself waits.

## For the lead
No core change. If apply_patch is turned on for GPT-family models (the per-model tool sets idea in the ideas
log), this is the format they send; a real-model run comparing edit success with and without the flag would
settle it, and needs an API key and Pranjal's yes for that run.
