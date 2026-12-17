# ws/context round 22: anchored compaction (Factory); curate tool not built

Lead's picks for this round: an anchored compaction variant that summarizes only the newly cut span (Factory,
"evaluating compression"), and a model-called curate tool (CTXAgent, arXiv 2610.34425), both judged per profile.
Rebased round 21 onto main 0feafe9 first (rounds 19 and 20 are merged; repo_map is on in the preset).

## anchored_compaction (flag, off)

On the second and later compactions, the earlier summary is kept word for word and the summary call sees only
the history cut since then, with a note that an earlier summary covers the rest; the new summary is appended under
"Later work:". If the anchor grows past `context.anchor_max_tokens` (6,000), the next compaction re-summarizes
everything once. The first compaction is unchanged. Tests: `tests/test_anchored_compaction.py` (anchor kept and
not fed back to the summary call, off re-summarizes, fallback when too big, off in recommended).

## Results (simulator, 19 families x 20 seeds per profile)

| profile | arm | compactions (anchored) | facts dropped by summaries | successes | cost $ | $/solved |
|---|---|---|---|---|---|---|
| all | recommended, +/- anchored | 0 | 0 | identical | identical | identical |
| weak | heavy compaction | 341 | 1573 | 241 | 116.64 | 0.4840 |
| weak | heavy compaction + anchored | 343 (213) | 1460 | 241 | 114.51 | 0.4751 |
| mid | heavy compaction, +/- anchored | 40 (0) | 92 | 344 | 78.69 | 0.2288 |
| strong | heavy compaction, +/- anchored | 0 | 0 | 376 | 71.30 | 0.1896 |

"Heavy compaction" is recommended without clearing or eviction and with the trigger at 35%, the only setup where
compaction fires more than once per episode. With the shipped preset compaction never fires in these tasks, so the
flag changes nothing there.

Where it does fire (weak, heavy compaction), anchoring loses 7% fewer facts to summaries and costs 1.8% less, with
the same successes: the facts it saves are not the ones those failing episodes needed. Decision: keep it off; it is
harmless, and it is the variant to use if a long session ever compacts repeatedly. Worth an arm in the multi-turn
session family (ws/evals) or a live run, not a preset change. Results: agent-harness-results/context-round22/.

## curate tool (CTXAgent): not built

A model-called "drop these results / compact now" tool is decided by the model, so in the simulator the oracle
policy would decide when to call it, and the result would measure the policy I write, not the idea (same reason
retrieval over compacted history was not built in round 16). The paper's gain is mostly on strong models, where
our preset already keeps context well under the limit. Left for a live run.
