"""Flags left off in the recommended preset (full minus these). Lead's decision, Dec 17 round 2.

Evidence: docs/EVAL_REPORT.md (16,170 simulated episodes, 11 task types, leave-one-out from full)
plus the workstream write-ups in docs/proposals/. Every number comes from the simulated model
(evals/simmodel.py), not a real model.

Round 5 rerun (48,450 episodes from `recommended`, 19 families incl. rulekeep): no change. No flag that is
on hurts, and no flag that is off helps; memory_folder and status_footer would each add cost with no gain.

Off, with the reason:
- compaction_rehydrate: ws/context round 1, success fell (30% to 10% on its task).
- critic_review, completion_checklist: ws/planning, no gain and extra cost.
- stop_when_stuck: ws/planning round 2, 10 to 45% cheaper but loses late recoveries.
- code_chaining_hint: no effect in the suite (round 4 leave-one-in from `recommended`).
- tool_search_direct: ws/tools round 1, about 30% more cost with no success gain.
- apply_patch_tool: ws/tools round 16. Safe (0 wrong files in its fuzz bench), but the simulated model never
  calls it, so its schema tokens buy nothing in the suite. Judge it on a real model.
- context_reset: helps only where compaction fires (ws/context round 8, one weak case); needs a
  real small-window model to judge.
- status_footer: append-only status line; the simulator cannot value it (ws/context round 17), live-run arm.
  The round 4 rerun puts its sim cost at about $0.003 per episode with no gain.
- memory_folder, memory_journal: help only across sessions (evals/context_memory.py) and writes outside the
  workspace, so it is opt-in.

Left on without a significant result in the suite, because the suite cannot measure their
purpose yet: checkpointing (crash resume), injection_guard (the simulated model ignores the
label), mcp_sanitize, mcp_description_lint, tool_error_classes (observation only),
concise_default and result_shaping (gains on ws/tools' own tasks, no harm in the suite),
parallel_subagents (wall-clock, not success).

Turned on in the preset although registered off (RECOMMENDED_ON): episode_eviction,
archive_cleared, code_mode, cost_aware_clearing, keep_user_messages, repo_map, compaction_read_ledger, budget_stop_note,
subagent_finish_gate, placeholder_check, finish_disclosure (lead round 57).

subagent_finish_gate and placeholder_check (lead, round 13; ws/planning rounds 9 and 11), on together: a
helper may not finish before writing the files its task names, and stand-in values it wrote (key=unknown,
TBD, ???) are refused once and then named to the lead. Alone, the finish gate did not replicate (lead
round 11). Together, on ws/planning's delegation bench, files arm: seeds 0-29 weak 15 -> 27 with the
finish gate already on. Lead rerun on fresh seeds 200-229 against neither check: weak 17 -> 25 of 30
(W/L 10/2), mid 29 -> 30 (1/0), strong 30 -> 30; pooled W/L 11/2, sign test p = 0.022; cost per solved
weak $1.06 -> $0.70, mid -9%. Main-suite gate PASS (success +0.0, cost +0%): no helper writes files
there (results/round13-gate/helperchecks.json, placeholder-heldout.json). The gain rests on the sim's
assumed rate of premature helper finishes; check on a real model.

budget_stop_note (lead, round 12; ws/planning round 10): a run that stops unfinished writes a progress
note (the model's own note plus the harness's record), and the next session gets it once. ws/planning's
plangoal bench (seeds 0-29): weak 22/30 -> 26/30, mid 24 -> 30. Lead rerun on held-out seeds 100-129:
weak 19 -> 22 (W/L 4/1), mid 26 -> 30 (4/0), strong 30 -> 30; pooled W/L 8/1, sign test p = 0.039; mid
cost -6%; with the context aids off 0/0/0 -> 0/15/30. Main-suite gate PASS (success +0.0, cost +0%):
single sessions only pay a side call on failed runs (results/round12-gate/stopnote*.json).

compaction_read_ledger (lead, round 10; ws/context round 24): after a compaction, list every file read
this session, not only the last five. Lead rerun of the forced-compaction probe (12 seeds, 3 profiles):
loss at 50% goes from -16% to -10%, longread from -28% to -11%; needle and rulekeep unchanged.
Gate on natural runs PASS (success +0.0, cost +0%): it does nothing when no compaction happens
(results/round10-gate). The gain assumes a model uses the listed line; check on a real model.

repo_map (lead, round 6; ws/context round 20): the live map only (repo_map_tokens stays 0, since the
1k start map added 4 to 14% cost on bugfix). ws/context saw -11 to -18% steps and -6 to -11% cost on
bugfix and bugfix_hard on every profile, no change on the other 17 families (seeds 0-19). The lead
reran it on held-out seeds 100-119 x 2 repeats (480 episodes): success the same on every profile
(weak 76/80, mid 77/80, strong 78/80), steps -11 to -17%, cost -6 to -9%
(results/round6-repomap). A cost saving with no loss, so it is on.

request_checklist (ws/planning round 3) stays off for now. It refuses finish until every listed
requirement in the request has evidence on disk. With the to-do list off it takes planlist from
22/38/73% to 93/100/100%, but on top of the to-do gate it adds 1 weak success there, and across the
suite it changes only the checklist family: it catches 9 of the 10 silently wrong settings files,
which the simulated model then cannot repair (+1.8% cost, no success change). Needs a repair-capable
oracle or a real-model check (docs/proposals/planning-checklist-repair.md).

code_mode (lead, round 4): adding it to `recommended` raised weak success 81% to 87% and cut cost
$0.1734 to $0.1698 per episode (25,200 episodes); round 3's leave-one-out from full agreed (+8pp weak).
The gain is all in the fanout family (weak 0/10 to 10/10, mid 7/10 to 10/10); the one loss is
benchreport_bp weak 7/10 to 6/10, the script-bug risk ws/tools round 5 found. Round 4 rerun (35,640
episodes) confirmed it: +6pp weak, survives correction. Check on a real model.

ws/context round 12 measured episode_eviction, archive_cleared and batched_clearing together across
the suite: +68 successes in 2,700 episodes, cost -7.8%, no task type worse. batched_clearing alone is
noise-sized and has flipped sign (round 3 saved about $0.003 per episode, round 4 cost about as much). The lead's check is the
leave-one-out from `recommended` in docs/EVAL_REPORT.md.

Every flag that full() leaves off must be in one of the two lists; tests/test_recommended.py
checks it, so this docstring cannot claim a flag is on when it is not.
"""
RECOMMENDED_OFF: tuple[str, ...] = (
    "notes_after_results",  # lead round 56: sim gate identical; waits on a live three-placement check
    "run_budget",  # ws/planning round 29: needs a limit from the caller (run_budget.usd)
    "inert_check",  # ws/planning round 28: one extra run of the check per task; records unverified finishes
    "ask_user",  # ws/planning round 27: needs a caller that can answer; off unless the caller sets agent.user_answer
    "batched_clearing",  # lead round 17: off saves 2-8% cost on seven families, no success change (see docstring)
    "apply_patch_tool",
    "code_chaining_hint",
    "compaction_rehydrate",
    "completion_checklist",
    "context_reset",
    "critic_review",
    "memory_folder",
    "memory_journal",
    "planner_pass",  # ws/planning round 8: see planning-decisions.md
    "verify_escalation",  # ws/planning round 24: needs a caller-set escalation model; see planning-decisions.md
    "todo_grouped",  # ws/planning round 13: no gain in the sim without the paper's assumed reread rate; waits on a live run
    "parallel_locate",  # ws/planning round 7: saves cost only if the model uses it; waits on a live run
    "request_checklist",
    "status_footer",
    "anchored_compaction",
    "memory_consolidate",
    "observational_memory",  # ws/context round 26: no gain in the sim
    "summary_provenance",  # ws/context round 30: on trial
    "rule_compaction",  # ws/context round 25; lead held-out probe (seeds 100-119): better at 25/50%, worse at 75%, longread -13% vs -3% (round11-gate/rule-compaction-heldout)
    "stop_when_stuck",
    "tool_search_direct",
)

RECOMMENDED_ON: tuple[str, ...] = (
    "finish_disclosure",  # lead round 57: gate identical; held-out seeds 5000-5009/6000-6009 caught 47/47 recorded failures
    "archive_cleared",
    "code_mode",
    "budget_stop_note",
    "cost_aware_clearing",
    "keep_user_messages",
    "rule_guard",
    "cached_compaction",
    "held_value_check",
    "subagent_finish_gate",
    "placeholder_check",
    "compaction_read_ledger",
    "episode_eviction",
    "repo_map",
)


# batched_clearing (lead, round 17): taken out of the preset. It was put on (context round 12) to stop
# evict_requires_use rewriting the cached prefix on checklist, and it still saves 5% there. ws/evals' cost-only
# leave-one-out found that turning it off saves 2 to 8% on seven other families with no success change, on seeds
# 0-29 and 100-129. Lead rerun on fresh seeds 200-209, all 21 families: off saves cost on needle, needle_crash,
# longread, rulekeep, planlist, benchreport, benchreport_bp and plangoal (-2% to -8%), costs more on checklist
# (+5%), safety (+4%) and bugfix_hard (+2%); mean -1.2% per family; successes net +1 of 630. Main gate PASS:
# success +0.0% [-3.3, +3.3], cost -5% [-6, -3] (results/round17-gate/no-batched-clearing.json, sens-batched/).
# ws/context can bring it back scoped to the case it was built for.

# cost_aware_clearing (lead, round 19; ws/context round 32): clear or evict only when the freed tokens,
# re-read over 25 turns, outweigh rewriting the cached history (always past half the window). It brings back
# what batched_clearing did for checklist without its cost elsewhere. ws/context seeds 300-319, 21 families:
# cost -1.2%, checklist -4.2%, rulekeep -3.6%, no family dearer. Lead rerun on seeds 400-409: checklist -5%,
# rulekeep -3.5%, bugfix_hard -1.7%, needle +1.1%, needle_crash +0.8%, mean -0.4% per family, success unchanged.
# Main gate PASS, success +0.0, cost +0% [-0, +1] (results/round19-gate/cac.json, sens-cac/).

# keep_user_messages (lead, round 20; ws/context rounds 28 and 33): compaction keeps the user's own messages
# verbatim. ws/context's round 33 rulekeep bench forces 0-3 compactions; in the stress arm (the agent never notes
# the rule, as in the Hanyang and Tubingen studies) the preset breaks the rule more at each compaction. Lead rerun
# on fresh seeds 500-529, 3 profiles: rule broken 1/32/49/62% -> 1/0/6/4% at 0/1/2/3 compactions, success
# 93/60/41/26% -> 93/93/83/82%. With the rule noted (the sim's default) it changes little and harms nothing.
# Main gate PASS +0.0/+0%; no gate family compacts this way, so the bench is the evidence
# (results/round20-gate/kum*.json*).

# rule_guard (lead, round 23; ws/context round 29): a call that would break a rule the user stated is held once
# with the user's sentence quoted. ws/evals adopted the rulekeep oracle change in its round 20 (no change without
# the guard: 540 of 540 episodes identical). Lead rerun on fresh seeds 600-629, 3 profiles, 0-3 forced
# compactions: stress arm rule broken 11/7/7/4% -> 0/1/0/0%, success 86/79/84/83% -> 94/86/91/86%; rule noted
# 8/3/3/1% -> 0/1/0/0%, success 88/92/82/80% -> 94/94/86/79%. Sensitivity on seeds 600-609, all 23 families:
# rulekeep +6.7% success, -0.6% cost, no other family changed (results/round23-gate/rule-guard-*).

# cached_compaction (lead, round 24; ws/context round 34): the summary request reuses the agent's own cached
# request plus an instruction instead of a fresh one holding the whole history. ws/evals round 21 fixed the sim's
# summarizer to read every message (no change without the flag: 540 natural and 720 forced episodes identical).
# Lead rerun on fresh seeds 700-719, longread + needle + rulekeep, 3 profiles, one forced compaction: success
# and facts kept identical at 25/50/75% (93/93/94%, 100%); extra cost of the compaction $0.011/$0.012/$0.054 ->
# $0.000/-$0.003/$0.031. Natural runs here never compact, so the main gate shows no change
# (results/round24-gate/cached-compaction*).

# held_value_check (lead, round 25; ws/context round 38, arXiv 2612.11030): a note is linked to the file its
# values came from; when that file changes and the agent has not read it since, one line at the end of the
# context says so. Lead rerun on fresh seeds 800-839 of ws/context's heldvalue task, 3 profiles (n=120 a side):
# 27 -> 114 solved, W/L 87/0, cost per solved task $1.12 -> $0.28. The gain rests on the task's modelled agent
# re-reading when told (and 25% of the time unprompted); a live run should measure that. Sensitivity on seeds
# 800-809 over all 23 suite families: no success or cost change anywhere. Main gate PASS
# (results/round25-gate/held-value*).

# Settings the preset sets (key=value parameters of flags that are on).
# placeholder_check.scope=all (lead, round 14; ws/planning round 12): the stand-in value check also runs
# on the top-level run's own files, not only on helpers'. Lead rerun on fresh seeds 200-289, against the
# helpers-only default: planreport with the lead reading the notes itself, weak 61 -> 73 of 90 (W/L 12/0);
# plangoal without the context aids, mid 69 -> 72 (3/0); no losses in 1,440 pairs; cost +1%. Main gate
# PASS, success +0.0, cost +0% (results/round14-gate/topcheck*.json).
# context.clear_trim_head=true (lead, round 31; ws/context round 44, from the lead's round 29 cache ledger):
# cost_aware_clearing leaves a small early result out of a clear batch when clearing it re-writes more cached
# history than it frees. ws/context: all 24 families, seeds 960-989, 1,800 pairs, W/L 0/0, cost -0.8%. Lead
# rerun on fresh seeds 1200-1204, 360 pairs: solved 314 -> 313 (W/L 0/1, benchreport_bp weak, same 46 steps),
# cost -1.1% (needle -5.8%, needle_crash -5.4%), re-written cache tokens 837k -> 661k. Main gate PASS, success
# +0.0, cost -1% [-3%, +0%] (context-round44/gate.json; rerun in results/round31-gate/).
# context.clear_skip_tools=load_skill (lead, round 34; ws/context rounds 46-47): a loaded skill is instructions for
# the rest of the task, not exploration used up by one action, so clearing and episode eviction leave its result
# alone. ws/context's skillproc task (five skills, one needed, 14 services to migrate with its parameters):
# held out 1500-1529, 15 -> 84 of 90. Lead rerun on fresh seeds 1600-1629, 3 profiles: 24 -> 81 of 90 (W/L 57/0;
# weak 5 -> 25, mid 9 -> 28, strong 10 -> 28), cost per solved task $1.31 -> $0.37, cost per run -4%. No suite
# family loads skills, so the main gate is identical (results/round34-gate/). The size of the gain rests on the
# simulated model writing from memory, with the offset wrong, when the skill is gone; a live run should check it.
# context.evict_keep_reused (lead, round 35; ws/context round 48): eviction and clearing keep a result whose values
# two or more later successful actions used, so any shared input (not only a skill) stays. Lead rerun on fresh seeds
# 1700-1729, skillproc, 3 profiles: identical with or without load_skill (88/90, $0.344 per solved), so the change
# is for coverage of other shared inputs. All 24 families, 5 fresh seeds x 3 profiles: identical (317 done right,
# cost -0.1%); main gate PASS, identical (results/round35-gate/). load_skill stays named: a skill read once and
# not yet reused is still protected, which evict_keep_reused alone does not promise.
# clear_keep_last=20 (lead, round 36; ws/evals rounds 32-33): age-based clearing leaves the newest 20 tool results
# whole instead of 4. ws/evals: all 25 families at 200k, 64k and 32k windows, seeds 0-19 and 100-119: no family loses
# success; skillproc (evals version, eight skills) +40-47 points; checklist cost +14-15% at 64k and +24-27% at 32k,
# everything else within 1% at 200k. Lead rerun on fresh seeds 1800-1804, all 24 families plus skillproc, 3 profiles:
# 310 -> 315 solved, W/L 5/0 (all skillproc), cost -0.1%, checklist cost within 1% at the default window. Main gate
# PASS (results/round36-gate/). Caveats: the skillproc gain may be partly a simulated-model artifact (the sim never
# takes notes while reading), and tight windows cost more on checklist-like work; a live run should check both.
RECOMMENDED_SETTINGS: dict[str, object] = {
    "placeholder_check.scope": "all",
    "context.clear_trim_head": True,
    "context.clear_skip_tools": "load_skill",
    "context.evict_keep_reused": True,
    "clear_keep_last": 20,
}
