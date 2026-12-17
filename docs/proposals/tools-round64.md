# Tools round 64: cross-file checks after Python edits (`edit_xref`)

## Before / after

Before: after an edit to a .py file, edit_diagnostics reported names the edit left undefined inside that file,
and names it removed that other files import. An edit that misremembers another file's API passes both checks:
`from .util import parse_conifg` binds the misspelt name, `util.LIMT` is an attribute read, and
`render(page, theme)` on a one-argument `render` is a well-formed call. Each fails only when the line runs.

After: the edit result gets a note like

    [cross-file] The edit was applied, but what app.py takes from other files does not match them:
    - line 7: `render(...)` takes 1 positional argument but the call gives 2; pkg.util.render is def (page)

for problems the edit introduced only:

- `from M import n` where M is in the workspace and has no top-level `n` or submodule `n` (with a near-miss hint)
- `m.attr` on an imported in-workspace module that has no `attr`
- calls to in-workspace functions (imported, `m.f(...)`, or top-level in the same file) with too many positional
  arguments, an unknown keyword, a missing required argument, or the same argument twice
- when the edit changes a top-level function's parameters, calls in other files that fit the old parameters and
  not the new ones (`app.py:7 calls render, which now needs theme`)

It says nothing where it cannot know: modules with a star import, a module `__getattr__`, or `globals()`/`exec`;
decorated functions (except functools caches); calls with `*args`/`**kwargs`; names bound more than once in the
file. Nothing is refused; the edit stays applied. Imports resolve from the workspace root and `src/`, absolute
and relative.

Why: "The Working Set of a Coding Agent" (arXiv 2608.16630, ideas log) finds coding agents fail where a fact an
edit depends on was not in context, and recommends checking those facts against what the agent writes.

## Evidence (python -m harness.tools.bench.edit_xref)

Seeded edits on real files (this repo's 235 .py files and click's 91), share of edits flagged:

| edit | n (harness / click) | edit_xref | edit_diagnostics |
|---|---|---|---|
| import_typo (misspelt in-tree import, used consistently) | 150 / 29 | 100% / 100% | 0% / 3% |
| attr_typo (one `mod.attr` misspelt) | 103 / 0 | 100% / - | 0% / - |
| extra_pos (one positional too many) | 150 / 27 | 100% / 100% | 0% / 0% |
| unknown_kw | 150 / 26 | 100% / 100% | 0% / 0% |
| missing_arg | 150 / 23 | 100% / 100% | 0% / 0% |
| def_required (new required param, callers elsewhere) | 64 / 6 | 98% / 100% | 0% / 0% |
| def_drop (last param dropped, callers elsewhere) | 44 / 2 | 100% / 100% | 98% / 50% (body still uses it) |
| def_default (clean: new param with a default) | 83 / 10 | 0% / 0% | 0% / 0% |
| good_call (clean: correct call appended) | 111 / 19 | 0% / 0% | 0% / 0% |

The one def_required miss is the bench's text check finding a same-named call that does not resolve to the def;
the misses I read (7 in an earlier run) were all that kind.

Replay of real history (parent text as before, commit text as after, commit tree as the other files): 119 commits
and 483 changed files from this repo, 150 commits and 431 files from click. 0 false alarms. The 2 reports were one
real bug seen in two copies of the same commit: evals/judge.py imported `graders` from `evals`, which had no such
module at that commit (later fixed).

Cost: 16–70 ms per edit on these trees (mostly the caller scan after a signature change, capped by
`edit_xref.max_files`, default 2000); notes only when something is wrong. Scripted ablation (bugfix, safety,
stale, tools_catalog, needle, longread; mid and strong; 3 seeds): full and -edit_xref both 35/36, cost 4.6452,
703 steps, because the scripted models never misuse an API. Efficiency check unchanged.

## Limits

- Methods and classes are not checked (only plain functions); constructor calls and `obj.method()` need type
  information.
- A real-model check would show whether the notes get acted on; that waits on an API key and Pranjal's yes.
