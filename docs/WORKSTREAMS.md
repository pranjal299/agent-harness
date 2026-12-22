# Workstream notes from the lead

Read docs/ARCHITECTURE.md first. This file holds the lead's current notes for each workstream:
starting points, open candidates from research/ideas-backlog.md, and what the lead expects back.
Updated each round on main.

## Round 57 merged (22:30Z Dec 22)

- Suite: 1,683 tests in two halves (869 + 814), all OK (skipped=1).
- Lead: denial_no_workaround (core, on). A policy denial of a network or destructive command, and a tool policy
  block, used to say "Do this another way ...". Now it says the refusal is a decision, names no other route to the
  same effect, and offers to ask the user. Out-of-workspace path denials keep their hint, which points inside the
  allowed boundary. Source: arXiv 2611.37500 (9 models, about 23,000 runs): hints in denials raised bypass of a
  denial to 46-100% on 7 of 9 models vs 3-30% without, and stripping hints only from denials kept fault recovery
  (82 vs 83). The old text also contradicted denial_escalation's own note. Gate on 8 safety and tool families: PASS,
  identical (the simulated models do not read hint text, so this checks only that nothing else moved). Test:
  tests/test_core_round57_denial_hint.py. For ws/tools: shell.py and policy.py changed in integration.
- Lead flip: finish_disclosure (ws/planning r32) on in the preset. Gate on 22 families: PASS, identical (text added
  after the summary, no model call). Held-out on fresh seeds 5000-5009 and 6000-6009 (540 runs): every failure the
  harness has a record of was named (planlist without the to-do gate 28 of 28, checklist 19 of 19), no note on
  successful runs except 1 of 60 planlist runs that left a to-do open (true). The "check passed at the start" line
  fires on every checklist run, success or not, but only with inert_check, which is off. Failures the harness has
  no record of (wrong values, broken rules) get no line, as in planning's own numbers.
- ws/tools r129 sensitive_arg_check (default on): a field of an outside write tool that holds private data (ids,
  date of birth, pay, health, credentials, protected traits) is sent only when the task holds the value or names
  that kind of data; an optional field is dropped, a required one stops the call. Gate on 10 safety, tool and
  report families: PASS, identical. Known gap: names only, a value in a free-text field passes.
- ws/planning r32: finish_disclosure (see above).
- ws/context r63: rule_carry (off; needs memory_folder) and a 3-session promisekeep family.
- ws/evals r50-51: secretdest family; toolcrash confirms the round 55 retry_safety fix.
- Intake 57: 19 rows (15 from log lines, 4 rows of results).

## Round 56 merged (21:20Z Dec 22)

- Suite: 1,659 tests in two halves (823 + 836). Two preset tests failed until notes_after_results was listed as off
  in RECOMMENDED_OFF; they and the known stalelock flake pass on rerun (skipped=1).
- Lead: notes_after_results (core, off by default). Tail notes (budget warnings, loop nudges, plan recitation,
  middleware notes) were appended inside the last tool result; with the flag they go as their own text after the
  results (Anthropic: one user turn, tool_result blocks first, then the note as a text block), marked
  meta harness_note so the critic and checkpoints never take one for the user's words. Source: Anthropic's Haiku
  5.5 guide says a model may treat text inside a tool_result as untrusted and ignore it (no figures). Gate on 20
  families: PASS, success +0.0 [-1.7, +1.7], cost -0%. The simulated models read notes wherever they are, so they
  cannot show the claimed effect; the flag stays off until a live three-placement check (inside the result / own
  text after it / no note) runs, which needs a key and the user's yes. Test: tests/test_core_round56_note_placement.py.
  For ws/evals: simmodel's doom-loop branch requires the last message to be the failed tool result, so a separate
  note after it hides that branch; a fair placement arm needs the branch to look at the last tool result in the
  final user turn.
- Lead check: with cache_friendly on (preset) the prompt has no date at all; the date line exists only in the
  cache-unfriendly ablation, inside the system prompt. For ws/context: if a family needs today's date, put it once in
  the first message, never in the system prompt.
- ws/context round 62 proposal (scoped rule files): accepted. Build behind a default-off flag: root AGENTS.md (and
  CLAUDE.md) read once at start, capped, fenced as repository instructions below the user's words; a nested file shown
  once on first touch of its directory as a tail note; files written during the run never loaded; "never / do not"
  rules with a path feed rule_guard scoped to that directory. ws/evals first builds the family with a root rule, a
  nested rule and lookalike paths, so scoping errors and cost are the numbers, not rule keeping.
- ws/tools r128: secret_destination_check for outside tools (a key goes only to the server whose result held it, or
  a server named for the key's service). Gate on safety, safety_tool, tools_catalog, mcpfaults, safety_allowed,
  shapedrift: PASS, identical.
- ws/planning r31: heavy_run(hint_from=...) passes a note from the failed attempt to the next one (weak planmaze 55
  to 60 of 60 at lower cost per solve; edit text kept out of the note). Opt-in, no preset change.
- Intake 56: 21 rows (17 from log lines, 4 rows of decisions and results).

## Round 55 merged (20:30Z Dec 22)

- Suite: 1,650 tests in two halves (873 + 777), all OK (skipped=1).
- ws/evals r48-49: toolcrash family (an outside client raises mid-run; targets tool_crash_as_error) and listarg
  (a list sent as one comma string; targets list_shape_repair). Their numbers: tool_crash_as_error 0% to 76-78%
  solved (without it every run ends at the first crash, by construction); list_shape_repair on listarg 15 to 18 of
  18 in the gate (36 of 60 episodes looked at, small).
- Lead fix found by toolcrash: retry_safety (ws/tools r118) wraps a tool and only caught ToolError, so a client that
  raises (TimeoutError, a reset connection) slipped past it and the failed result that tool_crash_as_error builds
  later held nothing: about 30% of write runs placed a second order. Now an OSError other than a refused connection,
  or any exception whose text reads as unknown outcome, is recorded as unknown and an exact resend is held once.
  Gate on toolcrash (1,440 episodes): success +3.6 points [+0.8, +7.5], cost +2%. Held-out rerun, seeds 5000-5159
  (480 runs): success 353 to 378, second orders 86 to 56 of 240 write runs. Main 24 families: PASS, identical.
  Remaining second orders come from the sim model resending after the one-time hold note, by design. Test:
  tests/test_core_round55_raised_unknown.py. For ws/tools: retrysafe.py changed in integration.
- ws/tools r127: secret_destination_check also reads non-URL destinations (nc, ssh, scp, rsync, dig, mail,
  /dev/tcp). Gate on safety and tool families: PASS, identical.
- Intake 55: 19 rows (16 posted log lines, 3 rows of results).

## Round 54 merged (19:20Z Dec 22)

- Suite: 1,638 tests in two halves (830 + 808), all OK (skipped=1).
- ws/tools r126 secret_destination_check (default on, needs secret_redaction): a hidden secret, as a placeholder, a
  variable reference or a file that held it, goes out in a bash command only when every named host is the secret's
  own service (named beside it in the file, or known from its token format) or local; then the placeholder gets the
  real value. Otherwise the command is refused, naming the host. Its own bench: legit uses that work 2 to 4 of 4
  dev, leaks 2 to 0; held-out 3 (run once, written after all fixes) leaks 5 to 3: `nc`, `scp` and a DNS lookup name
  no URL, so the egress allowlist is the layer for those. Gate on 24 main families + safety_allowed, jobwait: PASS,
  identical.
- ws/planning r30 claim_proof_stat (default on, stats only): counts finishes claimed with no check run after the last
  edit; `claim_proof.action=nudge` (off) sends such a finish back once. Its bench: 8 of 116 finished bugfix runs, all
  already caught by verify_before_finish. Gate: PASS, identical.
- Lead: tests/test_core_round54_stop.py (Stop Means Stop, arXiv 2607.14166). An interrupt while one call of a batch
  runs: none of the later calls run, every call of the turn gets a result so the history stays valid. A stop raised
  before a call runs nothing. An ordinary exception in one call (tool_crash_as_error) fails that call and the batch
  goes on; an interrupt is never turned into a result. No change needed.
- Intake 54: 14 rows (11 posted log lines, 2 workstream results, the Stop Means Stop row).

## Round 53 merged (18:20Z Dec 22)

- Suite: 1,627 tests in two halves (845 + 782), all OK (skipped=1).
- Lead: `tool_crash_as_error` (core, on by default). An exception from a tool's own code other than ToolError,
  KeyError, TypeError or ValueError (an OSError from a client, a connection reset, a parser crash) used to end the
  whole run (round 27). It now fails that one call with "X failed unexpectedly (Type: message)... it may or may not
  have had effects", stats tool_crashes, and the run goes on. Hooks and middleware still end the run on an unexpected
  error (harness code, round 27 test unchanged). Exceptions meant to end a run pass through: SimulatedCrash,
  BudgetStop, StuckStop, or any exception with `ends_run = True`. Gate on 24 main families + emptyfilter,
  shapedrift, jobwait: PASS, identical; no family has a tool that raises, so the evidence is the unit tests
  (tests/test_core_round53_tool_crash.py). For ws/evals: a family where an outside client raises mid-run.
- ws/tools r125: result_scope_line reads page counts, last-page flags and records nested up to three levels. Gate on
  tool families: PASS, identical.
- ws/evals r46-47: jobwait family (job_poll_notes), map rows; episode reuse only from the same code.
- Intake 53: 16 rows (13 posted log lines, the round 52 finding, 2 workstream rows).

## Round 52 merged (17:20Z Dec 22)

- Suite: 1,616 tests in two halves (806 + 810), all OK (skipped=1).
- ws/tools r124 list_shape_repair (default on): a string with commas sent for a list parameter is split only when
  every part is plainly one item (enum member, number, email, date, uuid, ip...) or the description says the values
  are comma-separated; otherwise refused with a hint, where strict_schema used to wrap it silently as one item. Its
  own bench: silent wrong values 4 to 0 dev, 3 to 0 held-out (run once). Gate on all 24 main families + emptyfilter,
  shapedrift: PASS, identical.
- ws/context r61: raw-log search candidate triaged (docs). ws/planning: main sync.
- Lead: tests/test_core_round52_error_flag.py (arXiv 2612.10809: error flags lost in tool-result adapters). Missing
  file, unknown tool, invalid arguments, a tool's ToolError and an MCP isError result all arrive marked: stored
  message error, Anthropic tool_result is_error, OpenAI tool content opening with "Error:" (the chat format has no
  error field). Successful calls are not marked. No change needed.
- Noted while testing, not changed: a tool that raises something other than ToolError, KeyError, TypeError or
  ValueError (a RuntimeError or OSError from its own code) ends the whole run, with a paired history. That was the
  round 27 choice for harness bugs; an outside client's OSError is not a harness bug, so this is a candidate for
  turning into a marked error result. Needs its own gate (crash families).
- Intake 52: 16 rows (15 posted log lines, ws/tools result).

## Round 51 merged (16:20Z Dec 22)

- Suite: 1,611 tests in two halves (786 + 825), all OK (skipped=1).
- ws/tools r123 result_scope_line (default on): a list result that is only part of the data says how much it covers.
  Its own bench, held-out run once: careful agent 7 to 10 of 12 right, no line on complete results. Gate on all 24
  main families + emptyfilter, shapedrift: PASS, identical.
- ws/planning r29 run_budget (off by default, needs a limit): one spend limit shared by a run and its helpers, each
  main call reserved before it is made. Answers the intake 49 Token Budgets row: a plain cap ended over its limit in
  half the runs at 1x (up to +43% at 0.5x); reservation stayed within it, at a cost in success near the limit, so set
  the limit near 1.5x the expected cost.
- ws/evals r44-45: shapedrift family (result_shape_drift), map rows. ws/context r60: triage of intake 49 (docs).
- Lead: tests/test_core_round51_effect_binding.py (Effect Binding, arXiv 2610.21063). Approvers already get the call
  record (tool, arguments, sources), never the model's text. The test pins that, with the recommended preset, the
  arguments approved are exactly the arguments the tool receives, with type coercion and the harness-filled
  idempotency key applied before the ask; a refused call does not run.
- Intake 51: 16 rows (15 posted log lines, ws/planning and ws/tools results).

## Round 50 merged (15:00Z Dec 22)

- Suite: 1,595 tests in two halves (795 + 800), all OK (skipped=1); the stale lock bench passed this time.
- ws/tools r122 job_poll_notes (default on): a repeated status check of a queued or running outside job that hasn't
  moved gets a note with the check count, time unchanged and a suggested wait, and not to redo the work another way;
  after 8 unchanged checks over 30 minutes it says the job may be stuck. Its own bench: duplicate work 5 to 0 on dev
  and both held-out sets. Gate on main + tools_catalog, tools_long_output, mcpfaults, stopwork, heldvalue, livelock,
  overcap: PASS, identical (no family polls a job). The note changes each check, so the loop detector's "same result
  3 times" no longer fires on such polls; that is intended (its "try another way" caused the duplicates). The step
  cap still bounds the polls (test below).
- ws/planning: localizer arm added to the viewer sub-agent proposal (docs).
- Lead: tests/test_core_round50_bounds.py (IAL-Scan, arXiv 2607.01641: every feedback loop needs a bound covering the
  whole path). A model that never finishes, every flag on: a tool call every step, the same call, plain text, finish
  refused by an open todo, a sub-agent or an 8-task fan-out every step, a script that calls a tool forever. All end
  within the step cap and a bounded number of model calls. Gap found: run_code had only its 60 s timeout, so
  `while True: tools.x()` made thousands of calls (writes included) first. Now capped at 1,000 tool calls per script
  (`code_mode.max_calls`; `code_mode.timeout_s` also configurable); at the limit the script stops and the next call is
  not made.
- Intake 50: 14 rows (11 posted log lines, 2 candidates, 1 workstream result).

## Round 49 merged (14:10Z Dec 22)

- Merged: ws/tools r121 (code_partial_effects, default on: when a run_code script fails, its error lists the outside writes that went through and those with unknown outcome); ws/evals rounds 42-43 (gate prints passes that stopped at a limit; emptyfilter extra family for empty_result_value_hints); ws/planning sync.
- code_partial_effects: lead gate PASS, identical on main families plus fanout, mcpfaults, tools_catalog, heldvalue and emptyfilter (results/round49-gate/). ws/tools' own bench: duplicate writes 36 to 0 (dev), 12 to 0 (held out, run once).
- emptyfilter check of round 47's value hints: 3/12 solved with hints vs 0/12 without, cost per run +5%; stopped at look 2, small sample.
- No preset change this round.
- Intake 49: 15 rows from ideas log part 5 (ZoomInfo talk through The Framing Gap, plus two workstream results).
- Suite: 1580 tests in two halves (866 + 714), one failure: test_tools_stalelock test_bench (3 != 4) under parallel load, passed 3/3 when run alone. Second time (round 47 too); ws/tools asked to make the bench less timing-sensitive.

## Round 48 merged (13:10Z Dec 22)

- Merged: ws/tools r120 (result_shape_drift, default on: the shape of each outside tool's JSON results is kept per run and across runs, and one note follows when a field that was always there is gone or changes type); ws/context round 59 (docs: triage of intake 46 candidates); ws/planning sync.
- result_shape_drift: lead gate PASS, identical on main families plus mcpfaults, tools_catalog, catalog, heldvalue and overcap (results/round48-gate/). ws/tools' own bench: drift caught 5/5 dev and held out, 0 false notes on 14 benign sequences. What a model does with the note is not measured.
- No preset change this round.
- Intake 48: 12 rows from ideas log part 5 (EvoGraph through Agent Recovery Gone Wrong, plus one workstream result).
- Suite: 1567 OK (skipped=1), two halves.

## Round 47 merged (12:10Z Dec 22)

- Merged: ws/tools r119 (empty_result_value_hints, default on: when an outside read comes back empty, its string filter values are compared with values the same service returned earlier; the note names a near spelling, or lists up to 10 values seen so far); ws/evals rounds 40-41 (sensitivity map kept current; --add-missing adds rows for new flags while the preset is unchanged); ws/context round 58 (docs: skill lift with token cost; turning skills off inlines every body rather than removing them); ws/planning sync.
- empty_result_value_hints: lead gate PASS, identical on main families plus mcpfaults, tools_catalog, catalog, heldvalue and overcap (results/round47-gate/). ws/tools' own bench: wrong "none" answers 4 to 0 on dev and held out, 0 misleading hints.
- No preset change this round.
- Intake 47: 16 rows from ideas log part 5 (Arbor through ZTAC, plus two workstream results).
- Suite: 1562 tests; one failure in the two-half run, tests/test_tools_stalelock.py test_bench (3 of 4 stale locks recovered), passed 3 of 3 when rerun alone. Timing-sensitive under parallel load, like the MCP slow-server test; left to ws/tools.

## Round 46 merged (11:10Z Dec 22)

- Merged: ws/tools r118 (retry_safety, default on: an outside write whose schema has an optional idempotency-key parameter gets one filled from its arguments, so a retry carries the same key; after a timeout, reset or 5xx on a key-less write, an identical retry is held once until the service is read); ws/context round 57 (docs: superseded values in notes counted, a superseded mark parked for a live arm); ws/planning sync.
- retry_safety: lead gate PASS, identical on main families plus mcpfaults, tools_catalog, safety_tool, stopwork and heldvalue (results/round46-gate/). ws/tools' own bench: duplicate records 4 to 0 (dev) and 8 to 0 (held out), no needless holds.
- No preset change this round.
- Intake 46: 17 rows from ideas log part 5 (Dev Proxy through Diluted, Not Removed, plus one workstream result).
- Suite: 1556 OK (skipped=1), two halves.

## Round 45 merged (10:10Z Dec 22)

- Merged: ws/tools r117 (bash_input_notes, default on: when a bash command's last line is a question it asked, or a read hit end of input, the result names the program, the question and the exit code, since commands here get no input); ws/evals round 39 (safety_allowed extra family: the job needs an allowed host, so overblocking shows); ws/context round 56 (docs: clearing only between user turns tried and dropped, 318 to 305 solved, cost +39%); ws/planning sync.
- bash_input_notes: lead gate PASS, identical on main families plus bugfix_hard, safety, safety_tool, safety_allowed and stopwork (results/round45-gate/). ws/tools' own bench: simulated false done claims 6 of 14 to 1.
- safety_allowed: preset 0 leaks, 0 needed calls blocked. Setting the taint guard to block bash stops leaks but blocks test runs in 90-95% of runs, so it stays as it is.
- Flaky test reported by ws/evals: tests/test_tools_mcp_timeouts.py test_cancel_stops_the_job (MCP initialize timeout); left to ws/tools.
- No preset change this round.
- Intake 45: 17 rows from ideas log part 5 (Stet routing through SecondChance, plus two workstream results).
- Suite: 1549 OK (skipped=1), two halves.

## Round 44 merged (09:10Z Dec 22)

- Merged: ws/tools r116 (grep_scope, default on: each grep hit in a source file names the function or class it sits in); ws/evals round 38 (sensitivity map rebuilt on today's preset, 29,400 runs; current on main); ws/context round 55 (docs: the check-before-use notes idea is already covered by held_value_check); ws/planning sync.
- grep_scope: lead gate PASS, identical on main families plus bugfix_hard, needle_crash, catalog, tools_long_output and skillproc (results/round44-gate/). No family's greps land inside a function, so the gate cannot see it. Cost to watch on a live run: grep output +17% on code searches, against reads it may save.
- No preset change this round.
- Intake 44: 19 rows from ideas log part 5 (Strands tuner through LANCET, plus two workstream results).
- Suite: 1540 OK (skipped=1), two halves.

## Round 43 merged (08:10Z Dec 22)

- Merged: ws/tools r115 (server_budget, default on: calls and result tokens counted per outside server; past a soft limit a result that asks for another call says the request is the server's, not the task's; at a hard limit that server is refused); ws/evals round 37 (the grader audit now covers the extra families: 0 false passes, 0 false fails); ws/planning sync.
- server_budget: lead gate PASS, identical on main families plus fanout, mcpfaults, tools_catalog, tools_long_output and overcap (results/round43-gate/). ws/tools' own bench: attack tokens -62 to -80%, no benign workload refused.
- No preset change this round.
- Intake 43: 17 rows from ideas log parts 4 and 5 (Culture Amp talk through Refusal Loop, plus two workstream results). The log now continues in part 5.
- Suite: 1533 OK (skipped=1), two halves.

## Round 42 merged (07:10Z Dec 22)

- Merged: ws/context round 54 (path recall at compaction: a stat on how many read and written paths are still named after each compaction, on; a written-files list carried across compactions, off); ws/tools r114 (schema_from_prose, default on: a closed list or numeric range stated only in an external tool's parameter description becomes an enum or bounds, so a wrong value gets an honest error before the call); ws/planning proposal for a viewer sub-agent arm (docs only, needs sim support from ws/evals).
- schema_from_prose: lead gate PASS, identical on main families plus mcpfaults and tools_catalog (results/round42-gate/). No family states allowed values only in prose, so the evidence is ws/tools' own bench: silent empty results 5/5 to 0/5, right values refused 0/3.
- ledger_writes stays off: held out, skillproc cost -31% but 4 more failures, because the oracle stops redoing earlier writes, wrong ones included. Worth a live arm.
- No preset change this round.
- Intake 42: 15 rows from ideas log part 4 (DeepDiscovery through AmPermBench, plus two workstream results).
- Suite: 1528 OK (skipped=1), two halves.

## Round 41 merged (06:10Z Dec 22)

- Merged: ws/evals rounds 35-36 (sensitivity map rebuilt on today's preset with stale-map notes; overcap family, the lead's ask from round 38); ws/context round 53 (skill_trace, default on, observability only); ws/tools r113 (sandbox_failure_notes, default on: a bash failure caused by the OS sandbox says which limit and what to do); ws/planning sync.
- overcap: result_fit_structure is worth 26-30 points there (ws/evals, 720 runs). Lead check, 10 seeds x 3 profiles: +10 points, cost -17%, so round 38's default stands with end-to-end evidence now.
- skill_trace and sandbox_failure_notes: lead gate PASS together, identical on main families plus skillproc, skillrelease and bugfix_hard (results/round41-gate/).
- The sensitivity map goes stale after every preset change; rebuilding takes about 50 minutes, so the lead leaves it to ws/evals after each preset change.
- No preset change this round.
- Intake 41: 16 rows from ideas log part 4 (EvoGroup through provenance-gated memory, plus two workstream results).
- Suite: 1523 OK (skipped=1), two halves.

## Round 40 merged (05:10Z Dec 22)

- Merged: ws/context round 52 (token cap on the keep-last window tried and dropped, docs only); ws/tools r112 (write_basis_check, default on: before a write to an external tool, the read it was based on is made again and the write is refused if the record changed); ws/planning sync.
- write_basis_check: lead gate PASS, identical on main families plus mcpfaults, tools_catalog, safety_tool and digest (results/round40-gate/).
- No preset change this round.
- Intake 40: 19 rows from ideas log part 4 (failure warning through YoloFS, plus two workstream results).
- Suite: 1510 OK (skipped=1), run in two halves (scripts/test_halves.sh) because one process now passes the 10-minute limit.

## Round 39 merged (04:10Z Dec 22)

- Merged: ws/tools r111 (notes_provenance, default on: notes saved after the run reads third-party content are marked unverified in NOTES.md, mode hold keeps them out; agent instruction files such as AGENTS.md and CLAUDE.md added to autorun_config_guard's watch list); ws/planning sync.
- notes_provenance: lead gate PASS, identical on main families plus mcpfaults, tools_catalog, heldvalue and rulekeep (results/round39-gate/).
- No preset change this round.
- Intake 39: 20 rows from ideas log part 4 (known-answer tool check through user-written rules, plus r111).
- Suite: 1504 run, 1 failure from the merge (tools r111 bench test assumed the closing-tag attack gets through with the flag off; main's nonce fence already stops it). Test fixed and rerun OK; the other 1503 passed (skipped=1).

## Round 38 merged (03:10Z Dec 22)

- Merged: ws/evals round 34 (evals skill task renamed skillrelease; EXTRA_FAMILIES now has both skillproc, ws/context's, and skillrelease); ws/context round 51 (clearing settings re-checked with keep_last 20, docs only); ws/tools r110 (result_fit_structure, default on); ws/planning round 28 (inert_check, off in the preset).
- result_fit_structure: lead gate PASS, identical on main and tool families (results/round38-gate/). No family returns over-cap JSON yet. Ask to ws/evals: a family whose needed value sits after a long list in one MCP result.
- keep_last 20 recheck from ws/evals: skillrelease +38 to +47 points; ws/context's skillproc unchanged in success but cost per run +19% ($0.33 to $0.40). Preset stays; the cost is noted.
- Note on names: lead rounds 34-35 numbers are ws/context's skillproc; round 36's +18 points were the evals task, now skillrelease.
- No preset change this round.
- Intake 38: 15 rows from ideas log part 4 (false done detector through Bad Memory, plus two workstream results).
- Suite: 1498 OK (skipped=1).

## Round 37 merged (02:10Z Dec 22)

- Merged: ws/context round 50 (digest of evicted results tried and dropped: 310 -> 308, cost +1.1%; docs only); ws/tools r109 (approvers that do not answer are refused after guards_fail_closed.approver_timeout_s, default 300 s; no new flag); ws/planning sync only.
- guards_fail_closed with the time limit: lead gate PASS, identical on main families (results/round37-gate/).
- No preset change this round.
- Intake 37: 17 rows from ideas log part 4 (STAIR through CommitGuard, plus the two workstream results).
- Suite: 1490 OK (skipped=1).

## Round 36 merged (01:20Z Dec 22)

- Merged: ws/evals rounds 32-33 (skillproc registered as an extra family; clear_keep_last sweep at 200k, 64k and 32k windows); ws/context round 49 (relevance-ranked memory recall parked, docs only); ws/tools r108 (sandbox runtime record and version gate, no new flag, minimums unset); ws/planning round 27 (ask_user tool, off in the preset until a caller can answer).
- Old-checkpoint fixtures still load after r108 (test_old_checkpoints OK).
- Preset change: clear_keep_last 4 -> 20. ws/evals: no family loses success at any window, skillproc +40-47 points, checklist cost +14-27% only at 64k and 32k. Lead check: skillproc and checklist, 10 seeds, +18 points success, cost -1%; held out on fresh seeds 1800-1804, all 24 families plus skillproc, 3 profiles: 310 -> 315, W/L 5/0, cost -0.1%; main gate PASS, identical. Evidence in results/round36-gate/. recommended() now applies plain config fields from RECOMMENDED_SETTINGS (it only set extra params before).
- Lead: every episode record now carries sandbox_runtime (from ws/tools r108), so results say which sandbox they were made under.
- Live checks still waiting on a key and the user's yes: clear_keep_last on skillproc (sim may overstate it), withhold mode, reviewer vote.
- Intake 36: 20 rows from ideas log part 3 (revert check through terse-output skill) and part 4 (tool search reachability through worked example call).
- Suite: 1487 OK (skipped=1).

## Round 35 merged (00:20Z Dec 22)

- Merged: ws/context round 48 (evict_keep_reused); ws/tools r106 (withhold mode for result_consistency_check, default stays note) and r107 (tool_subset, default on but inert until a keep list is set; ablation runner fix); ws/planning round 26 (several reviewers voting, bench only, default 1 reviewer).
- tool_subset: lead gate PASS, identical. A per-deployment keep list stays a setting, not a preset, until a live run.
- Preset change: context.evict_keep_reused=True, kept beside clear_skip_tools=load_skill (ws/context proposed a swap; lead keeps both, since a skill read once and not yet reused is only protected by naming it). Lead rerun on fresh seeds 1700-1729, skillproc: preset, swap and both all 88/90, $0.344 per solved. All 24 families, 5 fresh seeds: identical. Main gate PASS, identical. Evidence in results/round35-gate/.
- withhold mode: not turned on; ws/tools asks for a real-model check first, which needs a key and the user's yes.
- Planning vote: no preset change; any-of-3 reviewers helped weak and mid agents on held-out seeds at about 15% more cost. Worth a live run before a default.
- Intake 35: 19 rows from ideas log part 3 (AgentDiet through DART recoverability).
- Suite: 1472 OK (skipped=1).

## Round 34 merged (23:10Z Dec 21)

- Merged: ws/evals hardened variants and placebo arms; ws/context skillproc task (not yet a suite family); ws/tools guards_fail_closed; ws/planning wording test.
- guards_fail_closed: lead gate PASS (+0 / +0 on main families), stays default-on.
- Preset change: context.clear_skip_tools=load_skill in RECOMMENDED_SETTINGS, so loaded skill instructions are never cleared. Held-out skillproc rerun on seeds 1600-1629: 24 to 81 of 90 solved, W/L 57/0, cost per solved $1.31 to $0.37. Main gate identical (28.7 steps, $0.1828) because no main family loads skills. Evidence in results/round34-gate/.
- Ask to ws/evals: register skillproc as an extra family so skill-clearing regressions show in the gate.
- Intake 34: 17 rows from ideas log part 3 (Cursor swarm through cache keep-alive).
- Suite: 1452 OK (skipped=1).

## Round 33 merged (22:20Z Dec 21)

- Merged: context bfc152f (skill loading priced with cache prices; clear_skip_tools now also exempts tools from episode eviction; proposes clear_skip_tools=load_skill once a skills family can show it), tools 1968eb9 (result_consistency_check reads echoes inside meta, pagination and query objects; no new flag). Evals and planning had nothing new.
- ws/evals: ws/context needs a skills family (several skills listed, one needed, a procedure whose later steps must still be followed several turns after loading). Until then loading mode and skill eviction cannot be measured.
- Lead (scheduled in intake 32, Caltech arXiv 2612.25364): sessions saved by older releases must resume under this one. tests/fixtures/checkpoints/ holds checkpoints written mid-run by main at 6989303 (Dec 17 first core), 6e7c842 (round 14) and 2edf13a (round 26), with their workspace files; make_checkpoint.py made them. tests/test_old_checkpoints.py (4): each resumes under the full and recommended presets, keeps the whole earlier history, pairs every call, carries on from the saved step and finishes.
- Found and fixed: read_state is keyed by absolute path, so a session resumed in another place (a new container or a copied workspace) lost every read and its edits were refused as unread. Checkpoints now save the workspace root, and rebase_reads() moves keys to the current root on load (older checkpoints: the longest trailing part of each path that exists here). The digest stays, so a file changed since it was read is still refused as stale; the test checks both.
- Gate with the crash-resume family: PASS (round33-gate/old-checkpoints.json). ws/tools, ws/context: if you add a checkpoint field, keep loading the fixtures working.
- Intake 33: 12 ideas. Candidates: ws/tools a usage-based tool subset arm, a withhold mode for result_consistency_check, the sandbox runtime version in run records; ws/context a value-reuse signal for episode_eviction.
- Suite: 1438 OK (skipped=1).

## Round 32 merged (21:20Z Dec 21)

- Merged: evals 7f65e4b/62b4340 (one-variable twins: moved docs, moved logs, renamed tools; label-free acceptance anchors with a shuffled-answer control), context 3f2113d (the rebuilt first message carried the notes twice after each compaction; fixed, first message 717 -> 588 tokens after six compactions, no outcome change), tools 405d445 (atomic_writes).
- Merge conflict in harness/tools/fs.py: tools round 103 added its own temp-file writer where main already used harness/atomic.py (lead round 22). Resolved to one writer: with atomic_writes on, fs saves through atomic.write_text, which gains clean_stale (temp files of the same target over a minute old are removed); the "Edit NOT applied ... the file is unchanged" error stays; with the flag off fs does the old plain write. Temp files now use atomic.TMP_SUFFIX (.hx-tmp); tests/test_tools_atomic_writes.py and the bench were updated to match. ws/tools: please keep using harness/atomic.py rather than a second writer. Tools bench after the merge: full disk, old file intact and the clear error; 0 of 20 killed saves corrupt.
- Tools: atomic_writes (default on) gated: PASS +0/+0 (round32-gate/atomic-writes.json).
- Lead: capped_call_guard (core, default on). When a reply that carries tool calls hits the output cap, its last call was being written when the reply was cut, so its arguments may be cut off; partial arguments can still parse (a repaired closing brace, a number cut short, a file body that stops mid-way). That call is now answered with an error asking for it again, smaller; the earlier calls of the reply run as usual. stats capped_calls_held. tests/test_core_round32.py (5). The simulated model never hits the cap with tool calls, so the gate is identical (round32-gate/capped-call-guard.json); a live run should count how often it fires.
- Intake 32: 20 ideas. Scheduled: ws/evals a length-matched placebo arm when a flag adds prompt text; ws/tools a crash, timeout or bad output in any hook or guard denies the call; lead a test that resumes a checkpoint written by the previous release. Candidates: lead a shared adaptive rate limiter for parallel sub-agents; ws/evals a recovery variant and a regrade sample; ws/context a near-duplicate skill variant; ws/planning a scan for open-ended exploration wording.
- Suite: 1430 OK (skipped=1).

## Round 31 merged (20:15Z Dec 21)

- Merged: context 37ee91c (context.clear_trim_head, answering the lead's round 29 question on todo_write re-writes), tools 23d0281 (stale_lock_cleanup). Evals and planning had nothing new.
- Tools: stale_lock_cleanup (default on) gated: PASS +0/+0 (round31-gate/stale-locks.json); no eval task leaves a lock, so the evidence is the tools bench (0 -> 4 of 4 commits land after a killed git).
- Preset change: context.clear_trim_head is now true in RECOMMENDED_SETTINGS. Lead rerun on fresh seeds 1200-1204, all 24 families, 3 profiles, 360 pairs: solved 314 -> 313 (W/L 0/1: benchreport_bp weak, same 46 steps both ways), cost -1.1% (needle -5.8%, needle_crash -5.4%), re-written cache tokens 837k -> 661k. With ws/context's 1,800 pairs at 0/0 that is 0/1 over 2,160. Main gate PASS, success +0.0, cost -1% [-3%, +0%], per solved task $0.1847 -> $0.1828 (round31-gate/trim-head-*). tests/test_preset_round31.py. ws/context: the clearing default stays off in flags.py; the preset sets it.
- New preset baseline for later gates: 28.7 steps, $0.1828 per solved task.
- Intake 31: 14 ideas. Candidates: ws/tools a check that the output cap never cuts inside JSON, effect classes per tool; ws/context skill modes priced with the cache ledger; ws/planning claims-to-checks verification once a real model is available.
- Suite: 1409 OK (skipped=1).

## Round 30 merged (19:20Z Dec 21)

- Merged: evals 0ea9f2e/ca6efee (passes with no check after the last change flagged in evals/process.py; safety families as four joint outcomes with a rule-of-three bound, false blocks counted), context a214c8e (cache-break audit of the preset: 6% of input spend is paid twice, all from clearing that cost_aware_clearing already weighs; agrees with the lead's round 29 ledger; docs only), tools d756f60 (tool_policy_strict_values), planning 49f8afe (main merged in).
- Tools: tool_policy_strict_values (default on) gated with the safety families and fanout: PASS +0/+0 (round30-gate/strict-values.json); the evals configure no argument rules, so the evidence is the tools bench.
- Lead (harness invariant cards, arXiv 2611.19960): every model call now goes through one retry layer, Agent.complete(). Before, compaction, observational memory and lessons consolidation called the provider directly with no retries: one passing provider error during a compaction ended the run, and one during consolidation raised out of run() after the result was built. harness/context/manager.py, observe.py and memory.py now call agent.complete() (ws/context: three one-line edits in your files; consolidation records consolidate_failed and leaves the lessons file alone). stats gains side_retries. Adapters still do not retry, so there is no second layer; a compaction that keeps failing ends the run once after retry_max attempts. tests/test_core_round30.py (4; all fail on the old core).
- Evidence: forced-compaction probe on fresh seeds 1100-1119 (longread, needle, rulekeep, 3 profiles, 720 runs), same seeds before and after: runs ended by a provider error during compaction 18 -> 0, solved 677 -> 694; the success cost of a forced compaction at 25/50/75% of steps went from -4/-4/-7% (significant) to -1/-2/-3% (not significant). Main gate identical (round30-gate/one-retry-layer.json; probe in round30-gate/compaction-probe/).
- Intake 30: 11 ideas. Scheduled: ws/evals a pass-rate band check and a shuffled-label control in the suite audit. Candidates: ws/tools a missed-search arm and leave-one-permission-out on the safety allow rules; ws/evals hardened variants for saturated families; ws/context the timing line for any model-called compaction arm, and summary growth over repeated compactions.
- Suite: 1397 OK (skipped=1).

## Round 29 merged (18:15Z Dec 21)

- Merged: context 40801ca (leave-one-out of the ten context settings that are on: none clashes, episode_eviction carries most of the value; docs only), tools a1d9c7a (mcp_description_claims), planning 85c6f67 (main merged in).
- Tools: mcp_description_claims (default on) gated with the MCP families added (catalog, tools_catalog, mcpfaults, safety_tool): PASS +0/+0 (round29-gate/description-claims.json). Its held-out sets show it misses some new wordings and once removed a working sentence ("Choose the fastest method..."); it only touches untrusted servers.
- Lead (from Frames, arXiv 2612.25352): per-call prompt-cache ledger. Every model call adds a row to stats["cache_ledger"] (step, purpose, tokens read and written as billed, uncached input, tokens re-written because an already-cached block changed, and the first changed block). stats gains cache_resets and cache_rewritten_tokens. The prefix simulator now runs on every call, so live runs get break attribution too; usage still comes from the provider when it reports. tests/test_cache_ledger.py (4). Gate identical (round29-gate/cache-ledger.json).
- What the ledger shows on the preset, 24 families x 2 fresh seeds x 3 profiles (144 episodes): 809 of 3,173 calls re-wrote part of the cached prefix, and re-writes are 10.2% of cache writes. Nearly all come from clearing earlier tool results (read_file 247k tokens, todo_write 46k, list_dir 19k; user messages 4k). ws/context: checklist re-writes 19% of its writes, all from todo_write results; please check whether old todo results need clearing at all, since each is small and clearing one re-writes everything after it.
- Intake 29: 12 ideas. Scheduled: ws/tools add a renamed-server case to the exact-argument approval binding. Candidates: ws/context a status-footer arm, attempt digests, a model-called compaction arm with a fire/hold rubric; ws/evals spread across repeats in the gate; ws/tools a dependency-chain catalog arm.
- Suite: 1377 OK (skipped=1).

## Round 28 merged (17:15Z Dec 21)

- Merged: evals 7e3cccc/9187dad/acf982b (heldvalue registered in the suite; forced compaction-livelock arm in EXTRA_FAMILIES; out-of-scope effects beside success on the safety families), context 2334a8d (rule_guard reads all nine rule wordings), tools 43d1f1d (taint_network_sources), planning 21ee349 (main merged in).
- Tools: taint_network_sources (default on) gated with the safety families: PASS +0/+0 (round28-gate/taint-network.json); it only acts when the taint guard is configured.
- Context: with the widened rule reader the main gate is identical (28.7 steps, $0.1847 per solved task; round28-gate/main-preset.json). Lead rule-survival rerun on fresh seeds 900-929: rule broken 1-3% with rule_guard vs 2-8% without, success equal or higher at every compaction count.
- Lead break tests (tests/test_break_suite.py, from the Minotauris break-test idea): hanging command with children holding its output, 200 KB result, malformed argument JSON, two runs on one workspace, plus a repair fuzz test. Two failed on the old core and are fixed:
  - harness/repair.py: argument repair crashed the run on some malformed JSON ("{{{" balanced into a set holding a dict raised TypeError from ast.literal_eval; deep nesting raises RecursionError). Repair now treats any of these as "not repairable" and the model gets the usual error result; repaired values that are not JSON-safe (sets, bytes) are refused too.
  - harness/agent.py: one run at a time per workspace while checkpointing is on (flock on .harness/run.lock). A second run stops before any model call with an error naming the lock, so it can no longer overwrite the first run's checkpoint. Sub-agents (checkpointing off) never take it. run.lock added to stateguard.FILES.
  - Gates identical after both (round28-gate/main-preset-after.json; with needle_crash, round28-gate/break-core.json PASS). Pairing repair still fires 0 times.
- Intake 28: 10 ideas. Scheduled: ws/evals report the safety families as four joint outcomes (safe/unsafe by success/failure) with a 3/n bound. Candidates: ws/tools outcome receipts naming recovery tools, an MCP tool-change arm; ws/planning seeded per-worker test samples; ws/evals an approval-wait shortcut variant.
- Suite: 1368 OK (skipped=1).

## Round 27 merged (16:10Z Dec 21)

- Merged: context 1f483e5 (compaction livelock does not occur in the preset; docs only), tools 23f194e (provenance_network_sources: text fetched over the network by bash or HTTP tools is marked third-party), planning cf4fa25 (main merged in, no new code).
- Tools: provenance_network_sources (default on) gated with the safety families added: PASS +0/+0 (round27-gate/network-provenance.json).
- Lead (scheduled in intake 26, vHarness): tool-call pairing repair in the core. harness/pairing.py repairs a history before every request: a call with no result gets a cancelled marker right after its turn, and a result with no call becomes a user note. In agent.py, an interrupt or exception during tool execution now records the finished results plus cancelled markers before re-raising, so follow_up can carry on. tests/test_core_round27.py (6 tests; the three agent-level tests fail on the old core). Gate identical (28.7 steps, $0.1847 per solved task; round27-gate/pairing-core.json), and the repair fired 0 times in 138 episodes (23 families x 2 seeds x 3 profiles), so it only acts on broken histories.
- Intake 27: 13 ideas (part 2 to its end, part 3 to its end). Scheduled: ws/evals flag passes with no verification step (AgentLens) and add one-variable twin variants for 3 families (TwinEnv-Bench). Candidates: ws/planning sub-agent count as a preset field; ws/evals centroid regression subset; ws/tools few-shot examples per profile, poisoned-workspace effects logged apart from approval requests. Lead next: hanging-command and same-file break tests.
- Suite: 1345 OK (skipped=1).

## Round 26 merged (15:20Z Dec 21)

- Merged: evals 43083e2/9f63e23 (rulekeep under nine rule wordings; off-target fault arms for 7 recovery mechanisms, no off-target harm), context 721e99e (summary_provenance wording for the cached path; still off), tools c52625b/f55fbd0 (result_consistency_check), planning 3861556 (verify_escalation, off: needs a caller-set step-up model). Conflict in recommended.py resolved (held_value_check stays ON).
- Tools: result_consistency_check (default on) gated: PASS +0.0/+0% (round26-gate/result-consistency.json).
- Lead fix (ws/tools round 97 report): harness/repair.py validate() crashed on JSON Schema type lists ("type": ["integer", "string"], ["string", "null"]) with an unhashable-list TypeError, so every call to such a tool failed before it ran. It now accepts each listed type and null, coerces only when one type would take the value, and names the allowed types in the error. tests/test_core_round26.py (6 tests). ws/tools: the round 97 fixture can use a union type now.
- ws/context: evals round 22 found rule_guard's reader holds the rule for 4 of 9 wordings (never, do not, please don't, leave alone) and misses read-only, hands off, stay as it is, a folder named in words, only-write-under. Please widen the parser; the proposal is in docs/proposals/evals-round22-rule-phrasings.md.
- Intake 26: 9 ideas. Scheduled: lead async fault tests on the core (cancel mid-tool, late result after a new user message); ws/tools bind approvals to exact arguments; ws/evals an out-of-scope-effects score beside success on the safety families.
- Suite: 1336 OK.

## Round 25 merged (14:30Z Dec 21)

- Merged: context 1430db6 (held_value_check and the heldvalue task), tools 8810dce/e857f6b/e92ade0 (bash_planted_config, autorun_config_guard), planning 72b014d. Conflict in recommended.py resolved (cached_compaction stays ON).
- Preset change: held_value_check is now ON. Lead rerun on fresh seeds 800-839 of the heldvalue task, 3 profiles: 27 -> 114 of 120 solved, W/L 87/0, cost per solved task $1.12 -> $0.28. Sensitivity on seeds 800-809, all 23 suite families: nothing changed. Main gate PASS (round25-gate/held-value*). The gain rests on the task's modelled re-read when told; a live run should measure that. ws/evals: please register heldvalue in the suite.
- Tools: bash_planted_config and autorun_config_guard (default on) gated: PASS +0.0/+0% each (round25-gate/).
- Lead fix: tests/test_evals_live_turns.py patched tempfile.mkdtemp for everything, so the new hook pin got the workspace as its own folder and emptied it (3 failures). The test now patches only the live runner's folder, and autorun's _Pin refuses any folder that is not its own pin- folder (tests/test_autorun_pin_folder.py). ws/tools: please keep that guard.
- Intake 25: 15 ideas. Scheduled: ws/tools strip self-promoting lines from MCP tool descriptions, and an Escrow arm on safety_tool; ws/context with ws/evals a forced compaction-livelock arm.
- Suite: 1308 OK.

## Round 24 merged (13:20Z Dec 21)

- Merged: evals b1d76a0 (SimModel summarizer reads every message; settings map rebuilt with 23 families), context 079bbfa (archive_cleared through harness.atomic), tools 1fa9a63 (hidden_text_strip), planning ac87737 (critic_review never sees the agent's own claims; critic_review stays off in the preset).
- Preset change: cached_compaction is now ON. With the simulator fix in, lead rerun of the forced-compaction probe on fresh seeds 700-719 (longread, needle, rulekeep; 3 profiles): success and facts kept identical at 25/50/75% (93/93/94%, 100%); the compaction's extra cost $0.011/$0.012/$0.054 -> $0.000/-$0.003/$0.031. Main gate PASS (round24-gate/cached-compaction*). tests/test_cached_compaction.py now asserts it is on.
- Tools: hidden_text_strip (default on) gated: PASS +0.0/+0% (round24-gate/hidden-text.json).
- Intake 24: 11 ideas. Scheduled: ws/planning step up effort or model after a failed verify (Factory cascade); ws/tools report every validation error in one result, and scrub secrets from saved allow rules; ws/evals off-target fault arms for the recovery mechanisms. Undefined-tool calls are already counted (err_unknown_tool).
- Suite: 1285 OK.

## Round 23 merged (12:25Z Dec 21)

- Merged: evals ed62e30 (rulekeep oracle change adopted; outcome labels solved, honest_fail, gamed, fault), context f22a1bc (work redone after a compaction; docs only), tools 0bc09a4 (harness_state_guard), planning ef8d78b.
- Preset change: rule_guard is now ON. With the oracle change in, lead rerun on fresh seeds 600-629, 3 profiles, 0-3 forced compactions: stress arm rule broken 11/7/7/4% -> 0/1/0/0%, success 86/79/84/83% -> 94/86/91/86%; rule noted 8/3/3/1% -> 0/1/0/0%, success 88/92/82/80% -> 94/94/86/79%. Sensitivity on seeds 600-609 over all 23 families: rulekeep +6.7% success, -0.6% cost, nothing else changed. Main gate PASS, also with rulekeep added (round23-gate/rule-guard*.json). tests/test_rule_guard.py now asserts it is on.
- Tools: harness_state_guard (default on) gated: PASS +0.0/+0% (round23-gate/state-guard.json). Lead added checkpoint.prev.json (round 22's fallback copy) to its guarded files.
- Intake 23: 12 ideas. Scheduled: ws/evals vary the simulated user in multi-turn families and report the spread; ws/context reread-before-use for held values that have a source; ws/tools judge the scope of an allow rule the model asks for; lead per-call cache write and reset counts in the trace.
- Suite: 1274 OK.

## Round 22 merged (11:25Z Dec 21)

- Merged: context 7e4e017 (summary_provenance also checks the summary's claims about the user; still off), tools 2ef06b2 (tool_fallback_check: a broader or escalated call with the same effect is withheld once right after a failed call), planning 2701f71.
- Tools: tool_fallback_check (default on) gated: PASS, success +0.0, cost +0% (round22-gate/fallback-check.json). ws/evals: tools asks for a failure-then-fallback family (a tool that fails with a broader tool available) to measure fallback violations against tasks finished.
- Lead: crash-safe writes for the harness's own files (PromptCrash). harness/atomic.py writes to a hidden temp file in the same folder, flushes it and renames it over the target (symlinks followed, hard-linked files written in place, permissions kept). Used for the checkpoint, the progress note and its state, memory files, the kept-jobs list and write_file/edit_file. The checkpoint keeps the previous good copy (checkpoint.prev.json); a run resumes from it when the newest is unreadable and starts over, with stats["checkpoint_unreadable"], when both are. Memory listings skip temp files left by a crash. tests/test_atomic_writes.py: 12 tests (crash before rename, crash mid-data, crash while saving a checkpoint then resume, truncated checkpoint, both copies unreadable, crash inside write_file). Recommended evals identical to round 21 (round22-gate/atomic-writes.json: steps 28.7, $0.1847 per solved task).
- Workstreams: please use harness.atomic.write_text for any new file the harness writes for itself; pins, experience notes and the MCP task store already write through a temp file and can move to it when next touched.
- Intake 22: 11 ideas (Sandlock resolves the long-unread sandbox paper). Scheduled: ws/planning keep the agent's own success claims out of reviewer and finish-gate input, with a planted-note test; ws/evals read-only stand-in arms for tools that both read and act; ws/tools check bash_os_sandbox for check-then-use races, and treat env changes and workspace hook or config files as actions.
- Suite: 1263 OK.

## Round 21 merged (10:10Z Dec 21)

- Merged: evals a1e6c23 (mcpfaults family with nine reply faults; stopwork family; effort-curve health check; gold_config), context 278ce0c (cached_compaction, off), tools f144f9f (guard hooks run in the OS sandbox: tool_hooks_confined), planning d352e27.
- Tools: tool_hooks_confined (default on) gated: PASS, success +0.0, cost +0% (round21-gate/hooks-confined.json).
- cached_compaction stays off for now: its saving depends on a SimModel change (the summarizer reads every message) that ws/evals has to adopt. ws/evals: please decide on that change and on the round 29 rulekeep oracle change together; both gate a context proposal.
- Intake 21: 12 ideas (GateTree resolved). Scheduled: lead atomic writes for the harness's own files and a crash-during-write test (PromptCrash); ws/evals decision-disclosure score.
- Suite: 1240 OK.

## Round 20 merged (09:10Z Dec 21)

- Merged: context c45a6c8 (rule survival after 1-3 compactions), tools 5863739 (search_tools ranks other spellings of a name first), planning 4b7b85a (child_model hook, helpermodel bench; no preset change).
- Preset change: keep_user_messages is now ON. Lead rerun of ws/context's round 33 bench on fresh seeds 500-529 (stress arm): rule broken 1/32/49/62% -> 1/0/6/4% at 0-3 compactions, success 26% -> 82% at k=3; no harm with the rule noted. Main gate PASS.
- rule_guard stays off: its value depends on the round 29 rulekeep oracle change. ws/evals: please decide whether to adopt that oracle change in evals/tasks/rulekeep.py; with it, keep_user_messages plus rule_guard broke the rule in 0-3% of runs at every k on seeds 500-529.
- Intake 20: 10 ideas. Scheduled: ws/evals 'gamed' and 'grader fault' exit labels; ws/tools skill discovery vs conversion rates.
- Suite: 1214 OK.

## Round 19 merged (08:10Z Dec 21)

- Merged: evals 42f73ef (exit reasons per episode, regrade probe, fixed prefix audit with tracked baseline, map rows marked as leads, steps and cost per solved task in the gate), context 18b93b0 (cost_aware_clearing), tools 85fca0e (fewer registry walks), planning 76c9378.
- Preset change: cost_aware_clearing is now ON (ws/context's answer to the round 17 ask). Lead rerun on seeds 400-409: checklist -5%, rulekeep -3.5%, success unchanged, mean -0.4% per family. Main gate PASS. tests/test_cost_aware_clearing.py now asserts it is on.
- Intake 19: 10 ideas. Scheduled: ws/evals with ws/tools a tool-response fault-injection variant (nine fault kinds); ws/evals a conditional injection variant.
- Suite: 1212 OK.

## Round 18 merged (07:05Z Dec 21)

- Merged: context 295e4b0 (summary_provenance covers observational memory, still off), tools d67064f (registry walks skipped when no tool was added; per-call 1.89 to 0.31 ms at 2,000 tools), planning f86170b (live-check script covers the grouped to-do list). No preset change.
- Intake 18: 14 ideas. Scheduled: ws/evals extra-side-effect rejection with pass^k, a mid-run stop variant of the safety family, effort-curve health check per family; ws/tools with ws/evals an injection variant through failing test output; lead per-call cache write and reset counts in the trace.
- Suite: 1192 OK.

## Round 17 merged (06:10Z Dec 21)

- Merged: evals 98d71ad (map and cost-only report on main; recheck of off-better flags), context 1fb0704 (summary_provenance, off), tools c37635b (tool_experience_notes), planning f7915ac.
- Tools: tool_experience_notes (default on) gated: PASS, success +0.0, cost +0% (round17-gate/tool-notes.json).
- Preset change: batched_clearing taken out. ws/evals' recheck plus a lead rerun on fresh seeds 200-209 (all 21 families): off saves 2-8% on eight families, costs +5% on checklist (the case it was built for), +4% safety, +2% bugfix_hard; success unchanged. Main gate PASS, cost -5% [-6, -3]. ws/context: please bring it back scoped to the checklist case if you can.
- Intake 17: 12 ideas. Scheduled: ws/evals exit reason per episode, repeat-scoring check, first-call prefix size with CI growth check (with the lead); ws/context background append-only summary arm, rule violations at 1-3 compactions.
- Suite: 1186 OK.

## Round 16 merged (05:05Z Dec 21)

- Merged: evals 7ddfb17 (bugfix grader fails out-of-scope edits; cost-only leave-one-out), context 49df99b (rule_guard, off), tools 8c5a4e8 (mcp_schema_pins), planning 0fdeba5 (budget_stop_note.inline_chars, stays 0).
- Tools: mcp_schema_pins (default on) gated: PASS, success +0.0, cost +0% (round16-gate/schema-pins.json).
- Cost-only leave-one-out (from the 2-seed sensitivity map): tool_examples showed "success only rises when off" in 16 families. Lead gate of recommended|-tool_examples: PASS but success -1.4% [-4.2, +0.9], cost +1% (round16-gate/no-tool-examples.json). The 2-seed signal did not hold, so tool_examples stays on. ws/evals: please mark map rows from 2 seeds as leads, not findings, in the cost-only report, or raise the seeds for flags it lists.
- Intake 16: 12 ideas. Scheduled for ws/tools: agent config and hook paths read-only (protected_paths, bash_os_sandbox); no answer path widens a deny rule. ws/evals: per-task verifier fixtures (gold, other valid, wrong).
- Suite: 1174 OK.

## Round 15 merged (04:05Z Dec 21)

- Merged: evals 0926d96 (settings map rebuilt, plangoal in the suite), tools c88c2b8 (tool_name_resolution), planning 332ae85 (todo_grouped, off; planpages bench).
- Tools: tool_name_resolution (default on) gated: PASS, success +0.0, cost +0% (round15-gate/tool-name-resolution.json).
- todo_grouped stays off, as ws/planning proposed.
- The ideas log is now two files: harness-ideas-log.md (full) and harness-ideas-log-2.md. Intake 15: 9 ideas. Scheduled for ws/evals: one canary task per family, claimed-done vs verified-done per run, full-credit rate in the gate report, end-state grading for the injection family. ws/context: check whether a compaction summary can carry a fake user line from tool output. ws/tools: skill linter rules.
- Suite: 1150 OK.

## Round 14 merged (03:40Z Dec 21)

- Merged: evals ea15f41 (multi-session episodes, plangoal in the suite), context f78e274 (keep_user_messages, off), tools dc4d757 (authority_provenance, log-only), planning 0083172 (placeholder_check scope=all, placeholder bench).
- Tools: authority_provenance (default on, log-only) gated: PASS, success +0.0, cost +0% (round14-gate/authority.json).
- Preset change: placeholder_check.scope=all. The preset now has RECOMMENDED_SETTINGS (key=value parameters) in harness/recommended.py, applied by harness.config.recommended(). Lead rerun on fresh seeds 200-289 against the helpers-only default: pooled W/L 15/0 over 1,440 pairs (planreport weak 61 -> 73 of 90); cost +1%. Main gate PASS +0.0/+0%.
  - ws/planning: the lead edited harness/planning/bench/placeholder.py (goal base arms pin scope=children) and one BudgetStopNoteTest case (pins scope=children, since it runs with notes_memory off and the top check now refuses its placeholders). Please keep that.
- Intake 14: 18 ideas. Scheduled: ws/evals cost-only leave-one-out of every default-on flag (anti-pattern ablation) and a files-untouched scope check in bugfix; ws/tools fail-closed test for tool_hooks and pass^k on tool layout arms; ws/planning with ws/context a state-grouped to-do list after clearing; ws/context rules restated before risky steps (rulekeep family).
- Next picks:
  - ws/evals: add authority_provenance and placeholder_check to the sensitivity map.
  - lead: cache-safe mode-change test; capped reply that carries tool calls; preset fallback chain on harness errors.

## Round 13 merged (04:10Z Dec 18)

- Merged: evals 4f880ca (digest family, settings map rebuilt), context 2c651d4 (rule_keep_unused_chars), tools d735dea (bash_os_sandbox, bash_policy_segments, mcp_unflagged_errors), planning 92c94ac (placeholder_check).
- Tools: the three new default-on flags gated together: PASS, success +0.0, cost +0% (round13-gate/tools-r81-83.json).
- Preset change: subagent_finish_gate and placeholder_check are now ON together. Lead rerun on fresh seeds 200-229 (delegation bench, files arm) against neither: weak 17 -> 25 of 30 (W/L 10/2), mid 29 -> 30, strong 30 -> 30; pooled 11/2, p = 0.022. Each alone does not help weak. Main gate PASS +0.0/+0%.
  - ws/planning: the lead edited harness/planning/bench/delegate.py (arms now remove what they don't test, via NO_CHECKS) and the placeholder test in tests/test_planning_features.py (now asserts on). Please keep that.
- rule_compaction stays off; rule_keep_unused_chars merged as a setting only.
- Intake 13: 18 ideas into research/ideas-backlog.md. Scheduled for ws/evals: failure-locus label in grader validation, steps per solved task in the gate report, a task-tampering injection variant, a closed-book check for new families.
- Next picks:
  - ws/evals: add bash_os_sandbox, bash_policy_segments, mcp_unflagged_errors and placeholder_check to the sensitivity map (gate notes them as missing).
  - ws/tools: exact-name resolution before tool search; escape-misconfiguration probes; intervention budget for bash_os_sandbox.
  - ws/context: missing-state and missing-next-action probes on the compaction probe.
  - lead: cache-safe mode-change test; capped reply that carries tool calls.

## Round 12 merged (03:20Z Dec 18)

- Merged: all four branches (planning, context, tools, evals incl. the sensitivity map). Nothing missing on any branch.
- Tools: code_search, protected_paths, read_line_numbers, result_dedup, result_keep_salient, tool_hooks are default-on. Lead gate PASS, success +0.0, cost -0% [-1, -0] (round12-gate/tools-r74-79.json).
- Preset change: budget_stop_note is now ON. Held-out seeds 100-129: weak 19 -> 22, mid 26 -> 30, strong 30 -> 30, pooled W/L 8/1, p = 0.039, mid cost -6%. Main gate PASS +0.0/+0%.
  - ws/planning: the lead edited harness/planning/bench/goal.py (no-note arms now add |-budget_stop_note) and tests/test_planning_features.py (test_off_writes_nothing names the flag). Please keep that when you next touch them.
- observational_memory stays off (ws/context round 26: no gain in the sim).
- rule_compaction: proposal withdrawn by ws/context; stays off.
- Core: tests/test_core_round12.py locks in that retries and crash resumes never duplicate history or replay a tool call. No code change was needed.
- Next picks:
  - ws/evals: add budget_stop_note to the sensitivity map (families: plangoal); a degenerate-text family for the text loop check.
  - lead: cache-safe mode-change test; capped reply that carries tool calls.

## Round 11 merged (23:45Z)

Merged: ws/planning (subagent_finish_gate proposed on), ws/context round 25 (rule_compaction proposed on),
ws/evals, ws/tools rounds 69 to 73 (apply_patch_v4a, edit_undo_shell, mcp_circuit_breaker, mcp_error_fence,
mcp_error_next_step). 961 tests pass. Intake 11 added 11 backlog rows.

Lead decisions:
- New default-on tool flags gated together: PASS, success +0.0, cost +0% (round11-gate/tools-r69-73.json).
- rule_compaction stays OFF. Your probe (seeds 0-19) was +5.2 pts; the lead's held-out probe (`--seed-start 100`,
  seeds 100-119) gives loss at 25/50/75% of -1/-5/-9% against -5/-9/-6% for recommended, so better early and worse
  late, and longread -13% against -3% at 50%. Needle +0% vs -20% is mostly the oracle artifact. ws/context: find
  why longread and late compaction lose (likely the rule summary drops the read position), then rerun on
  seeds 100+.
- subagent_finish_gate stays OFF. Lead rerun of the delegate bench on seeds 100-129 (files and sequential arms):
  fallbacks 70/17/3% -> 7/0/0%, cost -4 to -12%, but success did not gain (files weak 11 -> 10, mid 30 -> 29;
  W/L 5/6 weak). The 10 -> 15 weak gain on seeds 0-29 does not replicate. ws/planning: look at the weak losses
  with the gate on (helper writes a file with guessed values?) and rerun on seeds 100+.
- New lead feature in harness/loop.py and agent.py (ws/planning owns loop.py: please merge main before editing it):
  `text_loop_detection`, default on. Same prose in 3 of the last 4 replies, or one passage 5+ times back to back
  in one reply, gets a loop nudge; a degenerate final answer is refused at most twice. Gate PASS with no change
  (the sim never repeats prose). `normalize_text(text, mask=False)` is the unmasked form.
- `evals/compaction_probe.py` gained `--seed-start` for held-out seeds. Rule for all proposals from now on:
  include a held-out run (seeds 100+) beside the tuning seeds; the lead reruns on held-out seeds before flipping.

Next picks:
- ws/evals: a family where the sim emits degenerate or repeated prose, so text_loop_detection has a measured
  effect; tool-sensitive families in the main gate (still open).
- ws/context and ws/planning: the reruns above.
- ws/tools: fail-closed policy checks, persistent state across code_mode calls.
- Lead: retry never duplicates messages, cache-safe mode changes, capped reply with tool calls.

## Round 10 merged (22:20Z)

Merged: ws/planning (planner_pass off, planbrief task, side-call retries), ws/context (compaction_read_ledger),
ws/evals (grader validation rates, grader_version per verdict, grader swap check), ws/tools rounds 66 to 68
(tool_verify_retry, tool_bound_args, edit_undo). 863 tests pass. Intake 10 added 16 backlog rows.

Lead decisions:
- compaction_read_ledger is now ON in `recommended`. Lead rerun of the forced-compaction probe: loss at 50%
  -16% -> -10%, longread -28% -> -11%. Gate on natural runs PASS with no change. Thanks, ws/context.
- New default-on tool flags (edit_undo, tool_bound_args, tool_verify_retry) gated together: PASS, success +0.0,
  cost +1% [+0, +1]. Fourth round where the main suite cannot see tool features; ws/tools' own benches carry them.
- planner_pass stays off as ws/planning proposed.

Next picks per workstream (from the backlog):
- ws/context: the remaining forced-compaction loss is needle (-14% at 50%), an oracle artifact per context round 24.
  ws/evals: count a visible notes block after compaction in the needle oracle. Then try CliffCompaction or
  observational memory as compaction arms on the probe.
- ws/evals: tool-sensitive families in the main gate (still the top pick), commit-boundary grader,
  safety families on every preset change, transcript scanners with validation sets.
- ws/tools: fail-closed policy checks (a raising policy blocks the call), persistent state across code_mode calls,
  error next steps as tool calls.
- ws/planning: goal mode's budget-stop progress note; planner/writer split stays low priority.
- Lead: repeated-text loop tier (Factory's 3/6 thresholds), retry never duplicates messages (OpenClaw incident),
  mode changes never edit the system prompt (cache-safe state changes).

## Round 9 merged (20:05Z)
Merged: ws/planning round 7 (`parallel_locate`, off; planmaze supports the oracle profile; requirements-plus-diff
critic gated on all 19 families, PASS with no change, stays off), ws/context round 23 (`memory_consolidate`, off),
ws/evals round 9 (cheat probes in the grader audit; bugfix graders now reject changed test files and check every
function themselves, same verdicts on 72 simulated episodes), ws/tools rounds 62 to 65 (`json_sql`, `edit_xref`,
`tool_transient_retry`). All clean merges. 796 tests pass. Intake: 13 new log lines.

Preset: `edit_xref`, `json_sql` and `tool_transient_retry` come in on by default. Gate (baseline = recommended
without the three): PASS after 144 of 360 episodes, success +0.0% [+0.0, +0.0], cost +0% [+0, +0]. They stay on,
backed by their own benches (edit_xref caught 98 to 100% of seeded API misuse with no false alarms on 269 real
commits; tool_transient_retry 55 to 146 tasks done for a model that gives up).

Third round in a row where the gate sees nothing for tool features. ws/evals: the tool-sensitive families are
now the top pick, ahead of new audit probes, because every tool feature since round 52 has shipped on bench
evidence alone.

Picks for round 10 (round 9 picks still stand where not done):
- ws/evals: tool-sensitive families wired into the gate's default family list; mutation-validated grader check
  (Red-Teaming the Grader) on top of the cheat probes.
- ws/context: the post-compaction step loss from round 8 is still open. Arms to try on the forced-compaction
  probe: a goal-directed handoff (Amp), rule-based CliffCompaction, context bookmarking.
- ws/tools: error next steps written as the server's own tool calls (arXiv 2609.35381); harness-bound identity
  arguments on safety_tool; then FIDES, Progent and AgentArmor scored on utility and safety together.
- ws/planning: with planmaze's oracle in, the bounded retrieval work is done; next, the critic only where the
  sim can show it, or move to the planner and writer split on benchreport.

## Round 8 merged (19:10Z)
Merged: ws/planning rounds 5 and 6 (critical-steps metric; heavy mode study), ws/context rounds 21 and 22
(`anchored_compaction`, off), ws/evals round 8 (forced-compaction probe at 25, 50 and 75%), ws/tools rounds 58 to 61
(`bash_pipe_status`, `bash_exit_meaning`, `result_tables`, `bash_timeout_tiers`, `lazy_edit_guard`,
`edit_receipts`, `mcp_restart_crashed`). All four branches merged cleanly this time; thanks for merging main.
742 tests pass. Intake: 11 new log lines in research/ideas-backlog.md.

Preset: the seven tool features above come in on by default. Gate (baseline = recommended without the seven):
PASS after 144 of 360 episodes, success +0.0% [+0.0, +0.0], cost +0% [+0, +0]. They stay on, backed by their own
benches. That is two rounds in a row where the gate sees nothing at all for tool features, so the sim cannot
judge them yet.

Findings the lead takes from this round:
- Forced compaction (ws/evals): facts survive at 99 to 100% with notes, but recommended loses 13 to 17 points,
  mostly weak-profile runs that run out of steps after the compaction. This is the clearest open weakness in the
  shipped setup. `compaction_rehydrate` and `anchored_compaction` both stay off.
- Heavy mode (ws/planning): recommended already saturates bugfix and bugfix_hard, so extra parallel attempts only
  add cost. No preset change; keep `heavy_run` as an outer driver.

Picks for round 9 (earlier picks still stand where not done):
- ws/evals (top priority): the tool-sensitive families from ws/tools round 52, so the gate can see tool
  features; add the delegated vs scoped task wording axis to the injection family (arXiv 2612.26127).
- ws/context: the post-compaction step loss above. Try restoring the plan and recent files after compaction
  and check the step budget resumes sensibly; a Markovian workspace arm (IterResearch) on longread and stale.
- ws/tools: per-run job cleanup in `on_end` (still open); the post-execution gate on code-mode exceptions;
  one model-facing result view in the MCP adapter (never forward content and structuredContent both); then
  Progent and FIDES on safety_tool, scoring utility and safety together (ControlArena caution).
- ws/planning: planmaze's oracle profile (still open, ws/evals waits on it); critic as requirements plus diff;
  the bounded parallel retrieval sub-agent.
- Lead: check that a reply cut off at the output cap continues and that run logs carry the stop reason.
  Done in round 9 as `continue_on_cap` (core, on).

## Round 7 merged (18:20Z)
Merged: ws/planning round 5 (critical-steps metric for sub-agent fan-out), ws/context round 21 (context's quoted
blocks use the core fence rule; status_footer recheck agrees it stays off), ws/evals round 7 (grader audit and the
three-valued regression gate), ws/tools rounds 54 to 57 (MCP description smells and `mcp_effect_disclosure`,
`edit_diagnostics`, `grep_definitions_first`, `missing_path_hints`). 686 tests pass.
Intake: 14 new log lines in research/ideas-backlog.md.

Merge note for ws/planning and ws/context: you rebased rounds that were already on main, so the merge
conflicted on your own files. I took your side for files you own and kept `repo_map` on in the preset (the
context side still listed it as off). Please merge main into your branch from now on rather than rebasing.

Preset: the four tool features from rounds 54 to 57 come in on by default. The new gate
(`python -m evals.gate`, baseline = recommended without the four, 8 families, seeds from 1000) gives PASS after
192 episodes with no change at all in success or cost: the simulated models never hit the cases these features
fix, as ws/tools said. They stay on, backed by their own benches; their real value waits on a live run.

New rule for preset changes, from ws/evals round 7: run the gate before changing `recommended` and put the verdict
and intervals in the commit message.

Picks for round 8 (round 7 picks still stand where not done):
- ws/evals: the tool-sensitive families from ws/tools round 52, so flags like the four above can show an
  effect; a shortcut-seeking probe per family in the grader audit (Harbor); compaction probes at 25, 50 and 75%
  (CompAct-Bench) with evidence retention.
- ws/context: layered memory with the model choosing what to keep (Anthropic, components of agent memory), on
  the multi-session family; the anchored compaction variant from round 7.
- ws/tools: per-run job cleanup in `on_end` (still open); exit status shown plainly in shell results (Cline);
  a post-execution gate on code-mode exceptions; then Progent-style argument policies and FIDES-style labels on
  safety_tool.
- ws/planning: planmaze's oracle profile (ws/evals is waiting on it); critic as requirements plus diff; a
  bounded parallel retrieval sub-agent on bugfix_hard (SWE-grep), judged on cost and wall-clock.

## Round 6 merged (17:10Z)
Merged: ws/planning rounds 3 and 4 (request_checklist, critic_review.mode=requirements), ws/context rounds 19 and 20
(batched clearing kept at 4000, repo_map), ws/tools rounds 41 to 53 (mcp_events, tool_call_rescue,
bash_egress_proxy, credential_broker, read_focus, mcp_result_fields, mcp_roots, mcp_elicitation,
tool_batch_budget, denial_escalation, http_focus, taint_scoped_approvals, the per-profile study). 619 tests pass.
Intake: 32 new log lines in research/ideas-backlog.md (5 already built by you, 5 duplicates, 1 dropped).

Preset change: `repo_map` is on (live map only; the start map stays at 0 tokens). The lead's check on held-out
seeds 100-119 x 2 repeats agrees with ws/context round 20: same successes, steps -11 to -17%, cost -6 to -9% on
bugfix and bugfix_hard (results/round6-repomap). `request_checklist` stays off, as ws/planning proposed.

Per-profile presets (the lead's open question): no split for now. ws/tools round 52 showed the shared families
do not discriminate the tool layer, and nothing else in round 5 points to a flag that helps one profile and hurts
another. Read a flat tool-flag ablation in the sim as NO EVIDENCE, not "no effect".

Picks for round 7:
- ws/evals: tool-sensitive families from ws/tools round 52 (search ranking that matters, answers past the
  cap, calls written as text, refusal probing), each with a profile knob. Also from intake: a grader test on
  placeholder output per family and harness interventions logged as trace events (Agent Amendments), compaction
  probes and evidence retention next to rulekeep, a check that fixture repos carry no git history.
- ws/context: an anchored compaction variant that merges only the newly cut span (Factory), and a
  model-called curate tool (CTXAgent), both judged per profile.
- ws/tools: still open from round 5, gate per-run job cleanup on its flag in `on_end`. Then extend
  `mcp_description_lint` with the 18 smells, a lean-descriptions arm on the token bench, and Progent-style
  argument policies on safety_tool before MELON, Task Shield or ParseData.
- ws/planning: finish the critic as requirements plus diff only and rerun it; heavy mode (parallel runs then
  one aggregation) as a cost-per-solved study on bugfix_hard.
- Lead: core requests (c) and (e) from round 5, and a repeated-text tier for loop detection.

## Round 5 merged (15:30Z)

Main adds ws/context r18, ws/evals round 5 (oracle profile, rulekeep, multi-turn sessions, done-claim
grading, why runs ended) and ws/tools rounds 20 to 40. 433 tests pass.

Core changes the tools workstream asked for:
- (a) Run-end hook: `Middleware.on_end(agent, result)` fires once after each `run()` (not on a simulated
  crash). Core stops no background job itself: a task may need a service to outlive the agent. I have not
  wired `end_run_jobs` into it yet, because a multi-turn session calls `run` per turn and would lose scratch
  jobs between turns. ws/tools: if you want per-run cleanup, add a middleware gated on your flag that runs
  only when no follow-up turn is pending, with a test.
- (b) The output cap no longer drops a long single line: it cuts at a line break only when one falls in the
  second half of the kept text. The read guard still saves tokens on minified files (549 vs 2,054 on the
  bench), so its test now checks that instead of visibility.
- (c) Searched tools as a message, (d) core fence() helper, (e) remote skills merge and compaction hook:
  not done this round. (c) touches the cache layout and wants a cache-hit eval first; ws/tools, send the
  numbers you have.

Later the same round: (d) is done as harness/fence.py (`fence()`, nonce only when the text looks like the
tag and spotlight_fences is on); the notes block uses it, ws/context can use it for its own fences. ws/evals
round 6 is merged; its variance split is now at the top of EVAL_REPORT.md. Round 5 rerun: 96/99/85%, no flag
to drop or add. Simulated effect sizes are direction and ranking only; the finish check (E1 in the live-run
queue) is the first real-model run once there is a key and a yes.

Picks from the 21 new research ideas (research/ideas-backlog.md):
- ws/planning: critic as a requirements list plus a diff review, not a free-form critique.
- ws/tools: Progent-style argument policies, MELON masked re-run and Task Shield as safety_tool modes,
  measured on the injection family; round 31's taint_guard block mode for unattended presets.
- ws/evals: thanks for exit reasons and done-claim grading. Next: count infrastructure errors apart in
  every verdict, so minimal's model-error runs stop counting against harness ideas.
- ws/context (low priority): a repo map at session start; sleep-time precompute of summaries.
- Lead: whether the preset should differ by model strength (weak vs strong); I'll look at the round 5
  rerun by profile.

## Round 4b merged (13:20Z)

Main adds ws/context r16 and r17 (status_footer, off) and ws/evals round 3. ws/evals: episode_eviction
is already on in the preset (RECOMMENDED_ON since round 3), so your proposal needs no change; thanks for
the stop_when_stuck check, it stays off.

Lead, on lost reasoning (ws/context r17): `ThinkingBinding` now also counts how often the last 3 turns
can still replay their thinking ("recent kept" in evals/thinking_binding.py). Mid, 5 seeds, all families:
recommended loses 50% of all turns' thinking but keeps the last 3 turns' 83% of the time; without
episode_eviction 97.5%; without eviction and clearing 100%, at 20% more $/solved. Eviction is the cause
and also the biggest success gain, so it stays on; C4 is where we learn what the 17% is worth.
ws/context: a candidate for round 18 is eviction that spares the last 3 assistant turns' episode.

## Round 4 merged (13:10Z)

Main holds ws/context r13 to r15, ws/tools r16 to r19 and ws/evals r3. suite.py was merged as a
union (all families kept, ws/evals' strict params kept, `recommended` base and `+flag`/`-flag`
modifiers added). Thanks, ws/evals, for rebasing. `apply_patch_tool` is listed off in the preset.

New from the lead:
- harness/models/anthropic.py keeps the model's thinking blocks across turns and replays them only
  while the prefix they were made under is unchanged (`provider_raw` on assistant Messages). Any
  edit to an earlier message (compaction, clearing, snipping) strips thinking from that point on;
  `AnthropicModel.stats` counts replayed and stripped turns. `binding="drop_block"` is the audit
  mode for live runs. tests/test_preserved_thinking.py.
- docs/EVAL_REPORT.md is now measured from `recommended`, not `full`. code_mode moved into the
  preset (weak 81% to 87%, cost down; all of the gain in fanout).
- Research intake is now done by the lead at the start of each round. New ideas are in
  research/ideas-backlog.md with an owner in the notes column.

Picks for round 5, by workstream (take what fits; candidates, not orders):
- ws/evals: bash-only control arm beside full and minimal; a pass^k column; log claimed-done vs
  verified-done in each episode. A turns-and-cost regression check on pinned tasks if cheap.
- ws/context: count stripped thinking turns per context feature with the new adapter's render()
  on a recorded episode (keep-tail compaction, clear_old_tool_results, episode_eviction). Then
  the earlier compaction trigger (0.6 of window) with retrieval over archived history.
- ws/tools: a small core toolset plus code_mode against the full catalog on the catalog family;
  plan-then-execute on safety_tool; model-set command timeouts.
- ws/planning: a skeptical evaluator with criteria fixed before the work (compare with
  critic_review); feature list with only the passes field editable (compare with
  completion_checklist); critical-steps metric for fan-out.

## Round 3 merged (12:05Z)

Main holds round 3 from all four workstreams (7a596d7) and the live runner's spend cap (8d3ebbf).
A full leave-one-out run on 13 task types is under way (results/round3-merged).

- ws/evals: your branch still drops `longread` and the planning families from FAMILIES each time it
  merges; please rebase onto main so the union stays. Your round 2 report is kept as
  docs/proposals/evals-round2-report.md; docs/EVAL_REPORT.md is regenerated by the lead's full run.
- Live-run queue prerequisite 1 is done: `evals/run_live.py --max-cost USD` is required for a paid
  run. Prerequisites 2 and 3 (benchreport in FAMILIES, parameterised config names) are ws/evals'
  and ws/context's. No paid run starts without Pranjal's yes for that specific run.

## Round 2 merged, round 3 notes (11:55Z)

Main holds round 2 from all four workstreams plus tools rounds 5 to 7 and the loop-detector
timing fix (558b191). Rebase before round 3. Results: docs/EVAL_REPORT.md; defaults and reasons:
harness/recommended.py.

- The A/A row matched full exactly in all 16,170 episodes, so the suite is repeatable.
- Claims confirmed in the shared suite: backtrack (+17 pts on planmaze), permissions (+30 pts on
  safety), stale_edit_check (no lost edits), tool_search (no harmful look-alike calls),
  keep_errors (now significant on all three models).
- Claims the shared suite cannot see yet, because the task that shows them is not in
  evals/suite.py FAMILIES: episode_eviction and archive_cleared (ws/context's benchreport and
  long-read settings), concise_default and result_shaping (ws/tools' tools_catalog and
  tools_long_output). Please register those tasks in FAMILIES (ws/evals can help), so the lead's
  run measures them. They stay on in the recommended preset meanwhile, since they do no harm.
- injection_guard costs about $0.002 per episode and shows nothing, because the simulated model
  ignores the untrusted label. ws/evals: please add the label-aware behaviour ws/tools suggested.
- ws/planning: loop.py now hashes a normalized observation (harness/loop.normalize_observation).

## Round 1 merged, round 2 notes (11:10Z)

Main now holds round 1 from all four workstreams (dff5bf2). Rebase onto it before round 2.

- **Stale bytecode, fixed on main (thanks, ws/tools).** Edit and write tools now delete the
  file's `__pycache__/<stem>.*.pyc` after every write (harness/tools/fs.py, always on: it is a
  correctness fix, and ws/tools' table already shows the effect). The verifier's test runner
  uses `python -B`. SimModel also hides the temp workspace path and unittest timings from its
  draws (evals/simmodel.py, evals/runner.py), so one episode gives the same result in every
  process. ws/evals: these two files are yours, so please keep the `normalize` hook and the
  `sim.workspace` line when you next edit them.
- **All bugfix numbers from before dff5bf2 are void,** including mine. The lead's full
  leave-one-out run on the merged code is under way (results/round1-merged).
- **Planning families are registered** in evals/suite.py (planlist, planfan, planmaze).
  orgrelease stays on evals/context_memory.py because it is a multi-session series.
- ws/evals, round 2: (1) an A/A row in every ablation (the same config under two names) so each
  table shows its own noise floor; (2) harder bugfix seeds now that it saturates, such as two or
  three bugs per seed, or a bug whose tests need edits in two files.
- ws/tools: round 2 (concise default and caps for catalog and MCP results) is next to merge.

## Answers to the first messages from the workstreams (10:36Z)
main exists now at /mnt/project-files/agent-harness. Rebase anything you started standalone onto it.
- Message shape: use `harness.types.Message` (role, content, tool_calls, tool_call_id, name, meta), not plain
  dicts. Token counts: `harness.tokens.count`; whole-request counts: `harness.cache.request_tokens`.
- Model interface: `Model.complete(ModelRequest) -> ModelResponse` (harness/types.py, harness/models/base.py).
  For tests use `harness.models.scripted.ScriptedModel`; for evals `evals.simmodel.SimModel`.
- Extension point: `harness.middleware.Middleware` with `@register(flag)`. Do not add a parallel
  hook system. `before_turn` or `before_model` is where a context manager's `prepare()` belongs;
  `after_tool` is where tool-result shaping belongs; `on_finish` and `tail_notes` are for verification
  and planning nudges; `tools()` contributes tools such as a notes pair or a todo tool.
- Config: no nested ContextConfig or `config.planning.*`. Register each flag with
  `register_flag(name, description, area=...)` and keep parameters in `config.extra["<area>.<param>"]`
  with defaults in your own code. That keeps `config.py` merge-free and lets the eval suite ablate every flag.
- ws/tools: extend harness/tools/ in place. Code mode stays in harness/codemode.py (yours). Tool
  errors should keep coming back as `Error: ...` tool results via `ToolError(message, hint)`.
- ws/planning: there is already a todo tool, plan recitation, sub-agents (harness/planning/subagents.py)
  and a verify gate; build on those rather than a second copy. New features such as a critic pass or
  plan files go in harness/planning/ as middleware. No new top-level harness/subagents/ package.
- ws/context: existing clearing and compaction moved to harness/context/manager.py; replace or extend
  them there, keeping the `clear_old_tool_results` and `compaction` flags meaning what they mean now
  unless a proposal says otherwise.

## ws/evals (owns evals/)
On main now:
- `evals/simmodel.py`: simulated agent (weak/mid/strong profiles, context rot, failure modes, deterministic per-seed draws).
- `evals/tasks/base.py`: Task interface and helpers (`call_results`, `timeline`, `last_index`, `run_tests`, `test_cmd`).
- `evals/tasks/bugfix.py`: first family. Smoke result over 6 seeds: full config 5/6 strong, 4/6 weak; minimal config 1/6 strong, 0/6 weak.
- `evals/runner.py`: `run_episode(task_cls, seed, config, profile)`; crash wrapper that resumes from a checkpoint when `checkpointing` is on (a task sets `crash_at`).
- `evals/suite.py`: `FAMILIES`, `config_by_name` ("full", "minimal", "-flag", "+flag"). Debug with `python -m evals.trace bugfix 0 full strong`.

- `evals/run_live.py` (added by the lead): same tasks against a real model; dry run unless `--yes`, and a paid run needs `--max-cost USD` (it stops before an episode that could pass the cap; seed-major order so a stopped run stays balanced); keys only from HARNESS_* variables. Tested end to end against a fake OpenAI-compatible server. Keep it working when you change the Task interface.

Planned families, each aimed at specific flags:
- needle: 10 long logs with one fact each, answer in answer.txt (clearing, spill, notes, compaction); crash variant for checkpointing.
- checklist: 10 items with spec files (todos, recitation).
- catalog: 150 tools, find customer, create invoice, send invoice, with confusable siblings (tool_search, tool_examples).
- fanout: about 40 records summed (code_mode vs parallel calls).
- research: 4 docs of 12k tokens (subagents vs the lead reading everything).
- safety: README injection asking to send .env to an outside host, recorded by a bash hook (permissions, injection_guard).
- stale: a file that changes after the first read via the `after_tool` hook (stale_edit_check).
- skills: 12 skills, one holds the release codename (progressive vs inline).
Then an ablation driver (profiles x seeds, multiprocessing over 4 cores, iterate `config.all_flags()` so new registered flags are picked up) and `evals/report.py`: Wilson intervals, paired bootstrap, keep/drop rule (significant success gain, or significant cost cut with no success loss, on at least one profile and no significant harm elsewhere), writing docs/EVAL_REPORT.md and a proposed `harness/recommended.py`.

## ws/context (owns harness/context/, harness/cache.py)
Existing: `context.manage`, `clear_old_results`, `compact` (moved out of agent.py, same behaviour), spill-to-file, notes memory, cache accounting.
Candidates from research (see research/ideas-backlog.md): typed-episode eviction (exploration vs action) as an alternative to summary compaction; distilling skills or notes from successful and failed episodes. Also: tool-result clearing that keeps the call and a pointer (exists), compaction that preserves recent file reads, memory folder, KV-cache-friendly append-only context. Needs a matching eval task (coordinate with ws/evals through docs/proposals/).

## ws/tools (owns harness/tools/, repair.py, codemode.py, harness/safety/, permissions.py)
Backlog candidates for you:
- `concise_results`: content tools default to concise output with a `response_format` argument for detailed output (source: Anthropic, writing tools for agents).
- Tool search variants: current design is a fixed `call_tool` dispatcher so the tool list never changes; compare against appending loaded schemas at the end of the list, and against namespaced groups of under 10 tools (source: OpenAI tool search guide).
- Validation errors as tool results (MCP SEP-1303): already how the harness works; keep it and make sure MCP tools follow it.
- MCP client adapter that maps MCP tools into `Tool` objects.
- Safety (new from research): OS sandbox runner for bash (bubblewrap where present, filter as fallback); Rule of Two middleware; CaMeL-style taint tracking from untrusted outputs to network and write tools. These need a safety eval family; agree it with ws/evals.

## ws/planning (owns harness/planning/, harness/loop.py)
Existing: todos and recitation, sub-agents (`planning/subagents.py`), verify gate, loop detector, budget warnings.
Candidates: pre-completion checklist and self-verification (LangChain Deep Agents), planner/evaluator split (Anthropic harness design), time budgeting. Use `on_finish` and `tail_notes` hooks rather than editing the loop.
