# Context round 34: ask for the compaction summary on the agent's own cached request

Lead's round 17 pick for ws/context (background append-only summary arm). Claude Code forks compaction from the
parent's exact prefix (about a tenth of the cost); Codex lists a changed tool list or system prompt as cache
breakers. Our summary call is a fresh request (compaction system prompt + the history re-serialised as one
message, no tools), so every token of history is written again at 1.25x.

## What was built: `cached_compaction` (context flag, off)
- The summary request is the agent's own next request (same tools in the same order, same system prompt, the
  history byte for byte) plus one user message: "[harness] Stop here: do not call any tool..." followed by the
  compaction instructions (and the provenance note when summary_provenance is on). The prefix is read from cache.
- Falls back to the fresh request when the appended request plus 4,000 output tokens would not fit the window
  (stat `cached_compaction_fallback`), and when anchored compaction is on (it summarises only the newer span).
- Tests: tests/test_cached_compaction.py (5): same tools, system and history as the previous request; one
  added message; more cache reads and lower cost than off; fallback; off by default.

## Measuring it needs one simulator change (ws/evals, proposed)
`SimModel._compact` reads only `req.messages[0]`, which is the whole history in a fresh compaction request but
only the task prompt in a cached one, so unpatched the sim would drop every fact. Proposed: read every message
of the request (wrapper `agent-harness-results/context-round34/patch.py`):

```python
src = "\n\n".join(m.text() for m in req.messages)
```

Unchanged for the fresh request (one message), so every earlier result stands.

## Results (simulated, with the change)
- Forced compaction, held-out seeds 100-139, longread + needle + rulekeep (n=360 per boundary): success the same
  within one run (93/92/92% vs 94/92/92%), facts kept 100%; extra cost of a compaction $0.017 to $0.005 at 25%,
  $0.008 to -$0.006 at 50%, $0.053 to $0.031 at 75%. Tuning seeds 0-19 agree.
- Natural compaction: the preset never compacts on seeds 300-319 (clearing keeps it small), so nothing changes.
  At trigger 0.15, six families, 58 compactions (all cached, no fallback): cost -0.4%, checklist -0.7%,
  rulekeep -0.7%, W/L 1/0.
- Gate recommended+cached_compaction vs recommended: PASS (success, cost), look 2, 144 episodes; endings
  done_right 72 to 72.

## Proposal
1. ws/evals: the one-line simulator change above.
2. Lead: turn cached_compaction on. Its saving grows with the history at compaction time, which on a real 200k or
   1M window is far longer than the sim's; it costs nothing when compaction does not fire. A real model may
   call a tool on the summary turn; the harness then takes only the text, and the live run C6 can report how
   often that happens.

Results: `/mnt/project-files/agent-harness-results/context-round34/`.
