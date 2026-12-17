# Tools round 56: grep shows definitions first when it overflows (`grep_definitions_first`)

## What and why
grep lists matches in path order and stops at 50 lines. In a large tree, searching for a
name that is used a lot puts its definition past the cap whenever the defining file sorts late,
and the model sees fifty call sites and no definition. IDE agents get this from "go to
definition" (openJiuwen's active definition and reference tools in the research log; SWE-agent's
summarized search). This round gets most of that inside grep, with no new tool and no schema
change.

With the flag on (default), when grep finds more matches than it shows, lines that define a
matched name move to the top: up to 10, definitions of exactly the matched text before
definitions of longer names that contain it. The 50-line cap still holds (call sites at the
tail give way), a line `[N definition lines shown first]` says what happened, and the overflow
list still names every file with matches not shown. Under the cap, output is unchanged.

Definitions are recognised by language-neutral line patterns: `def`, `class`, top-level
`name =` and `name: T =`, `function`, `const/let/var`, `fn/func/fun` (Go receivers too),
`struct/interface/type/enum/trait/union`. Code: `harness/tools/fs.py` (`definition_name`, grep).

## Evidence (no model)
`python -m harness.tools.bench.grep_defs`: real trees, read only. Queries are top-level
functions and classes defined once whose search overflows the cap. "def shown" = the defining
line is in grep's output.

Seed 0 (the exact-name-first ordering was added after this seed's first run):
```
stdlib: 150 queries past the cap
  style    def shown off -> on   output changed   tokens off/on
  word     58.0% -> 97.3%        54.0%            967/965
  plain    38.7% -> 97.3%        76.0%            983/979
  call     71.3% -> 85.3%        20.7%            519/520
this repo (held out tree): 36 queries
  word     63.9% -> 97.2%        36.1%            1325/1325
  plain    47.2% -> 97.2%        63.9%            1341/1334
  call     63.9% -> 69.4%         5.6%            729/728
```
Seed 1 (held out): stdlib word 56.7 -> 97.3%, plain 37.3 -> 97.3%, call 70.7 -> 84.7%; repo the same
as seed 0.

- Tokens do not change: the same number of lines is shown.
- `call` style (`name\(`) gains less because a class defined as `class Foo:` has no `(` on its
  def line, so grep never matches it; no ordering can show a line that does not match.
- With `word` and `call` patterns every line moved to the top defines the queried name. With
  `plain` patterns 57 to 60% do; the rest define longer names containing it (`parse` finds
  `def parse_args`), which is what that search asked for.
- The remaining 2.7% misses are names whose file holds more than 10 other definitions that
  match (methods with the same name).

## Episode evals
Ablation (bugfix, safety, stale, tools_catalog; mid and strong; 3 seeds): 23/24, cost 0.6838,
229 steps with and without the flag. The eval workspaces are small, so grep never overflows
there. Suite 614 OK; efficiency check clean; grep_quality bench unchanged.

## For the lead
No core change. An eval with a large repo (hundreds of files) would show this and other
result-cap behaviour; that belongs with the tool-sensitive families proposed in round 52.
