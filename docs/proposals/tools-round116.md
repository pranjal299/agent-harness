# Tools round 116: name the function or class around each grep hit

From the ideas log part 4: SWElsp (arXiv 2612.29124) added language-server symbol names to grep hits and
traceback frames and cut cost per task 10 to 21% on SWE-bench Multilingual with resolve rate equal or up;
AgentConnect (Aug 2026) measured 3.2 follow-up reads per task with inline code context against 15.2 with
locations only. Our grep shows `path:line: text` and nothing about where the line sits, so the model reads
around each hit before it can say which function calls what.

## What it does (harness/tools/grepscope.py, new flag grep_scope, default on)
Middleware wrapping the built-in grep. Each hit in a source file gets `  [in Client.connect]` at the end of its
line; the `path:line: text` part is unchanged, so anything parsing grep output the old way keeps working.
- Python: from `ast` (classes, functions, async functions, nested; decorator and def lines belong to the outer
  scope).
- Other languages: an indentation rule over definition heads (def, class, fn, func, fun, function, struct, impl,
  method shorthand, typed Java/C#/C++ heads including `Class::name`, arrow-function fields). Control-flow blocks,
  callbacks and literals are transparent. When the innermost enclosing head looks like a definition the rule
  cannot read, the hit gets no tag rather than an outer one, so a tag is at worst less specific, not a different
  function.
- Data files (json, yaml, md, csv, lock...) and files over 1 MB are left alone. Scopes are cached per file and
  rebuilt when size or mtime changes. Options: grep_scope.max_chars (60), grep_scope.max_bytes,
  grep_scope.indent_rule (false = Python only). Stat grep_scope_tagged.

## Evals (harness/tools/bench/grep_scope.py)
A. Tag accuracy on hand-labelled files, labels written before each set was first run:

| set | hits | right | innermost right, outer name left off | wrong | no tag |
|---|---|---|---|---|---|
| 1: JS, TS, Go, Rust, Java, Ruby, C# (first run 18/25, 7 wrong; then used to fix the rule) | 25 | 25 | 0 | 0 | 0 |
| 2: Kotlin, PHP, Swift, C++, JS object methods (first run 4/15; then used to rework the rule) | 15 | 8 | 6 | 0 | 1 |
| 3: Scala, Lua, Dart, Elixir, TS class fields, Go (written after the rework) | 17 | 13 | 1 | 0 | 3 |

The honest fresh-code number is set 3's first run: 11/17 right, 2 tags that named only the class (Lua
`function Queue.push`, a TS arrow-function field), 0 naming a different function, 3 with no tag. Both causes were
then fixed in the rule. The rework after set 2 made the rule leave a hit untagged when unsure; before it, a tag
could name the outer class for a method head the rule did not know.
Dev check: the indentation rule against ast on this repo's 21,513 Python code lines agrees on 21,451; the 62 others
are parameter lines of multi-line signatures (rule says the method, ast the class).

B. Callers task (generated Python + JS repo, 60 call sites, "which functions call charge_card"), simulated agent
that reads the 40 lines above an untagged hit: off 74 calls, 18,341 result tokens; on 1 call, 846 tokens; 0 wrong
answers in both. This is an idealized reader; it shows the reads a tag can replace, not a model's real savings.

C. Size: 20 greps over harness/ cost 18,416 tokens off, 21,532 on (+16.9%). One avoided 40-line read pays for
about 25 tags.

## Checks
Suite OK on rerun (first run had one MCP slow-server timeout, not related, passed on rerun). Efficiency: no
regressions. 18-family ablation full vs -grep_scope identical (138/162, 25.273, 3613 steps): the families' greps hit
top-level lines, so 0 tags. grep_quality bench unchanged; grep_defs and code_search call grep without middleware.
Grep time with the flag on was within noise (5.4 s vs 5.8 s for 5 greps over the repo).

## Limits
- The indentation rule is a heuristic: Allman braces, multi-line heads and odd modifiers are handled, but a file
  formatted without indentation gets wrong or no tags. Set grep_scope.indent_rule false to keep Python only.
- +17% grep output size on code-heavy searches; a model that never asks "which function" pays it for nothing.
- Not measured with a real model; the eval families have no task where the enclosing function matters.
