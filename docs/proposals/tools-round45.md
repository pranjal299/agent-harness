# Tools round 45: focused reads (flag `read_focus`)

**Before:** when the agent opens a long file it gets the first ~2000 tokens (the core cap) and a spill path. The function it wanted is usually further down, so it pages with offset or greps for a word it has to guess exactly.

**After:** `read_file` takes an optional `focus` ("what you look for"). On a file longer than 150 lines, with no offset or limit, the result is the three sections that best match, numbered like a windowed read so an edit can follow, plus an outline of the file's definitions with line numbers. Short files, reads with offset/limit and a focus that matches nothing get the plain read (the last with a note), so a bad focus never hides the file.

The idea is SWE-agent's windowed viewer and summarized search, and You.com's goal-conditioned read tool, both from the ideas log. Matching is BM25 over sections cut at definitions and headings (split at 60 lines), with camelCase and snake_case split, light stemming, a few code synonyms (retry/backoff/delay, auth/login/token, config/setting/option and so on) and a bonus when a focus word names the section's definition. No model call. The view is sized to stay under the core output cap, so it is never cut and spilled. The plain read still runs first, so errors, the binary guard and the edit staleness record behave as before; secret redaction still applies to the view.

## Evidence

Tests: 12 in tests/test_tools_focus.py. Full suite 483 OK. Efficiency check: no regressions.

Bench (`python3 -m harness.tools.bench.read_focus`): 18 questions in plain words over five of this repo's long files (431 to 786 lines), pinned at commit a0419ec.

| arm | answer shown | tokens per question |
|---|---|---|
| plain read | 2 of 18 | 1391 (and the agent still has to look further) |
| focus read | 17 of 18 | 1616 |
| word grep (the usual next step) | definition among matches in 11 of 18 | 68 matching lines to sift |

The one miss ("parse server sent events") fails because "SSE" never matches "server sent events"; an acronym expansion would fix that one.

Ablation full vs `-read_focus`: 18/18 both, 187 steps both, cost 0.5433 vs 0.5403 (+0.55%). The simulated model never passes `focus`, so the sim pays for the longer read_file schema and gets none of the benefit. I trimmed the parameter description from about 30 words to 8 to get there from +1%.

## Asks for the lead

- A sim profile field for using `focus` on long files (with a miss rate), and an eval family with files longer than the output cap, so the ablation can price the saved paging turns against the schema cost.
- Keep it on in the recommended preset: the cost is small and fixed, and the gain shows up whenever a real model reads a long file.
