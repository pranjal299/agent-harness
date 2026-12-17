# Proposal: let the checklist oracle repair a line the harness points at (ws/planning, round 3)

Owner of the file: lead (`evals/tasks/checklist.py`). Status: proposed.

## Why
`request_checklist` (new, off) reads settings.ini at finish and refuses when a requested
`key = value` line is missing or mangled, quoting what is there now, e.g.
`in [core] set drain_ttl = 798 (see docs/change_04.md) [now: (drain_ttl = 798]`.
On `recommended()` with 10 seeds x 3 profiles it fires on 9 of the 10 failing checklist episodes and
on no other family. But the oracle's `_done` looks only at whether an earlier `edit_file`'s
new_string contained `key = val`, so it believes the item is done and finishes again; the gate costs
+1.8% and changes no outcome. A real model shown the quoted line would fix it.

## Change
In `ChecklistTask.policy`, treat item i as not done when the latest finish refusal names it with a
`[now: ...]` that is not exactly `key = val`, and re-apply it (read settings.ini, then an edit that
replaces the quoted line). Gate it on the refusal text so runs without the flag are unchanged.

## How to judge it
Rerun `recommended` vs `recommended +request_checklist` on checklist (60 seeds). Expect weak 20/30
to move toward 29/30 if the mechanism works; no other family should move (they never fire).
