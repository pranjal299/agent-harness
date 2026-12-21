# Context round 44: do old todo-list results need clearing at all?

Lead round 29 ask: the cache ledger shows checklist re-writing 19% of its cache writes, all after cleared
todo_write results. Each is small, and clearing one re-writes everything after it.

## Two answers tried (both parameters of cost_aware_clearing, default off)
- `context.clear_skip_tools=todo_write`: never clear todo results.
- `context.clear_trim_head=true`: a clear re-writes everything after its FIRST cleared result, so pick the
  later part of the batch whose net saving (freed x 0.1 x horizon - history after it x 1.15) is largest.
  A small early result (an old todo list, a short listing) is left out when clearing it costs more than it
  frees; the rest of the batch is cleared as before. Under window pressure (clear_pressure_frac) the whole
  batch is kept. Applies to age-based clearing and to episode eviction. Stat: clear_head_trimmed.
- tests/test_clear_trim_head.py (5).

## Results (preset as baseline, all 24 suite families, 3 profiles)
| arm | seeds | solved | W/L | cost | per solved task |
|---|---|---|---|---|---|
| never clear todo results | 960-964 (360 a side) | 315 -> 315 | 0/0 | +0.1% (checklist +1.3%) | $0.1715 -> $0.1717 |
| clear_trim_head | 960-964 | 315 -> 315 | 0/0 | -0.7% | $0.1715 -> $0.1703 |
| clear_trim_head, held out | 970-989 (1,440 a side) | 1290 -> 1290 | 0/0 | -0.8% (needle -3.7%, needle_crash -3.4%, bugfix_hard -1.2%, rulekeep -1.0%) | $0.1691 -> $0.1678 |

Main gate, `recommended` vs `recommended|context.clear_trim_head=true`: PASS after 144 episodes, success +0.0%,
cost -1% [-3%, +0%]; per solved task $0.1847 -> $0.1828, steps 28.7 both (context-round44/gate.json).

## Reading
- Clearing old todo results does pay in checklist: keeping them all costs +1.3% there. The todo results that
  are cleared sit among larger reads; the ledger's 19% is the bill for the whole batch, charged to its first block.
- What does not pay is putting a small result at the head of a batch. Leaving it out saves about 1% suite-wide,
  most on needle, and changes no outcome.

## Proposal
Set `clear_trim_head` to true in the preset (lead's call: it is a parameter of an ON flag, so it is a
DEFAULTS change in harness/context/flags.py, not a list entry). Left off on this branch until then.
