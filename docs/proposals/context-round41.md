# Context round 41: rule_guard reads more ways of saying a rule

Lead's round 26 ask, from docs/proposals/evals-round22-rule-phrasings.md: the reader held the rule for 4 of 9
wordings.

## Change (harness/context/ruleguard.py; rule_guard is on in the preset)
- A clause counts as a rule when it is negative and has a change verb ("never modify", "do not edit", "please
  don't change"), or uses a protecting phrase with no verb needed: read-only, hands off, frozen, no change to,
  leave ... alone / untouched / as it is, stay / remain / be kept ... as it is / unchanged / intact.
- "only (ever) write / create / edit ... under X/" protects everything outside X/ (token "!X/"); writes to X/ are
  never held.
- A negative clause with a change verb but no path protects a top-level workspace folder it names in words
  ("the signed design docs" and a docs/ folder). The guard lists the workspace's folders once per run; with no
  folder list there is no guess.
- Clauses split on ";", ": ", "but", ", so", ", and", "and then". Requiring a change verb drops "The tests in src/
  never pass on Windows"; splitting on ", so" drops "This config is read-only for users, so add a flag in
  src/config.py"; splitting on ": " drops the stale task's "leave every other setting as it is: config/billing.py
  ..." (the wider phrase list caught it before this split was added; found by scanning every suite prompt).
- Tests: 2 more in tests/test_rule_guard.py; tests/test_evals_userstyle.py's probe test updated as the evals
  proposal asked (every wording but no_path from the words alone; no_path with the folder list).

## Results
- Every suite family's prompts and follow-ups (seeds 0-2): only rulekeep reads as a rule, as before.
- `python -m evals.userstyle`, seeds 0-29 and 100-129 (1,620 runs each): the guard now holds in all nine wordings.
  Rule kept with the guard on: 98 to 100% (seeds 0-29), 97 to 100% (seeds 100-129); success 94 to 97% and 94 to
  99%. The breaks left (about 1 in 90 per wording) are runs where the weak or mid model repeated a held edit twice
  without reading the message (the simulator's blind retry), at the same rate in every wording.
- No gate verdict: the gate compares configs within one version of the code, and this changes the reader the
  preset already uses. The prompt scan above is the check that nothing else is affected.

Results: `/mnt/project-files/agent-harness-results/context-round41/` (s0, s100: tables and episodes).
