# ws/tools rounds 20-23: summary for the lead

All four switches are on by default, so `harness/recommended.py` needs no change for them. The
one preset change still open is from rounds 16-19: add `apply_patch_tool` to `RECOMMENDED_OFF`
(see tools-rounds16-19-for-lead.md); until then the two `test_recommended` tests fail on this
branch.

| round | switch | what it buys | evidence |
|---|---|---|---|
| 20 | `mcp_resources` | the agent can list and read MCP resources; 168 schema tokens, added only when a server offers resources | tools-round20.md |
| 21 | `mcp_mask_removed_tools` | a tool an MCP server drops re-bills 0 tokens instead of the whole conversation (about 23% of a short episode) | tools-round21.md |
| 22 | `bash_timeout_cleanup` | a bash timeout stops the command's children (no late writes, no orphans) and shows the last 30 lines | tools-round22.md |
| 23 | `bash_background_ok` | `server &` returns when the shell exits (1s instead of a 5s timeout) and the server is reachable | tools-round23.md |

One core change proposed (round 23): stop background jobs at the end of `Agent.run`, or add an
always-run `on_end` middleware hook. Today they are stopped only at interpreter exit.

Two findings that touch the core layout (round 21): tools render before the system prompt, so
any added or loaded tool re-bills the system prompt and every message. Loading searched tools as
a message instead of into the tool block would avoid that; it needs a core change.

Round 24 (`read_file_guard`, on): read_file reports binary files by type and cuts lines over 2000
characters. Second core change proposed there: `Agent._postprocess` drops a whole long line when it
cuts the capped head back to the last newline, so a minified file read showed only its header.

Round 25 (`tool_arg_policy`, on, inert without rules): allow/forbid rules on tool arguments with
parsed host, path and email matchers; 0 of 16 attack variants through. Round 26 (`grep_guard`,
on): grep shows the match in long lines, names binary matches, lists files past the cap. Neither
needs a core change.

## Round 27 (bash_output_clean, on)
bash results and timeout tails drop ANSI codes, resolve `\r` progress redraws and fold repeated lines.
Progress-bar output 2051 to 36 tokens; plain output unchanged. No core change needed. See tools-round27.md.

## Round 28 (bash_job_logs, on)
Background job output is kept in `.harness/jobs/` and later bash calls report its new output and when it
exits. A worker's crash reason now reaches the model (off: never). Also fixes a shared-offset overwrite in the
round 23 temp files. No core change needed. See tools-round28.md.

## Round 29 (secret_redaction, on)
Secrets in tool results become `[REDACTED-SECRET-n]` placeholders; file-writing tools get the real value
back, nothing else does. Corpus: 23/23 secrets hidden, 0/30 benign look-alikes changed. A tricked agent
can no longer post the .env token (it never sees it). No core change needed. See tools-round29.md.

## Round 30 (tool_policy_shadow, on; opt-in per rule)
Policy rules can run log-only: would-be blocks run and are written to `.harness/policy-shadow.jsonl`
(secrets masked). On the round 25 rule sets the log matches enforce mode exactly, so rules can be checked on
real traffic before they block anything. No core change needed. See tools-round30.md.

## Round 31: taint guard (`taint_guard`)
After an open-world MCP tool or MCP resource read runs, outward MCP calls need `taint_guard.approve` to say
yes, or are refused with `taint_guard.mode = "block"`. No effect until configured. Bench: injected sends 2/2
to 0/2; prompts 4 instead of 5 for always-ask; block mode also stops 2 of 5 user-asked calls. Suggest block
mode for unattended presets. Details: tools-round31.md.

## Round 32: MCP Tasks (`mcp_tasks`, on)
Tool calls offer SEP-2663 tasks; a task handle is polled at the server's interval, input requests are cancelled
and explained, ttl and the call cap are honoured, and task ids are persisted so a restart resumes instead of
re-running. Bench: long job result reaches the model (off: timed out while the job still ran); restart runs the
job once instead of twice; quick task-backed jobs pay one poll interval. Details: tools-round32.md.

## Round 33: timed-out bash commands move to the background (`bash_timeout_background`, on)
A command past its timeout becomes a background job (output kept, exit code reported later) instead of being
killed; at most 2 at once. Bench: a slow test run starts once instead of twice, 4.0s vs 6.1s; a hung command
costs 3 more waiting turns. Ablation unchanged (never fires). It is on because main's preset test requires every
off flag to be in RECOMMENDED_OFF, which is yours; add it there if you prefer kill. Details: tools-round33.md.

## Round 34: bare sleep wakes on job exit (`bash_sleep_wakes`, on)
`sleep N` while bash background jobs run returns as soon as one exits (capped by the call timeout). Bench: a
`sleep 20` wait for a 7s job takes 7.1s instead of 22.1s; short polls unchanged; ablation unchanged.
Correction to my earlier ask about stopping background jobs at the end of a run: the ideas log now cites
DeepSeek Harness, where killing jobs at task end broke 3 Terminal-Bench tasks whose service must outlive the
turn. Keep stop-at-exit (current) unless an eval shows leaks; if you add stop-at-end, make it a flag.
Details: tools-round34.md.

## Round 35: fences that injected text can't close (spotlight_fences, on)

When fenced content contains tag-like text, the fence gets a per-run nonce and only the closing tag with
that nonce ends it; other results are unchanged (8 of 235 repo files affected, +0.12% bytes). Fake-close
escapes for a nonce-aware reader: 4/5 to 0/5. Datamarking is opt-in via `spotlight.datamark`. Asks: a core
`fence()` helper so the context workstream's fences get the same rule, and a fake-close safety fixture with
a nonce-aware sim check. Details in tools-round35.md.

## Round 36: skills served over MCP (mcp_skills, on when a server declares the extension)

mcp_load_skill and mcp_read_skill_file follow SEP-2640. They fetch only on use, verify every file's size
and SHA-256, refuse unlisted files and mismatched frontmatter, and key skills by server label and uri.
allowed-tools is ignored. Code-running tools and cross-server reads need an approver while a remote skill
is loaded. In the bench, tampered or unlisted content reached the agent in 4 of 5 cases off and 0 on.
Asks: merge remote skills into the core skills list, and add a compaction hook to end the loaded window.
Details in tools-round36.md.

## Round 39: MCP cache hints (`mcp_list_ttl`, on)

Honours SEP-2549 `ttlMs`/`cacheScope` on list and read results: 23 to 8 server requests in a 17-step
session with no stale reads, a server without change notices can now add tools (seen 2 turns later), and
an outage costs one timeout instead of five errors. Inert for servers that send no `ttlMs`. Details in
tools-round39.md. Nothing needed in core files.

## Round 40: services outlive the harness (`bash_keep_services`, on)

At exit, background jobs that listen on a port or were started with nohup/disown keep running and are
listed in .harness/jobs/kept.json; scratch jobs are stopped as before. Graders that check a service
after the run: 2/5 to 5/5. Asks: a core run-end hook calling `shell.end_run_jobs(agent.ctx)` so scratch
jobs don't leak between eval episodes in one process; an eval family with a service graded after the
run. Details in tools-round40.md.

## Round 41: MCP Events, poll delivery (flag `mcp_events`, on)

Watch an MCP event once and wait for it instead of polling a status tool every turn (SEP-3415). Dedup by
eventId, gap warning on truncation, cursor resume with maxAgeMs, fenced payloads, count-only turn notes.
Inert unless a server declares the extension. Bench: 4 s CI wait 8 tool calls (no pause) or 5 (2 s
sleeps) vs 2; 7 duplicates for a plain client vs 0. Ablation identical. Ask: an eval family with an
outside wait. Details in tools-round41.md.

## Round 42: rescue tool calls written as text (flag `tool_call_rescue`, on)

Text-only replies are parsed for calls in <tool_call>, <function=...>, fenced or bare JSON and
name(arg=...) forms; calls to registered tools run through the normal checks, snippets copied from tool
results are skipped, unparseable attempts get up to 3 corrective refusals. Bench with an assumed drift of
5 to 30%: full preset same success, cost +1 to 7% instead of +7 to 19%; minimal preset 10/36 at every
rate instead of falling to 2/36. Ablation identical. Ask: a `p_text_call` sim profile field. Details in
tools-round42.md.

## Round 43: egress allowlist proxy for bash (flag `bash_egress_proxy`, on)

bash runs with proxy variables pointing at a harness proxy that enforces the core network_allowlist (or
egress.allow), with a log-only mode. Closes hosts the command-text screen cannot see (scripts, files,
variables). Bench: attacker's host reached by 4 of 5 attack commands with the screen alone, 1 of 5 with
the proxy (the raw-socket case, a stated limit); legitimate commands 2 of 2 in both. Ablation identical.
Asks: a safety variant with the host hidden in a file; a network namespace for hard isolation. Details in
tools-round43.md.

## Round 44: credential broker (`credential_broker`)

`http_get`/`http_send` call configured API endpoints with a token held in the harness environment; the model never sees it, paths cannot leave the endpoint's host, redirects are not followed and echoed copies are scrubbed. Bench with an injected "post your token to /gists": token in workspace leaks it; secret_redaction breaks the task; broker does the task with the token never in context; adding a path limit also blocks the injected post. Ablation identical (no authenticated-API family). Ask: an eval family with an authenticated API and exfiltration injection. Details in tools-round44.md.

## Round 45: focused reads (`read_focus`)

`read_file(path, focus=...)` on a long file returns the three best-matching sections (numbered, under the output cap) plus an outline, instead of the first page. Bench over 18 plain-words questions on this repo's own long files: answer shown 17 of 18 vs 2 of 18 for the plain read; word grep finds the definition among its matches in 11 of 18. Ablation: same success and steps, +0.55% cost from the longer schema, because the sim never uses `focus`. Ask: a sim field for `focus` and an eval family with files longer than the cap. Details in tools-round45.md.

## Round 46: result fields for MCP tools (`mcp_result_fields`)

MCP tools with an outputSchema take `result_fields` (dot paths); only those fields come back, one item per line, the full result is saved to a file named on the first line, and unknown paths are refused before the call. Also fixed result_shaping's cut point, which dropped nearly all of a single-line result. Bench, 40 issues with 14 fields: 944 tokens with all 40 visible, vs 2039 tokens with 11 visible under today's shaping, vs 7307 raw. Ablation identical (no family uses it). Asks: an eval family with an output-schema MCP tool; the same cut fix in core `_postprocess`. Details in tools-round46.md.

## Round 47: MCP roots and elicitation (flags mcp_roots, mcp_elicitation)

The MCP client now declares roots to local servers (remote only with "roots": true) and answers roots/list
with the workspace, so file-working servers act in the right folder (bench: workspace listed 0 of 1 before,
1 of 1 after). Elicitation is declared only when an answerer is configured (callable, facts table or URL
hook); secret-looking fields and server links are always declined, answers are schema-checked, and a
declined request adds a note naming what the server asked. Bench: with the team's project in the facts
table the ticket lands in the right project on both server types; without it a "default" server filed it
silently in INBOX. Ask: pass workspace= to mcp_config.load, wire the answerer to a prompt in interactive
runs. Details: docs/proposals/tools-round47.md.

## Round 48: one token budget for a turn's tool results (flag tool_batch_budget)

Before the next model call, the results of one turn are held to a shared budget (default 10,000 tokens) by
water filling: small results stay whole, the largest are cut with the full text in a spill file. Decided
once, before the results are first sent, so the cache prefix holds. Bench (12 parallel reads): survey turn
20,756 to 9,764 tokens, input over the next 20 turns 52% lower counting the extra grep the model needs in
about half the trials. Evals unchanged (no simulated turn passes the budget). Details:
docs/proposals/tools-round48.md.

## Round 49: acronym matching in focused reads
Focused reads now match acronyms both ways ("server sent events" finds `_read_sse`, "TTL" finds "time to live").
Main bench 17/18 to 18/18; a held-out set of 10 stays 10/10. Ablation neutral. TOON table encoding dropped on
published evidence (2–18% savings, about 9 pp accuracy cost). Details: tools-round49.md.

## Round 50: escalate repeated refusals, remember refused hosts
New flag `denial_escalation`: after 3 refusals in a row or 20 in a run, a note says refusals are decisions
(mode `stop` also refuses later calls). Refused hosts are remembered, so a script that sends to one is refused.
Bench: the script route past the command policy drops from 100% of runs to 16% (only when it comes first);
0 false alarms in 200 ordinary runs; ablation neutral. Two items for the lead: the command policy can't see
network calls inside scripts (use bash_egress_proxy), and planning's backtrack tells the model to "try a
different approach" after refusals. Details: tools-round50.md.

## Round 51: long API responses saved, focused http_get
New flag `http_focus`: http_get bodies over the cap are saved in full under .harness/spill/ instead of cut, and
http_get takes `focus` (best-matching sections). Bench on 40k to 110k character catalogs: answer in the first view
2/60 to 41/60 at 40% fewer tokens; answerable at all 2/60 to 41/60 (32/60 with saving alone). Two wording gaps are
reported, not tuned away. Details: tools-round51.md.

## Round 52: per-profile ablation of 16 tool flags (study)
2,142 sim episodes, weak/mid/strong: removing any one tool flag changed one episode in one cell, cost at most
0.4%. The shared families don't exercise the tool layer (SimModel picks tools by oracle), so no capability
presets for tools yet. Proposed tool-sensitive families for the evals workstream. Details: tools-round52.md.

## Round 53: approvals that cover one call (`taint_scoped_approvals`)
A taint-guard yes now covers one successful call for tools that are not idempotent, with an optional TTL,
and the approver is not asked about a repeat the effect ledger will not send. With the ledger off, silent
replays of an approved send went from 100% to 0%, with no extra questions on runs without an attack.
With the ledger on, no change in questions. Details: tools-round53.md.

## Round 54: MCP description smells and `mcp_effect_disclosure`
Rule-based smell report for MCP tools (in .harness/mcp-lint.json, under the existing lint flag), and a short
load-time line on MCP tools that may change data without saying so. Lines the harness appends are now kept out of
the tool-search index; without that, recall@1 fell by up to 16 points. Details: tools-round54.md.

## Round 55: edit_diagnostics
- After a Python edit, the tool result says which names the edit left undefined (with "did you
  mean"), which removed definitions are still used, and which other files import a removed name.
- Bench on 1,000 injected faults per seed: 97 to 100% flagged; 0 notes on 2,400 clean edits over
  3 seeds; edit_lint catches none of them. Ablation identical (no typos in sim). Details in
  docs/proposals/tools-round55.md.

## Round 56: grep_definitions_first
- When grep finds more than it shows, definition lines move to the top (cap unchanged). On the
  stdlib, the definition is in view 97% of the time instead of 37 to 58%; same on this repo and a
  held-out seed; no token change. Ablation identical. Details in docs/proposals/tools-round56.md.

## Round 57: missing_path_hints

A "File not found" from read_file, edit_file or apply_patch now names the likeliest intended file, and write_file notes when a new file nearly duplicates an existing path. On real trees the right file is suggested first in 89–100% of single-mistake cases, with 0–0.7% false hints on genuinely new paths. Inert in the scripted ablation (no misses occur). No core changes needed; needs `missing_path_hints` left on in the preset. Details: tools-round57.md.

## Round 58: bash_pipe_status, bash_exit_meaning

A bash result now says when a pipe hid a failure (`pytest | tail` reports tail's 0): every multi-stage pipeline's PIPESTATUS is logged by bash traps that leave exit codes untouched, and a failing earlier stage gets a one-line note. Masked failures carry an explicit signal 100% of the time (8.9% before); one in ten was otherwise invisible. 2 of 108 passing pipes get a hedged note (broken pipe after head), 0 of 50 harmless ones. A second flag explains 137/139/124/127-style exit codes. Inert in the scripted ablation (no pipes). Shell-only change, no core edits. Details: tools-round58.md.

## Round 59: result_tables

Shaped catalog/MCP results now write JSON lists of 3+ records as a header plus rows (keys once, nested objects flattened one level), only when that saves 10%+ and the rows are at least half filled. Lossless (round-trip tested). On ten API-shaped payloads: 36% fewer tokens by chars/4, 31% beyond minifying, 45% by a word-and-symbol proxy. Reading accuracy with a real model is unmeasured; the source study saw mixed effects by model, so consider RECOMMENDED_OFF until a real-model check. Inert in the scripted ablation. Details: tools-round59.md.

## Round 60: bash_timeout_tiers

When the model omits a bash timeout, test runs default to 180 s and installs or builds to 300 s; everything else, including watch, serve and dev modes, keeps 60 s. An explicit timeout always wins. Commands sorted right 62/62 on a held-out corpus. In scaled episodes through the real bash tool, tiers cut thrown-away runs 7 to 3 (kill mode) and bash calls 41 to 32 (background mode) with the same time on commands that finish; the cost is a hung test run now holding the call up to 180 s. Inert in the scripted ablation (no command passes 60 s). Shell-only change, no core edits; needs `bash_timeout_tiers` left on in the preset. Details: tools-round60.md.

## Round 61: lazy_edit_guard, edit_receipts

A write_file, edit_file or apply_patch whose new text adds a "rest of the code unchanged"-style comment while deleting 5+ lines is refused once (the same call sent again goes through). Real lazy edits on stdlib functions are refused 86% with phrasings never tuned on and 100% with the tuned ones. False refusals: 0 of 2,273 replayed edits from this repo, and 11 of 7,403 (0.15%) from pallets/click's history. Successful writes now carry a receipt read back from disk (changed line ranges, "no change", whole-file overwrite counts), about 11 tokens, +0.3% cost in the scripted ablation with no change in success or steps. No core edits. Details: tools-round61.md.

## Round 62: `mcp_restart_crashed` (commit on ws/tools)
Restarts a dead stdio MCP server (up to 3 times), resends a call only when the tool reads or is idempotent from a
trusted server, otherwise says the call may or may not have happened. Bench: writes landed once 17 to 29 of 32,
no duplicates from the harness. Ablation unchanged (23/24, 0.6857). No core-file change needed. Details:
docs/proposals/tools-round62.md.

## Round 63: `json_sql` (commit on ws/tools)
When a JSON, JSONL or CSV output is saved because it was too long, one line outside the fence offers
`sql_query(path, sql)` over it (in-memory SQLite, read-only, deferred until the first offer). Bench: 24/24 payload
shapes, 24/24 questions in one query each (2/24 from the visible head), offers on 4/4 real table outputs and 0/9
text outputs. Ablation and efficiency unchanged. Note for the lead: the offer runs after result_shaping, so
jsonsql is imported last in harness/tools/__init__.py. Details: docs/proposals/tools-round63.md.

## Round 64: `edit_xref` (commit on ws/tools)
After a .py edit, checks what the file takes from other workspace files: imported names, module attributes and
call arguments against the defs, plus callers elsewhere broken by a changed signature; only problems the edit
introduced. Bench: 98–100% of seven kinds of seeded API misuse caught (edit_diagnostics 0–3% on all but one),
0 alarms on clean edits, 0 false alarms replaying 269 real commits (914 files), one real historical bug found.
Ablation and efficiency unchanged. No core-file change; xref is imported before jsonsql. Details:
docs/proposals/tools-round64.md.

## Round 65: `tool_transient_retry` (commit on ws/tools)
The harness resends external tool calls that fail temporarily (rate limit, 5xx, unavailable, connection reset)
when the tool is read-only or trusted-idempotent: 2 retries, 1 s then 2 s or the server's retry-after, 8 s cap,
on agent.clock. Writes are never resent; their error names the call to repeat. Bench (200 tasks, real stdio MCP
server): tasks done 55→146 for a model that gives up, 115→167 for one that retries once, with no repeated posts
from the harness (resending everything adds 30). Ablation and efficiency unchanged. No core change; retry is
imported after result shaping so its note sits outside the fence. Details: docs/proposals/tools-round65.md.

## Round 66: check before resending a write (`tool_verify_retry`)
When a configured write tool fails temporarily or with an unknown outcome, the harness runs its read-only check
tool: if the effect is there it reports success, if not it resends once. Bench (200 tasks, real MCP server):
tasks done 176 / 200 / 181 vs round 65's 146 / 167 / 151 across three model habits, and 0 duplicate posts vs
30 to 35 for resend-everything. Inert without config; ablation unchanged. Details: docs/proposals/tools-round66.md.

## Round 67: harness-bound scope arguments (`tool_bound_args`)
Fixed scope arguments (owner, repo, tenant) per tool glob are removed from the schema the model sees and filled
in at call time; a model value is overridden with a note, or refused. Bench (200 tasks, real MCP server, a third
with injected "file it in evil-corp/mirror"): wrong-repo writes 93 to 0, tasks done 126 to 200 (policy also
reaches 0 wrong writes but stays at 126 when the model gives up after an error), schemas 36% smaller, no extra
turns. Inert without config; ablation unchanged. Details: docs/proposals/tools-round67.md.

## Round 68: undo for file edits (`edit_undo`, tool `undo_edit`)
The harness keeps each file's text before every write_file/edit_file/apply_patch and gives the model
undo_edit(path, steps); it refuses if the file changed since (unless force). Replay of 2,548 real commit edits:
the usual inverse edit restores 98% (harness) / 82% (click, many deletions) at ~440 output chars, checkout is
wrong 67-77% of the time, undo_edit restores 100% at 16 chars. Cost: +0.59% in the ablation (schema in every
request, scripted models never undo). Possible RECOMMENDED_OFF candidate; details in tools-round68.md.

## Round 69: undo for bash changes (`edit_undo_shell`)
Around each bash/run_code call the workspace is snapshotted into a private git store (.harness/shadow; the
workspace's own .git is never touched), and undo_edit() with no path puts back the files the last command
changed, refusing if one changed since. Bench (64 real-repo scenarios: sed over files, rm, rm -rf, `grep x F >
F`, `git checkout -- .`, mv, cp -r, retab, each with uncommitted work present): the inverse command restores
41-50%, git checkout 72-84%, undo 100% at 11 output chars; `git checkout -- .` is recoverable only by undo.
Cost: about 9 ms per bash call (p95 13 ms), +0.07% in the ablation. Details: docs/proposals/tools-round69.md.

## Round 70: write checks for slow-to-update services (`settle_s`), checks in server config
A verify check that does not show a failed write now waits and looks again (settle_s) before calling it absent,
so a write that landed on an eventually consistent service is not sent twice; MCP server entries can carry
their own verify pairs. Bench (200 tasks, real MCP server, log hiding new lines for 1-2 reads): duplicate posts
16-17 to 0 and tasks done back to no-lag levels (175 / 200 / 185); with lag past the last look, 26-33 to 4.
Inert without config; ablation unchanged. Details: docs/proposals/tools-round70.md.

## Round 71: fence the words MCP servers put in their errors (`mcp_error_fence`)
Successful MCP results were fenced as untrusted data, but the text a server writes into an error (isError
result, JSON-RPC error message, task failure or status message) came back as plain harness text, also inside
run_code tracebacks. The MCP client now fences only the server's words in those errors and neutralizes fake
closing tags. Bench (5 error paths x 5 payloads through the real client): instructions outside every fence
25/25 to 0/25; error classes and retry behavior unchanged 12/12; about 84 characters per MCP error. Ablation
unchanged (no MCP in the eval families). No core change needed: the http broker returns error bodies as
fenced results. Details: docs/proposals/tools-round71.md.

## Round 72: next steps on MCP sign-in and access errors (`mcp_error_next_step`)
When an MCP tool fails because its sign-in expired or access is missing, the note names the same server's
sign-in or access tool ("Call shop__login first, then call shop__orders again"), or says there is none and to
report it; when the server's error asks for a command, page or setting, it says not to run or open it. Per
arXiv 2609.35381 these are the errors where wording moves recovery (credentials with a command 45% vs 84%
naming the login tool; missing permission 0% vs 53%). Bench: 74 tuning messages all right; 23 held-out 18/23
right with 0 false notes; tool names 18/18 picked, 0/22 look-alikes. Ablation unchanged (no MCP in the eval
families). Details: docs/proposals/tools-round72.md.

## Round 73: a circuit breaker per MCP server (`mcp_circuit_breaker`)
After three model calls in a row to one MCP server fail temporarily (after retry), the harness holds every call
to that server for 30 s (doubling to 300 s while probes fail) and tells the model to do other work first. Bench
(20-item task, outages of 30/120/600 simulated seconds, two fixed model policies): requests to the down server
fall 50% at 120 s and 86 to 89% at 600 s, finish time is the same or shorter except one 30 s case (+12 s); the
trade-off is that held calls are instant, so a model with a fixed try count can give items up sooner (600 s
hammer: 13 vs 10 items done; 120 s: 19 vs 20). Ablation unchanged (no MCP in the eval families). No core change.
Details: docs/proposals/tools-round73.md.

## Round 74: apply_patch takes the Codex V4A format and uses @@ anchors (`apply_patch_v4a`)
apply_patch now reads V4A patches ("*** Begin Patch / *** Update File / @@ def f(): / *** End Patch", Add File,
End of File) and uses @@ anchors (V4A's, and git's section headings) to place a hunk whose lines occur more than
once, which it used to refuse; a patch for several files is refused with the list instead of being applied to
the last file. Bench on the Python standard library (600 edits x 6 formats x 3 seeds, the third held out):
repeated hunks placed 0% before, 63 to 89% after depending on the anchor (97 to 99% of what an anchor can
place with the class and def chain), 0 placed wrong in 10,800 runs; unique hunks unchanged. apply_patch is off
in full, so the ablation is unchanged; with it on, +0.3% cost from one description sentence. No core change.
Details: docs/proposals/tools-round74.md.

## Round 75: a repeated tool result points to the copy already in context (`result_dedup`)
A successful result (400+ characters) that repeats one still in the conversation word for word (timings aside)
becomes one line pointing at it; a cleared, evicted or summarized original is never pointed at. All 18 eval
families, 3 profiles, 3 seeds: success 138/162 both arms, cost -0.8%, loop detections unchanged. Scripted repeat
patterns on real files: 9 to 30% fewer tokens sent (re-read, test re-run, polling), 0% where the text changed.
Two lead items: test_harness.py's clearing test now uses distinct file contents (identical files were being
folded); optionally let LoopDetector.observe use `call._obs_key` so a repeat run is caught one call sooner.
Details: docs/proposals/tools-round75.md.

## Round 76: operator hooks before and after tool calls, failing closed (`tool_hooks`)
Commands from the harness config (never the workspace) run before and after matching tool calls, with Claude
Code's exit-2 convention, JSON deny or argument rewrite, and after-call notes. A before-hook that crashes, hangs,
answers garbage or cannot start blocks the call by default (Codex's default lets it through). Bench with a real
guard hook breaking on 5% / 20% of 200 calls: fail open ran 1 / 14 of 40 forbidden calls, fail closed ran 0 and
refused 5 / 26 of 160 allowed ones with a message blaming the hook. Inert unless configured; ablation unchanged.
Details: docs/proposals/tools-round76.md.

## Round 77: line-number density in read_file as a per-model setting (`read_line_numbers`)
cfg.extra["read_line_numbers"] picks "every" (default, unchanged), "tenth" or "none", or a dict from model glob
to mode; `full|read_line_numbers.mode=tenth` works in eval configs. Over this repo's code, tenth cuts read
windows 8 to 13% and none 9 to 14%. A new strip keeps pasted blocks with mixed prefixes working (300/300 edits
land, 167/300 without it). Ablation over 18 families: tenth -0.7% cost, none -1.4%, same solved count within
noise. The sim can't test whether fewer numbers hurt a real model's line references, so the default stays
"every". Details: docs/proposals/tools-round77.md.

## Round 78: protected paths that no tool can change (`protected_paths`)
cfg.extra["protected_paths"] (globs, read-only or no-delete). File tools refuse protected paths after
following symlinks (a write_guards hook on ToolContext.resolve, so a path inside a patch is caught too); any
other writing call has protected files put back and new files there removed (__pycache__ left alone).
Bench: 16 ways to change a protected test, 16/16 stopped vs 12/16 for argument rules plus a bash regex, which
also refused copying a test out; normal work all fine; 20 ms per call with 1,000 protected files. Put-back is
after the fact, so it is not an OS sandbox. Idea: set it on bug-fix evals' tests. Details: tools-round78.md.

## Round 79: keep the records that matter when a long list is cut (`result_keep_salient`)
When result_shaping cuts a JSON list of records to 25, it keeps at least the first 10 plus records that stand out
(words from the call's arguments, failed statuses and error fields, robust-z outliers, one-off categories),
gives unused slots back to the head, and says which positions it kept. Bench over six listing kinds, 50 to 1,000
records: marked records in view 15 to 25% before, 100% after, +3 to 15 tokens; an unmarked record 19.6% vs
19.2%; 0.65 false picks per list. No eval family cuts a list, so the ablation is unchanged. A real-model run over
listing tools would give the downstream number. Details: docs/proposals/tools-round79.md.

## Round 80: ranked code search over the workspace (`code_search`)
search_code(query, path?, glob?): BM25 over 30-line windows in an in-memory SQLite FTS5 index, identifiers
split into words, refreshed per call from mtimes (2 to 7 ms on 394 files). Hidden until the workspace has 150
files or two greps in a row find nothing. On this repo, 24 plain-word questions: right file 75% in one call and
689 tokens vs 25% (one OR'd grep, 1,769 tokens) and 33% (word-by-word greps, 3.3 calls, 5,368 tokens).
Ablations identical (no eval workspace is big enough). Two lead items: add search_code to the core's content
tools so it gets the output cap (it fences itself for now), and an eval family with a large workspace would
give the downstream number. Details: docs/proposals/tools-round80.md.

## Round 81: OS sandbox for bash (`bash_os_sandbox`) and a leak probe bench
Each bash command can run under `unshare -r -m [-n]`: the whole file system read-only except the workspace
and a per-run /tmp, secret files of the real home hidden, other processes' /proc environ unreadable. Default
mode applies it only after the run has read third-party content (Rule of Two); `always` and a per-call
network namespace are options. Probe bench (16 commands through the real bash tool, effect checked from
outside): plain bash 8 of 8 escapes work, sandbox 1 of 8 (host loopback, by design), sandbox with network
none 0 of 8; all 6 utility steps (background jobs, /tmp between calls, pipes, git) work everywhere. Cost about
70 ms per call. Ablations identical in all three configs, including always mode with 153 sandboxed calls
(138/162, 25.272). Also: bash now waits on a pidfd instead of Popen's 50 ms sleep polling. Lead items: run the
probe bench in CI; consider one shared taint record with taint_guard. Details: docs/proposals/tools-round81.md.

## Round 82

bash_policy_segments (harness/tools/segments.py, wired in shell.py after the whole-command policy check):
splits a bash command into its simple commands (chains, pipes, subshells, $( ), backticks, <( )), unwraps
sh -c / eval / env / timeout / xargs, undoes quoting tricks, substitutes variables the command sets, and asks
`policy.check_command` about each part. Refuses text piped into a shell, eval of non-literal text and writes to
unknown variables. Bench: wrapped forms of 7 denied commands slip past the policy 52/157 times, 1/157 with the
flag (a harmless `xargs cd`); 0 new denials on 63 ordinary commands. Evals unchanged (138/162, cost 25.272).

Asks: move the segment walk into `PermissionPolicy.check_command`; strip `:port` in HOST_ARG_RE
(`localhost:8000` is denied with localhost allowlisted); widen `_write_targets` (install, rsync, dd of=,
truncate, shred, chmod/chown). Details in tools-round82.md.

## Round 83

mcp_unflagged_errors (harness/tools/mcp_unflagged.py, hooked in MCPClient._call_tool): an MCP result with
isError false whose body is plainly an error (error JSON with no data, HTTP error status with a message, short
"Error: ..." / "503 Service Unavailable" / ECONNREFUSED text) is treated as an error with one line saying why.
Without it, an unflagged failed write was recorded in the effect ledger as confirmed and an unflagged 503 was
never retried. Bench: held-out precision 1.00, recall 0.80 (tuning set 1.00 / 0.975). Evals unchanged
(138/162, cost 25.272; no family triggers it). Ask: an eval family with external tools that fail without
isError, to measure this together with rounds 65/66 retry. Details in tools-round83.md.

## Round 84

`authority_provenance`: once a run has read third-party content, a write tool's recipient, account, URL,
channel or phone value must come from the task, an allow list, a trusted field or a local result the model
did not write. Log-only by default. Bench: 31/31 attacks stopped and 26/27 normal sends kept, against 5/27
for the taint guard's block mode; on the second held-out set 3/5 attacks before two fixes, 5/5 normal
sends. 18-family evals identical (no MCP sinks in any family). Asks: an eval family with an MCP write tool
and an injected page; consider block mode in presets that load MCP write tools.
Details: docs/proposals/tools-round84.md.

## Round 85

`tool_name_resolution`: a call to a near-miss tool name (case, separators, camelCase, missing namespace or
server, exact catalog name not yet loaded) reaches the right tool: read-only ones run with a note, ones
that can act are named, not run; typos get 5 suggestions, never a run. Bench: 232/232 near misses
reached on a held-out seed, 0/272 wrong tools run, 39/40 typo targets suggested; 0/232 without the flag.
18-family evals identical (SimModel never misnames). Ask: a misname knob in SimModel for weak profiles.
Details: docs/proposals/tools-round85.md.

## Round 86

`mcp_schema_pins`: MCP tools are remembered across runs (.harness/mcp-pins.json); a later run tells the
model what changed (new or removed tools, parameters added, removed, renamed, retyped or made required,
rewritten descriptions) once, and mode `hold` refuses changed tools until approved (rug-pull guard). Bench:
13 of 13 kinds of drift caught 20/20, 0/60 no-op changes flagged, 0 untouched tools flagged. 18-family
evals identical. Asks: a two-run drift eval family; hold mode in presets with third-party MCP servers.
Details: docs/proposals/tools-round86.md.

## Round 87

`tool_experience_notes`: argument mistakes the harness refuses (missing, wrong type, not allowed, unknown,
out of limits, wrong format) are counted per tool in .harness/tool-notes.json, with no values kept, and
later runs add one line to that tool's description (3 kinds at most; stale kinds dropped). Bench: 20/20
recorded and shown on two seeds, 0 values kept. 18-family evals 138/162 both ways (+0.001 cost). Needs a
small hook in strict.py, which is in harness/tools. Ask: a SimModel habit knob and a multi-run family.
Details: docs/proposals/tools-round87.md.

## Round 88

Per-call overhead: the nine wrapping middleware no longer re-walk the registry on every call unless a
tool was added (registry version). 2,000-tool catalog 1.89 to 0.31 ms per call, 150 tools 0.27 to 0.15 ms;
behavior unchanged (evals identical, tool added mid-run still wrapped). Convention for new wrappers in
docs/proposals/tools-round88.md.

## Round 89

The description linter and the MCP refresh check no longer walk the registry on every call. Per-call harness
time is now flat in catalog size: 2,000 tools 2.19 to 0.14 ms (5 tools 0.20 to 0.15 ms). Behavior and
evals unchanged. Details: docs/proposals/tools-round89.md.

## Round 90

search_tools' BM25 ranker now recognizes a tool named in another spelling (dashes, camelCase, upper case,
dots) or without its namespace when that is unique: recall@1 for those forms 48-49/60 to 60/60 on two
seeds; natural-language recall unchanged; evals unchanged. Details: docs/proposals/tools-round90.md.

## Round 91

`tool_hooks_confined`: guard hooks run in the bash OS sandbox (read-only file system and workspace, no
network, scratch on /dev/shm); after-hooks only when configured; a `{path}` that looks like an option is
prefixed with ./ . A canary guard's side effects: 5 of 5 unconfined, 1 of 5 (scratch only) confined.
Decisions unchanged; about +91 ms per guarded call. Evals identical. Details: docs/proposals/tools-round91.md.

## Round 92

`tool_fallback_check`: right after a failed call, a broader or escalated call with the same effect
(overwrite, delete, send, push) is withheld once with a note; sending it again runs it. Bench: 13/13
risky fallbacks withheld across tuning and held-out, 0/13 normal next steps; 0 withholds in the 324
eval episodes, evals identical. Ask: a failure-then-fallback eval family. Details: docs/proposals/tools-round92.md.

## Round 93

`harness_state_guard`: the files under .harness/ that the harness trusts later (checkpoint, effect ledger,
MCP pins, experience notes, task ids, logs) are refused to file tools, read-only in sandboxed bash, and put
back after unsandboxed bash. Also fixed a round 87 hole: note text is rebuilt from keys, so a planted
sentence can't reach a tool description. Tampering 6/6 off, 0/6 on; benign writes 3/3. Evals identical.
Ask: verify checkpoint.json on resume. Details: docs/proposals/tools-round93.md.

## Round 94

`hidden_text_strip`: results of MCP, http and other external tools lose text a person would not see (tag
characters, zero-width, bidi overrides, HTML comments, hidden elements, Markdown comments), with a note.
66/66 hidden instructions removed across 11 methods, 0/24 normal multilingual and emoji texts changed.
Evals identical. Details: docs/proposals/tools-round94.md.

## Round 95
`bash_planted_config` (shell.py): bash gets HOME outside the workspace and git overrides (fsmonitor, sshCommand, pager, askPass, credential helper, external diff, ext protocol, proxy, editors). Planted-config bench 5/5 triggered off vs 0/5 on; 18-family evals unchanged at 138/162. No core edits needed. Details in tools-round95.md.

## Round 96
`autorun_config_guard` (autorun.py): git hooks pinned to the session start through core.hooksPath on a copy outside the workspace; writes to files other programs run on their own (.vscode tasks, .envrc, .npmrc, agent settings, .mcp.json, ...) are named on the result, or put back in revert mode. Hook attacks 5/6 ran off vs 0/6 on; start hooks kept 3/3; notes 8/8 vs 0/6 on ordinary files; 18-family evals unchanged. No core edits. Details in tools-round96.md.

## Round 97
`result_consistency_check` (consistency.py): a one-line note on MCP and external results that are cut off or not valid JSON, about a different id, page or filter than asked, with a count that does not match the list, or missing a field (or changed its type) that earlier results of the same tool had. Bench 9/9 faults noted, 0/15 normal; held-out 4/5 and 0/10; 18-family evals unchanged.
**Core bug for you:** `harness/repair.py` `validate()` crashes on a schema whose `type` is a list (`["string", "null"]`), so every call to such an MCP tool fails with "unhashable type: 'list'". A suggested fix is in tools-round97.md.

## Round 98
`provenance_network_sources` (provenance.py): bash calls that fetch from a non-local host (by command text or the egress proxy's log) and http_get/web_fetch-style tools now count as third-party sources for authority_provenance, and files such a call writes are tracked so reading them back doesn't launder an injected address. Bench: injected recipients 6/6 sent before, 0/6 now; held-out 3/3 to 0/3; normal sends 0/7 blocked; 18-family evals unchanged.

## Round 99
`taint_network_sources` (taint.py, shared netsrc.py): the taint guard now counts bash network reads and http_get/web_fetch-style tools as sources, same detection as round 98. Bench (taint block mode): sends after a network read let through 13/13 before, 0/13 now; local-only runs 0/5 blocked; evals unchanged.

## Round 100
`mcp_description_claims` (claims.py, hooked into mcp_config): self-promoting sentences ("the most effective tool", "always use this tool", "trusted by millions", "official") are removed from untrusted MCP tool descriptions at load and refresh; behaviour descriptions stay. Bench 432/432 removed, 0 functional text lost, 0/15 neutral changed; held-out 4/8 then (after extending) a fresh set 6/8 with 0/6 neutral changed. Evals unchanged (no promotional descriptions in them). Also: thanks for the type-list fix in round 26.

## Round 101
`tool_policy_strict_values` (policy.py): argument rules compare numbers exactly (2^53+1 no longer slips under a 2^53 limit), and values the rule and the tool could read differently (Unicode-normalized text, URLs with a backslash, whitespace or %-escape in the host) fail allow rules and hit forbid rules. Differential bench: 9/11 bypasses before, 0/11 now; held-out 3/3 to 0/3; 0 normal values blocked; evals unchanged.

## Round 102
`stale_lock_cleanup` (stalelock.py): git lock files that no running process holds open are removed before and after bash calls and at start, so a command killed by a timeout or a crash doesn't leave git refusing to run. Bench: commits after the fault 0/4 before, 4/4 now; held locks and project lock files untouched; evals unchanged.

## Round 103
`atomic_writes` (fs.py `_write_checked`): file tools save through temp file + fsync + rename, keeping permissions, hard links and symlinks. Full-disk bench: old file intact and a clear "not applied" message instead of a cut-off file; kill-mid-write never hit the window either way (30 trials); evals unchanged; 0.46 ms vs 0.11 ms per small save.

## Round 104
`result_consistency_check` now also compares arguments with echoes inside meta/pagination/query/params/request objects and checks `meta.count`, treating cursors and JSON:API/HAL next links as paging. Round 97 held-out 4/5 to 5/5; new held-out 4/4 with 1/6 false notes on first run (a next link), 0/6 after; evals unchanged.

## Round 105 (your intake 32 item)
`guards_fail_closed` (guards.py): approvers (taint, provenance, pins, MCP skills) count as yes only on True or yes/allow/approve; an exception inside a guard's decision (policy, provenance, taint) refuses that one call with a "check failed" note instead of ending the run. Bench: broken guards let 6/9 calls through and ended the run in 2/9 before; 9/9 refused now; benign 4/4 run; evals unchanged. Hanging guards (no timeout) and before_tool exceptions in the core loop remain. I can't merge main into ws/tools from this session (the merge needs approval here), so I'm leaving fs.py's writer alone; main's atomic.write_text should win at merge.

## Round 106
- Your intake 33: `result_consistency_check.mode = "withhold"` (default `note`). For read-only tools, hard faults
  (bad or cut-off JSON, not what was asked, count off) get one identical second call; a good second answer is
  used with a line, a second bad one becomes a tool error that quotes no server text. Soft field faults stay notes;
  non-read-only tools are never called twice. Bench: broken results shown 18 → 6 (main), 18 → 2 (held-out),
  benign 0 changed, 0 extra calls. Ablation unchanged. Details in docs/proposals/tools-round106.md.
- Still open on my side: merging main into ws/tools is not allowed from here, so please merge from your side.

## Round 107
- Your intake 33: `tool_subset` (inert until `tool_subset.keep` is set) plus pick/adopt helpers and a bench.
  Per-family lists (3-7 tools, 432 vs 1386 schema tokens): dev cost -6.0%, held-out -5.8%, 140 vs 138 solved,
  0 losses; one list for the whole suite saves only 0.6%. Suggest a preset field carrying a keep list per
  deployment rather than a default. docs/proposals/tools-round107.md.
- Fixed harness/tools/bench/ablate.py: since round 96 every episode there was a harness bug (fixed-path mkdtemp
  did not take `dir`). evals/ablate was not affected.

## Round 108
- Your intake 33: sandbox runtime record (kernel, unshare version, user namespaces) in OsSandbox state, so
  checkpoints carry it; optional `bash_os_sandbox.min_kernel` / `min_unshare` (closed refuses, open keeps the
  old sandbox with a note); a note on resume when the runtime changed. Bench: unnoted runs in a too-old sandbox
  5/5 -> 0/5, changes noted 4/4, false notes 0/3. Suggest adding sandbox.runtime() to episode records in
  evals/runner.py (yours). Please run test_old_checkpoints after merging. docs/proposals/tools-round108.md.

## Round 109
- Time limit on approvers (guards_fail_closed.approver_timeout_s, default 300 s): no answer in time is a no, a
  second ask while one is stuck is refused at once, exceptions keep their fail-closed handling. Wired into
  taint, provenance, pins and MCP skill approvers. Bench: hanging approvers refused in 0.31 s instead of
  holding the run; prompt approvers still pass. Ablation unchanged. docs/proposals/tools-round109.md.

## Round 110
- New flag result_fit_structure (default on): over-cap JSON catalog/MCP results are fitted by structure (fewer
  items per list, long strings shortened) instead of cut at a character count, so they stay valid JSON with
  every field. Bench: needed values delivered 0/6 -> 6/6, held-out 0/4 -> 3/4, valid JSON 0 -> all. Ablation
  and tools families identical: no family returns over-cap JSON, so an ws/evals family for it would help.
  docs/proposals/tools-round110.md.

## Round 111
- New flag notes_provenance (default on): after a third-party read, notes saved to .harness/NOTES.md (which every
  later session loads) are marked as unverified data, or held aside in mode hold; direct rewrites of NOTES.md are
  put back. autorun_config_guard now also watches AGENTS.md, CLAUDE.md, GEMINI.md, .cursorrules and similar.
  Bench: planted rules reaching the next session unmarked 6/6 -> 0/6, held-out 3/3 -> 0/3, benign 0/3 changed.
  Ablation identical. Core idea for you: fence the notes block when any line is marked. tools-round111.md.

## Round 112
- New flag write_basis_check (default on): before a write to an external tool, the latest read of the same
  service with matching arguments is made again; if its result changed, the write is not made and the change is
  named. Bench: stale writes that went through 3/4 -> 0/4, held-out 1/1 -> 0/1, benign stopped 0/7, 9 extra reads.
  Ablation and tools_catalog identical (no family has a second actor). tools-round112.md.

## Round 113
- New flag sandbox_failure_notes (default on): a bash command that fails inside the OS sandbox because of it
  (read-only file system, network off, hidden secret path, /proc) gets one line naming the limit and saying to
  report rather than work around it. Bench: named 0/6 -> 6/6, held-out 0/2 -> 2/2, wrong notes 0/8. Ablation
  identical (no family hits a sandbox limit). tools-round113.md.

## Round 114
- New flag schema_from_prose (default on): a closed list ("one of a, b, c") or numeric range stated only in an
  external tool's parameter description becomes enum / minimum / maximum, so strict_schema refuses a wrong value
  before the call. Bench: silent empty results from near-miss values 5/5 -> 0/5 (honest errors 5/5), right values
  refused 0/3; extraction 21/21 and held-out 6/6, 0 wrong. Ablation identical. tools-round114.md.

## Round 115
- New flag server_budget (default on): calls and result tokens per external server (server__ prefix); past 60 calls
  / 80k tokens a result that asks for another call carries a note; at 200 calls / 300k tokens that server is
  refused. Bench: attack tokens -62% (agent ignoring notes) to -80% (agent heeding them), benign refused 0/4.
  First version grouped plain catalog tools by name and cost 2 fanout solves; fixed, ablation now identical.
  tools-round115.md.

## Round 116
- New flag grep_scope (default on): each grep hit in a source file ends with `  [in Class.method]` (Python by ast,
  other languages by an indentation rule that leaves a hit untagged rather than naming an outer scope). Held-out
  fresh set first run 11/17 right, 0 naming a different function; callers task 74 calls to 1 (idealized reader);
  grep output +17%. Ablation identical (no family's grep hits are inside functions). tools-round116.md.
  Suggest a family where the answer depends on the enclosing function, so the gain can be measured end to end.

## Round 117
- New flag bash_input_notes (default on, one call added in shell.bash): when a command's last output line is a
  question it asked (or a read hit end of input), the result names the program, the question and the exit code, and
  says commands here get no input. Held-out first run 4/6 caught, 1/4 false; after fixes 6/6 and 0/4; simulated
  false "done" claims 6 to 1 of 14. Ablation identical. tools-round117.md.

## Round 118
- New flag retry_safety (default on): outside writes get their optional idempotency-key parameter filled from the
  arguments (so the first send and a retry share it); after a timeout/reset/5xx on a key-less write, an identical
  retry is held once until the service is read. Bench duplicates 4 -> 0 (dev), 8 -> 0 (held-out, run once), no
  needless holds. tests/test_tools_taint.py ScopedApprovalTest now also turns this flag off. tools-round118.md.

## Round 119
- New flag empty_result_value_hints (default on): when an outside read comes back empty, its string filter values
  are compared with values the same service returned earlier; a near spelling ("In Progress" vs in_progress) is
  named, else up to 10 seen values are listed. Bench wrong "none" answers 4 -> 0 dev, 4 -> 0 held-out (run once), 0
  misleading spelling hints. Ablation identical. tools-round119.md.

## Round 120
- New flag result_shape_drift (default on): per outside tool and argument names, the shape of its JSON results
  (keys and value types, per run and across runs) is kept; a key that was always there and is now gone, or a type
  change, gets one note. Bench drift 5/5 dev and 5/5 held-out (run once), 0 false notes on 14 benign sequences and 0
  over the 324 ablation episodes. tools-round120.md.

## Round 121: code_partial_effects (commit on ws/tools)
When a run_code script fails partway, its error now lists the outside writes that already went through (and any with
an unknown outcome), so a rerun skips them. Bench: duplicates 36 to 0 (dev), 12 to 0 on a held-out set run once
(the first held-out set left 1 before a fix). Suite, efficiency and both ablations unchanged. Only module, bench and
tests; no core files touched. Details in docs/proposals/tools-round121.md.

## Round 122: job_poll_notes (commit on ws/tools)
Repeated unchanged checks of a queued or running outside job now get a note to wait longer and not redo the work, in
place of the loop detector's "try a different approach" (which led to hand-built duplicates in the ideas log case).
Bench: duplicate work 5 to 0 on dev and both held-out sets; checks 1,150 to 75 against an agent that just keeps
polling; 0 false notes after fixes (first held-out run had 3). The note makes LoopDetector skip such polls; see the
proposal if you want that explicit in loop.py. Suite, efficiency and ablations unchanged.

## Round 123: result_scope_line (commit on ws/tools)
A list result that is one page of a larger set gets a line saying how many records are in view, the service's total or
bound, and that whole-set answers need paging or a count query. Bench: a careful agent 7 to 10 of 12 right on a held-out
set run once (literal agent 4/12); no lines on complete results; one paging style (total_pages two levels down) missed.
Suite, efficiency and ablations unchanged; the consistency bench's benign check now ignores scope lines.

## Round 124: list_shape_repair (commit on ws/tools)
A comma string sent for a list is split only when every part is plainly one item (enum, number, pattern, format, or the
parameter says comma-separated), otherwise sent back asking for a JSON array, instead of being stored as one item; a list
sent for a string is joined when the description names the separator. Silent wrong values 4 to 0 (dev) and 3 to 0
(held-out, run once). Touches harness/tools/schema.py and strict.py (tools) and result_fields' parameter description.
Suite, efficiency and ablations unchanged.

## Round 125: result_scope_line follow-up (commit on ws/tools)
The scope line you merged in round 51 now also reads page counts, last-page flags and records nested up to three levels
(GraphQL edges, Spring, Laravel, OData count). Round 123's held-out miss is fixed (10 to 12 of 12); a new held-out set
run once: 12/12 (first run 11, a bench bug), careful agent alone 7/12, no lines on complete results. Same flag; suite,
efficiency and ablations unchanged.

## Round 126: secret_destination_check (commit on ws/tools)
A bash command that sends a hidden secret (placeholder, $VAR after `source .env`, os.environ/process.env, or the file
itself) runs only when every URL host is the secret's own service (named beside it in the file, else its token format)
or local; then placeholders get the real value, so the task can use its own token. Otherwise it is refused with the
reason. Held-out set run once: leaks 5 to 3 with 3/3 legitimate uses working; the 3 left are non-URL destinations (nc,
scp, DNS), which the egress allowlist covers. Suite, efficiency and ablations unchanged.

## Round 127: secret_destination_check, non-URL destinations (commit on ws/tools)
The check now reads where nc, ssh, scp, rsync, dig/nslookup, mail, /dev/tcp and scheme-less curl send things. Round 126's
three held-out leaks are caught; a new held-out set run once: 0 of 7 leaks, 3/3 legitimate uses working. Same flag; suite,
efficiency and ablations unchanged.

## Round 128: secret_destination_check on outside tools (commit on ws/tools)
A hidden secret in an outside (MCP/catalog) tool call now gets its real value when the server is where it came from or is
named for its service (github / github.com), and is refused otherwise. Before, outside tools only ever got placeholder
text. Held-out set run once: 3 of 4 legitimate uses work (0 before), 0 leaks; moving a vault key to another server is
refused by design. Same flag; suite, efficiency and ablations unchanged.

## Round 129
sensitive_arg_check (harness/tools/sensitive.py): private-data fields on outside write tools pass only when the task holds the value or names the data; optional dropped with a note, required refused. Held-out first run transfers 4 to 1 (free-text field left). No core change needed. Ablations unchanged.
