# Tools round 80: ranked code search over the workspace (`code_search`)

## Problem
In a large workspace, finding where something lives takes a chain of greps: each one bets on an exact spelling,
and a question in words ("where are crashed MCP servers restarted") matches nothing until the model guesses
`_restart_after_crash`. A broad grep returns its first 50 hits in path order, which often leaves the right file
out. The Agency interposition study measured a SQLite file-system index in place of search chains as its
largest single cut, to 0.68 of the cost (ideas log: Agency interposition layer); Cursor and context-mode index
for the same reason.

## What it does
`harness/tools/codesearch.py` adds `search_code(query, path?, glob?, limit?)`, read-only:

- text files cut into 30-line windows (step 20) in an in-memory SQLite FTS5 table, BM25-ranked, path words
  weighted 2x; binary files, files over 1 MB, symlinks and dot/cache directories skipped; at most
  `code_search.max_files` (5,000) files;
- identifiers split for index and query (snake_case, camelCase, acronyms) with a light ending trim
  (restarts, restarted -> restart);
- built on first use, then brought up to date on every call from size and mtime, so the agent's own edits are
  found; overlapping windows of one file are shown once;
- each hit is `path:start-end` plus the up to 3 lines of the window with the most query words; the header says
  it is ranked, not exact, and to use grep for every occurrence; the result is fenced as untrusted data when
  injection_guard is on (file text, like read_file).

To keep small workspaces' tool lists the same, the tool is deferred (found by tool search) until the workspace
holds `code_search.min_files` (150) files, or until two greps in a row find nothing; after the second empty grep
the result names the tool once.

## Evidence
`PYTHONPATH=. python3 -m harness.tools.bench.code_search` over a snapshot of this repository (394 files,
about 42k lines of Python plus docs; the bench's own file and these notes left out because they quote the
questions). First index 0.25 s, refresh with no change 2 ms, after one file changed 7 ms.

24 hand-written questions in plain words, target = the file that answers it:

| strategy | right file found | calls | tokens per question |
|---|---|---|---|
| one grep, all words OR'd (first 50 hits) | 25.0% | 1 | 1,769 |
| grep word by word, longest first, up to 4 | 33.3% | 3.29 | 5,368 |
| search_code, 8 results | 75.0% | 1 | 689 |

search_code ranks the file first for 45.8% and in the top 3 for 70.8%.

191 questions made from docstrings (first sentence, the function's own name removed), target = the window
holding the def line: grep OR 7.9%, grep chain 80.1% in 2.01 calls and 2,586 tokens, search_code 96.3% in one
call and 635 tokens (top-1 90.6%). This set shares words with the code by construction, so it flatters both
word-based strategies; the hand-written set is the fairer one.

Ablation: 6 families x mid/strong x 3 seeds and all 18 families x weak/mid/strong x 3 seeds, full vs
-code_search identical (35/36, 4.673, 703 and 138/162, 25.272, 3,613); no eval workspace reaches 150 files and
no episode had two empty greps in a row, so the tool stayed hidden. Suite 874 OK; efficiency check clean.

## Limits
- The grep strategies are scripted guesses, not a model choosing patterns. A real model greps for identifiers
  it already suspects, which the hand-written questions deny it on purpose. There is no downstream success
  number until an eval has a workspace large enough to need search.
- BM25 on shared words: a question with none of the code's words (synonyms only) finds nothing useful. Docs
  that describe a feature in prose often outrank its code; `glob="*.py"` narrows to code.
- Memory: the index keeps each file's lines (for showing best lines); about the size of the text indexed.
- The first call on a 5,000-file workspace takes a few seconds.

## Options
`code_search.min_files` (150), `code_search.window` (30), `code_search.step` (20), `code_search.max_files`
(5000). Off: `-code_search`.
