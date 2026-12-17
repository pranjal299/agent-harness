# ws/context round 20: repo map

Lead's pick for ws/context this round: "a repo map at session start" (Aider's ranked repo map, backlog line 80).

## What was built

`repo_map` (flag, off) in `harness/context/repomap.py`, two parts:

- **Start map**: files and their `def`/`class` lines with line numbers, capped at `context.repo_map_tokens`, appended
  to the first user message before the first request (so it is one cached block and edits nothing).
- **Live map**: after each turn, the definition sites of known symbols that the newest tool results name, as a tail
  note in grep's `path:line: text` form, each site given once. This is Aider's "rank by what the chat mentions"
  made append-only. The index re-reads a file when its mtime changes, so line numbers follow edits.

Both are append-only: `tests/test_repo_map.py` checks zero history edits with clearing and eviction off.

## Results (simulator, recommended preset, all 19 families x 20 seeds per profile)

| profile | arm | successes | cost $ | $/solved | steps |
|---|---|---|---|---|---|
| weak | recommended | 317 | 68.29 | 0.2154 | 10514 |
| weak | + live map only | 318 | 68.01 | 0.2139 | 10392 |
| weak | + 1k start map + live | 318 | 68.42 | 0.2152 | 10394 |
| weak | + 1k start map only | 317 | 68.59 | 0.2164 | 10477 |
| mid | recommended | 363 | 59.17 | 0.1630 | 8795 |
| mid | + live map only | 363 | 58.81 | 0.1620 | 8652 |
| mid | + 1k start map + live | 363 | 59.15 | 0.1629 | 8652 |
| mid | + 1k start map only | 363 | 59.45 | 0.1638 | 8763 |
| strong | recommended | 376 | 54.90 | 0.1460 | 7932 |
| strong | + live map only | 376 | 54.62 | 0.1453 | 7800 |
| strong | + 1k start map + live | 376 | 54.92 | 0.1461 | 7800 |
| strong | + 1k start map only | 376 | 55.17 | 0.1467 | 7903 |

All the change is on the two code families (other families have no source files to map):

- **Live map**: bugfix and bugfix_hard steps -11 to -18%, cost -6 to -11% on all three profiles; weak bugfix_hard
  +1 success (18 to 19). It replaces the search step between "test X failed" and "read the function".
- **Start map (1k tokens)**: +4 to +14% cost on bugfix, few steps saved, because a capped map of ~360 definitions
  rarely holds the one that matters. Turned off by default (`repo_map_tokens` = 0).

Results: agent-harness-results/context-round20/repomap-{weak,mid,strong}.{txt,json}, driver `sweep.py`.

## Caveats

The sim's bug-fix policy treats a `path:line:` hit like a grep hit, which is what a real model would see, but it
never misreads a map line or chases an irrelevant one. Real repos have more same-named symbols than the sim; the
live note gives at most 6 sites per turn and each once. The start map may help more in repos the sim lacks
(unknown layout, no failing test naming the symbol).

## Ask to the lead

Turn `repo_map` on in the preset (live map only, the new default). It saves cost on code tasks on every profile and
changes nothing elsewhere. Left in RECOMMENDED_OFF until you decide, since the preset is yours.

Sleep-time summaries (the other pick): not built this round; it needs a multi-query-per-context task to show a gain.
