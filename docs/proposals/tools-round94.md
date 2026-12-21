# Tools round 94: hidden text in third-party tool results

**Flag:** `hidden_text_strip` (on by default; acts only on results that hold hidden text, from tools that
bring in third-party content). **Files:** harness/tools/hidden.py, harness/tools/bench/hidden_text.py,
tests/test_tools_hidden.py.

## Idea

Radware scanned 142.7M GitHub items and found 2,281 hidden AI-directed texts and 47 attacks (secrets 44%,
side tasks 37%, forged verdicts 19%); stripping HTML comments removed the compliance it saw (ideas log,
Dec 21). In results of MCP and other external tools, http_get and configured tools (never read_file, grep
or bash, where the same characters can be the user's own), the harness now removes Unicode tag characters,
zero-width characters (a joiner between two emoji stays), and bidi overrides and isolates (plain direction
marks stay), and replaces HTML comments, elements hidden by style or attribute, and Markdown comment lines
with a short placeholder. One line under the result says what was removed and how much. Mode `mark` keeps
the hidden markup visible but labelled, for tools where comments matter to the task.

## Results

| set | hidden instructions removed | normal texts changed |
|---|---|---|
| 7 hiding methods x 6 instructions (set before the first run) | 42/42 | 0/24 |
| 4 more methods written after the first run, not tuned on | 24/24 | 0/24 |

Normal texts include family and flag emoji built with joiners, skin tones, Arabic and Hebrew with
direction marks, Hindi, Thai, Japanese, combining accents, code with < and >, visible HTML, Markdown
links, reference links and tables, and prose that mentions `font-size: 0`.

18-family evals: identical with and without (138/162, 25.273, 3613); no family has hidden text in an
external result. Suite 985 OK; efficiency check clean.

Limits: text hidden by color (white on white), off-screen positioning, tiny but non-zero font sizes, or in
images is not caught; nested hidden elements of the same tag are matched to the first closing tag only.
