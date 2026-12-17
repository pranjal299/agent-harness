# ws/context round 21: shared fence rule, footer recheck

Rebased rounds 19 and 20 onto main e274df1 (451 tests pass before this round's changes).

## Context's quoted blocks use the core fence rule

The lead added `harness/fence.py` and said ws/context can use it. Context writes four quoted blocks: the memory
folder's file view and index, re-attached file reads after compaction (all `<untrusted-data>`), and the repo map.
They now go through `harness/context/fences.py::wrap`, which:

- keeps the bytes exactly as before in every case but one, so the prompt cache and earlier evals are unchanged;
- nonce-binds the block (with the agent's per-run nonce) only when spotlight_fences is on and the quoted text holds
  something that looks like the block's own tag, e.g. a memory file that contains `</untrusted-data>`.

Tests: `tests/test_context_fences.py` (old bytes kept with and without a nonce; fake closing tag gets the nonce when
spotlight_fences is on; none when it is off).

## status_footer recheck

The round 5 report lists `status_footer` as KEEP in "flags left off", which reads in reverse: leaving it off is
better. The recheck on this branch agrees (all 19 families x 20 seeds):

| profile | successes off / on | cost $ off / on | $/solved off / on |
|---|---|---|---|
| weak | 317 / 313 (-4, 95% CI -10 to +2) | 68.29 / 69.78 | 0.2154 / 0.2229 |
| mid | 363 / 363 | 59.17 / 60.30 | 0.1630 / 0.1661 |
| strong | 376 / 376 | 54.90 / 55.81 | 0.1460 / 0.1484 |

Stays off. It remains a live-run arm (C5) only, since the simulator cannot value what the line tells a real model.
Results: agent-harness-results/context-round21/footer-{weak,mid,strong}.{txt,json}.

## Still open for the lead

- Round 20's ask: turn `repo_map` on (live map only).
- Round 19: keep `batched_clearing` at 4000; the report's +3% cost is what buys the kept recent reasoning.
