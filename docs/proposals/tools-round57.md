# Round 57: `missing_path_hints`

## What it does

When `read_file`, `edit_file` or `apply_patch` fails with "File not found", the error now names the file the model most likely meant ("Did you mean src/app/util.py?", or up to three close matches). For a failed `edit_file`, the usual "use write_file to create it" hint is replaced by "Edit the existing file rather than creating a new one, unless a new file is what you want." When `write_file` creates a new file whose path is very close to an existing one (score at least 0.85), the result adds a short `[path]` note naming the existing file.

Code: `harness/tools/paths.py` (middleware `MissingPathHints`, flag `missing_path_hints`, on by default). Extras: `path_hints.max_files` (20000), `path_hints.max` (3). Stats: `path_hint_misses`, `path_hint_suggested`, `path_hint_new_file_notes`.

## Why

arXiv 2608.16630 ("The Working Set of a Coding Agent") reports a small model inventing the contents of a missing file in 3 of 8 trials and recommends that a missing read comes back as an explicit, useful error. A bare "not found" leaves the model to guess; a named near match turns a wasted step (or a duplicate file) into one correct read.

## Evidence

Bench: `python3 -m harness.tools.bench.path_hints` takes real files from this repo (314 files) and the Python standard library (657 files sampled), breaks each path in one realistic way, and checks whether the right file is the first suggestion and in the top three. 300 cases per kind, seeds 0 and 1 agree within a few points. Seed 1:

| Mistake | Repo first / top 3 | Stdlib first / top 3 |
|---|---|---|
| main kinds (dropped dir, missing prefix, extra prefix, typo, plural) | 99–100% / 100% | 89–99.7% / 92–100% |
| sibling dir | 99.1% | 95% |
| case, separator swap | 100% | 100% |
| two typos | 85.7% / 90% | 77% / 81.3% |
| typo in a directory name | 98.7% | 88% / 93% |
| extension left off | 99.7% | 89.7% |

How honest these numbers are: the main kinds were used while writing the scorer. The held-out kinds (sibling dir, case, separator swap, two typos) were checked once before tuning, at case 69/71%, separator 89/75%, two typos 67/46%, and then the scorer was tuned on them, so their final numbers are no longer held out. The fresh kinds (directory typo, extension left off) were written before that tuning; the extension case scored 0% until a rule for it was added, the directory typo case scored 90–99% untouched.

False alarms: for genuinely new paths, a read hint or write note appears in 0–0.7% of cases. Cost is 3–9 ms per lookup (one directory walk, capped at 20000 files).

Ablation (`full` vs `-missing_path_hints`, 4 families, 2 profiles, 3 seeds): identical, 23/24 solved, same cost and 229 steps. The scripted models never request a missing path, so the flag never fires in these episodes; it changes nothing when the path is right. Its value needs a real model to measure, which waits on an API key and Pranjal's yes.

Tests: `tests/test_tools_paths.py` (11 tests). Full suite 625 OK, efficiency check clean.
