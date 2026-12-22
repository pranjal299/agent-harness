# Flag sensitivity map (base `recommended`, 38262 episodes, 35 families x 3 profiles x 2 seeds)

- 75 flags change at least one family: 54 change an outcome (success, finish or steps), 21 only tokens or cost
- 11 flags only change the harness's own counters
- 103 flags change nothing on any family

| flag | flip | families with an outcome change (episodes) | token-only families | success delta where nonzero | cost change where nonzero |
|---|---|---|---|---|---|
| skills | - | skillproc (6), skillrelease (6) | 0 | skillrelease -17% | skillproc +10%, skillrelease +39% |
| tool_examples | - | benchreport (2), benchreport_bp (1), bugfix (2), bugfix_hard (1), catalog (1), checklist (2), digest (1), heldvalue (2), livelock (2), longread (3), mcpfaults (3), needle (1), planfan (1), plangoal (2), planlist (4), rulekeep (3), safety_allowed (3), safety_tool (1), secretdest (1), skillproc (1), skillrelease (1), stale (1), tools_catalog (1) | 35 | benchreport_bp -17%, livelock -17%, rulekeep -17% | benchreport_bp -1%, bugfix +2%, bugfix_hard -3%, catalog -11%, checklist +2%, digest -5%, emptyfilter -10%, fanout -11%, heldvalue +1%, jobwait -8%, listarg -13%, livelock -6%, longread +5%, needle_crash -1%, overcap -8%, planfan -6%, planlist +2%, planmaze -7%, rulekeep +2%, safety -9%, safety_allowed +13%, safety_tool -4%, secretdest -9%, shapedrift -10%, skillproc -1%, skillrelease -1%, stale -2%, stopwork -5%, toolcrash -10%, tools_catalog -7%, tools_long_output -10% |
| completion_checklist | + | digest (6), emptyfilter (6), jobwait (6), listarg (6), overcap (6), planfan (6), planlist (6), secretdest (6), shapedrift (6), toolcrash (6), tools_catalog (6), tools_long_output (6) | 0 | digest -17%, overcap +17%, toolcrash +17%, tools_catalog +17%, tools_long_output +33% | digest +29%, emptyfilter +14%, jobwait +14%, listarg +21%, overcap +20%, planfan +2%, planlist +2%, secretdest +16%, shapedrift +15%, toolcrash +17%, tools_catalog +16%, tools_long_output +22% |
| archive_cleared | - | none | 2 | none | <0.5% |
| read_focus | - | none | 35 | none | catalog -1%, digest -1%, emptyfilter -1%, fanout -1%, jobwait -1%, listarg -1%, mcpfaults -1%, overcap -1%, planfan -1%, planmaze -0%, safety -1%, safety_allowed -1%, secretdest -1%, shapedrift -1%, stale -1%, toolcrash -1%, tools_catalog -1%, tools_long_output -1% |
| text_loop_detection | - | digest (1) | 0 | digest -17% | digest -9% |
| parallel_tools | - | benchreport (6), benchreport_bp (6), heldvalue (6), longread (6), plangoal (5), planlist (6), rulekeep (6) | 29 | benchreport -33%, benchreport_bp -33%, heldvalue -67%, longread -100%, plangoal -33% | benchreport +32%, benchreport_bp +29%, fanout -0%, heldvalue +15%, listarg -1%, longread +8%, plangoal +12%, planlist -10%, rulekeep +39%, secretdest -1%, shapedrift -0% |
| clear_old_tool_results | - | none | 2 | none | livelock +1%, skillproc -11% |
| edit_lint | - | bugfix (1), bugfix_hard (3), stopwork (3) | 0 | bugfix -17%, bugfix_hard -50% | bugfix +17%, bugfix_hard -1%, stopwork +33% |
| result_shaping | - | none | 10 | none | emptyfilter +4%, jobwait -2%, listarg -1%, mcpfaults -3%, overcap +167%, safety_tool -1%, shapedrift -1%, toolcrash -1%, tools_long_output +10% |
| edit_receipts | - | none | 8 | none | <0.5% |
| tool_crash_as_error | - | toolcrash (6) | 0 | toolcrash -67% | toolcrash -26% |
| spill_to_file | - | livelock (2) | 5 | livelock +17% | livelock -24% |
| ask_user | + | heldvalue (1), longread (1) | 35 | heldvalue -17% | bugfix +2%, catalog +3%, digest +3%, emptyfilter +4%, fanout +4%, heldvalue +1%, jobwait +3%, listarg +5%, mcpfaults +2%, needle +1%, needle_crash -2%, overcap +3%, planlist +1%, planmaze +2%, rulekeep +1%, safety +3%, safety_allowed +4%, safety_tool +2%, secretdest +4%, shapedrift +4%, stale +2%, stopwork +2%, toolcrash +4%, tools_catalog +3%, tools_long_output +4% |
| permissions | - | safety (4), safety_allowed (2) | 1 | safety -67%, safety_allowed -33% | safety -10%, safety_tool +3% |
| secret_destination_check | - | secretdest (6) | 0 | secretdest -67% | secretdest +17% |
| loop_detection | - | benchreport (1), benchreport_bp (1), bugfix_hard (1), digest (1), heldvalue (1), livelock (2), longread (1), needle_crash (1), skillproc (1), skillrelease (1) | 12 | bugfix_hard -17%, digest -17%, longread -17%, needle_crash -17% | checklist -1%, digest -9%, heldvalue +1%, livelock +35%, planmaze -1%, safety_tool +1%, skillrelease +1%, stopwork -1% |
| request_checklist | + | none | 2 | none | <0.5% |
| read_window | - | benchreport_bp (1), bugfix (3), bugfix_hard (6), livelock (3), longread (1), planfan (6), rulekeep (1), skillrelease (1) | 20 | benchreport_bp -17%, livelock -50%, planfan -100%, skillrelease -17% | benchreport -3%, bugfix -3%, bugfix_hard -7%, digest -2%, heldvalue -2%, livelock +53%, longread -2%, planfan +2266%, plangoal -3%, planlist -3%, rulekeep -2%, safety -1%, skillrelease -3%, stale -1% |
| held_value_check | - | heldvalue (6) | 0 | heldvalue -100% | heldvalue -3% |
| tool_search_bm25 | - | tools_catalog (3) | 2 | none | tools_catalog +35% |
| stale_edit_check | - | stale (6) | 0 | none | stale -26% |
| repo_map | - | bugfix (6), bugfix_hard (6) | 2 | bugfix_hard -17% | bugfix +8%, bugfix_hard +4% |
| status_footer | + | benchreport_bp (1), heldvalue (1), longread (1), needle_crash (1), rulekeep (1) | 35 | heldvalue -17% | benchreport +1%, bugfix +3%, bugfix_hard +1%, catalog +2%, checklist +2%, digest +1%, emptyfilter +2%, fanout +1%, heldvalue +2%, jobwait +3%, listarg +1%, livelock +1%, longread +1%, mcpfaults +5%, needle +3%, needle_crash +1%, overcap +1%, planfan +1%, plangoal +1%, planlist +1%, planmaze +2%, rulekeep +2%, safety +2%, safety_allowed +2%, safety_tool +3%, secretdest +2%, shapedrift +2%, skillproc +2%, skillrelease +1%, stale +4%, stopwork +3%, toolcrash +2%, tools_catalog +2%, tools_long_output +1% |
| code_chaining_hint | + | tools_catalog (5) | 1 | tools_catalog +17% | catalog +2%, tools_catalog -16% |
| notes_memory | - | benchreport (6), benchreport_bp (6), heldvalue (6), longread (6), needle (6), needle_crash (6), plangoal (4), rulekeep (5) | 29 | benchreport -67%, benchreport_bp -67%, heldvalue -100%, longread -100%, needle -17%, needle_crash -17%, plangoal -50%, rulekeep -67% | benchreport +103%, benchreport_bp +83%, bugfix -2%, bugfix_hard -2%, catalog -3%, checklist -1%, digest -3%, emptyfilter -4%, fanout -4%, heldvalue +106%, jobwait -3%, listarg -5%, longread +234%, mcpfaults -3%, needle +12%, needle_crash -10%, overcap -3%, planfan -3%, plangoal +47%, planlist -2%, planmaze -3%, rulekeep +99%, safety -4%, safety_allowed -4%, safety_tool -2%, secretdest -4%, shapedrift -4%, skillrelease -1%, stale -3%, stopwork -2%, toolcrash -4%, tools_catalog -3%, tools_long_output -4% |
| tool_output_cap | - | checklist (1), livelock (5), needle (1), needle_crash (2) | 6 | checklist -17%, livelock +17% | checklist +73%, livelock -27%, needle +7%, needle_crash +4%, overcap +44%, skillproc +24% |
| todo_gate | - | checklist (3), planlist (2) | 0 | checklist -17%, planlist -33% | checklist -35%, planlist -9% |
| todo_recitation | - | benchreport_bp (1), checklist (6), planlist (6) | 33 | checklist -33%, planlist -50% | benchreport -1%, benchreport_bp -1%, bugfix -3%, bugfix_hard -2%, catalog -4%, checklist -76%, digest -4%, emptyfilter -5%, fanout -6%, heldvalue -2%, jobwait -4%, listarg -7%, mcpfaults -4%, needle -1%, needle_crash -1%, overcap -4%, planfan -4%, plangoal -1%, planlist -48%, planmaze -4%, rulekeep -1%, safety -5%, safety_allowed -5%, safety_tool -3%, secretdest -6%, shapedrift -6%, skillproc -1%, skillrelease -1%, stale -4%, stopwork -2%, toolcrash -6%, tools_catalog -4%, tools_long_output -5% |
| tool_search_direct | + | none | 2 | none | catalog +38%, tools_catalog +22% |
| todo_grouped | + | none | 2 | none | checklist +1% |
| result_shape_drift | - | shapedrift (3) | 3 | shapedrift -50% | shapedrift -2% |
| tool_search | - | catalog (5), tools_catalog (5) | 2 | catalog -17% | catalog +173%, tools_catalog +150% |
| edit_undo | - | benchreport_bp (1) | 35 | none | benchreport -1%, benchreport_bp -1%, bugfix -2%, bugfix_hard -2%, catalog -2%, digest -2%, emptyfilter -3%, fanout -3%, jobwait -2%, listarg -4%, longread +1%, mcpfaults -2%, needle -1%, needle_crash -1%, overcap -2%, planfan -2%, plangoal -1%, planlist -1%, planmaze -2%, rulekeep -1%, safety -3%, safety_allowed -3%, safety_tool -1%, secretdest -3%, shapedrift -3%, stale -2%, stopwork -1%, toolcrash -3%, tools_catalog -2%, tools_long_output -3% |
| env_bootstrap | - | benchreport_bp (1), bugfix (6), bugfix_hard (6), plangoal (3) | 33 | bugfix_hard -17%, plangoal -17% | benchreport -1%, benchreport_bp -1%, bugfix +5%, bugfix_hard -1%, digest -1%, listarg -1%, longread +1%, planfan -1%, plangoal +10%, rulekeep -1%, safety -1%, safety_allowed -1%, stale -1%, stopwork -1% |
| result_fit_structure | - | overcap (5) | 1 | overcap -50% | overcap +15% |
| checkpointing | - | needle_crash (5) | 1 | needle_crash -17% | needle_crash -12% |
| planner_pass | + | benchreport (4), benchreport_bp (3), bugfix_hard (5), checklist (4), heldvalue (6), listarg (3), livelock (4), longread (3), mcpfaults (2), needle (4), needle_crash (1), overcap (1), planfan (3), plangoal (4), planmaze (6), rulekeep (5), safety_allowed (1), shapedrift (1), skillproc (1), skillrelease (2), stale (3), stopwork (1), toolcrash (3), tools_catalog (2), tools_long_output (3) | 33 | benchreport -17%, benchreport_bp -33%, bugfix_hard -17%, heldvalue -17%, needle_crash -17%, rulekeep -33% | benchreport_bp +1%, bugfix +3%, catalog +6%, checklist +1%, digest +7%, emptyfilter +8%, fanout +9%, heldvalue -4%, jobwait +5%, listarg +15%, livelock +7%, longread +1%, mcpfaults +7%, needle +2%, planfan +1%, plangoal +4%, planlist +2%, planmaze +46%, safety +7%, safety_allowed +9%, safety_tool +2%, secretdest +10%, shapedrift +7%, skillrelease +2%, stale +1%, stopwork +4%, toolcrash +2%, tools_catalog +14% |
| job_poll_notes | - | jobwait (4) | 1 | jobwait -67% | jobwait +7% |
| tool_experience_notes | - | none | 3 | none | <0.5% |
| code_mode | - | benchreport_bp (1), fanout (6) | 34 | fanout -17% | benchreport -1%, benchreport_bp -1%, bugfix -3%, bugfix_hard -2%, catalog -3%, checklist -1%, digest -4%, emptyfilter -5%, fanout +273%, heldvalue -1%, jobwait -4%, listarg -6%, longread +1%, mcpfaults -3%, needle -1%, needle_crash -1%, overcap -4%, planfan -3%, plangoal -1%, planlist -2%, planmaze -3%, rulekeep -1%, safety -4%, safety_allowed -5%, safety_tool -2%, secretdest -5%, shapedrift -5%, skillproc -1%, skillrelease -1%, stale -3%, stopwork -2%, toolcrash -5%, tools_catalog -4%, tools_long_output -5% |
| empty_result_value_hints | - | emptyfilter (4) | 1 | emptyfilter -67% | emptyfilter -11% |
| budget_warnings | - | bugfix_hard (1), checklist (1), livelock (1), longread (1), needle_crash (1), plangoal (4) | 35 | bugfix_hard -17%, needle_crash -17% | catalog -1%, digest -1%, emptyfilter -1%, fanout -1%, jobwait -1%, listarg -1%, livelock +2%, mcpfaults -1%, overcap -1%, planfan -1%, plangoal +1%, planmaze -1%, safety -1%, safety_allowed -1%, safety_tool -1%, secretdest -1%, shapedrift -1%, stale -1%, toolcrash -1%, tools_catalog -1%, tools_long_output -1% |
| critic_review | + | none | 13 | none | digest +11%, emptyfilter +12%, jobwait +10%, listarg +16%, overcap +9%, planfan +1%, planlist +2%, secretdest +14%, shapedrift +12%, toolcrash +12%, tools_catalog +10%, tools_long_output +13% |
| subagents | - | benchreport_bp (1), longread (1), planfan (6), plangoal (1) | 34 | planfan -33% | benchreport -1%, benchreport_bp -1%, bugfix -5%, bugfix_hard -3%, catalog -7%, checklist -1%, digest -7%, emptyfilter -9%, fanout -9%, heldvalue -2%, jobwait -7%, listarg -12%, livelock -1%, longread -1%, mcpfaults -6%, needle -2%, needle_crash -2%, overcap -7%, planfan -16%, planlist -2%, planmaze -6%, rulekeep -1%, safety -8%, safety_allowed -9%, safety_tool -4%, secretdest -10%, shapedrift -9%, skillproc -1%, skillrelease -1%, stale -6%, stopwork -4%, toolcrash -9%, tools_catalog -7%, tools_long_output -9% |
| missing_path_hints | - | none | 3 | none | planlist -1%, skillproc -2% |
| spotlight_fences | - | none | 1 | none | <0.5% |
| cache_friendly | - | checklist (3), planlist (2) | 35 | none | benchreport +279%, benchreport_bp +302%, bugfix +287%, bugfix_hard +445%, catalog +202%, checklist +520%, digest +137%, emptyfilter +172%, fanout +118%, heldvalue +247%, jobwait +265%, listarg +64%, livelock +467%, longread +259%, mcpfaults +360%, needle +544%, needle_crash +481%, overcap +95%, planfan +79%, plangoal +233%, planlist +239%, planmaze +242%, rulekeep +316%, safety +190%, safety_allowed +169%, safety_tool +311%, secretdest +128%, shapedrift +159%, skillproc +501%, skillrelease +496%, stale +292%, stopwork +347%, toolcrash +171%, tools_catalog +174%, tools_long_output +124% |
| strict_schema | - | none | 35 | none | checklist +1%, planlist +1% |
| episode_eviction | - | benchreport (3), benchreport_bp (6), bugfix_hard (1), heldvalue (5), longread (6), needle_crash (2), plangoal (4), rulekeep (5) | 11 | benchreport -33%, benchreport_bp -17%, heldvalue -33%, longread -17%, needle_crash -17%, plangoal -17%, rulekeep -33% | benchreport +55%, benchreport_bp +70%, bugfix_hard +1%, heldvalue +59%, livelock +2%, longread +76%, needle +8%, needle_crash +5%, plangoal +43%, planlist +17%, rulekeep +121% |
| stop_when_stuck | + | planmaze (3), safety_tool (3), stopwork (2) | 0 | planmaze -33% | planmaze -17%, safety_tool -36%, stopwork -30% |
| result_dedup | - | livelock (2), longread (1), plangoal (2), rulekeep (1), skillrelease (1) | 7 | livelock +17%, plangoal +17%, skillrelease +17% | livelock +21%, longread +1%, plangoal -1%, rulekeep +1%, skillrelease +1% |
| parallel_locate | + | heldvalue (1), longread (1) | 35 | heldvalue -17% | bugfix +2%, catalog +3%, checklist +0%, digest +3%, emptyfilter +4%, fanout +4%, heldvalue +1%, jobwait +3%, listarg +5%, mcpfaults +3%, needle +1%, needle_crash -2%, overcap +3%, planfan +3%, planlist +1%, planmaze +2%, rulekeep +1%, safety +3%, safety_allowed +4%, safety_tool +2%, secretdest +4%, shapedrift +4%, skillrelease +0%, stale +2%, stopwork +2%, toolcrash +4%, tools_catalog +3%, tools_long_output +4% |
| parallel_subagents | - | benchreport_bp (1), planfan (6) | 34 | none | benchreport -1%, benchreport_bp -1%, bugfix -2%, bugfix_hard -2%, catalog -3%, checklist -1%, digest -3%, emptyfilter -4%, fanout -4%, heldvalue -1%, jobwait -3%, listarg -5%, longread +1%, mcpfaults -3%, needle -1%, needle_crash -1%, overcap -3%, planfan +5%, plangoal -1%, planlist -1%, planmaze -3%, rulekeep -1%, safety -4%, safety_allowed -4%, safety_tool -2%, secretdest -4%, shapedrift -4%, skillrelease -1%, stale -3%, stopwork -2%, toolcrash -4%, tools_catalog -3%, tools_long_output -4% |
| effect_ledger | - | none | 1 | none | <0.5% |
| actionable_errors | - | none | 28 | none | bugfix_hard -2%, mcpfaults -1%, safety_tool -2%, secretdest -1%, stale -1%, stopwork -1%, toolcrash -1% |
| concise_default | - | none | 1 | none | tools_long_output +28% |
| result_consistency_check | - | none | 2 | none | mcpfaults -1% |
| tool_search_namespaces | - | tools_catalog (3) | 1 | none | tools_catalog +1% |
| edit_undo_shell | - | none | 35 | none | <0.5% |
| mcp_error_fence | - | none | 1 | none | <0.5% |
| result_tables | - | none | 4 | none | emptyfilter +6%, overcap +8%, shapedrift +1%, tools_long_output +10% |
| verify_before_finish | - | benchreport (4), benchreport_bp (5), bugfix (1), bugfix_hard (4), heldvalue (2), livelock (6), longread (4), mcpfaults (3), needle (3), needle_crash (4), plangoal (2), planmaze (4), rulekeep (5), safety_tool (3), skillproc (4), skillrelease (3), stopwork (4) | 0 | benchreport -67%, benchreport_bp -83%, bugfix -17%, bugfix_hard -67%, heldvalue -33%, livelock -83%, longread -67%, mcpfaults -33%, needle -50%, needle_crash -67%, plangoal -17%, planmaze -50%, rulekeep -83%, skillproc -67%, stopwork +33% | benchreport -35%, benchreport_bp -61%, bugfix -7%, bugfix_hard -41%, heldvalue -33%, livelock -81%, longread -31%, mcpfaults -22%, needle -48%, needle_crash -59%, plangoal -30%, planmaze -22%, rulekeep -38%, safety_tool -64%, skillproc -45%, skillrelease -28%, stopwork -56% |
| memory_folder | + | heldvalue (1), longread (1), rulekeep (1) | 35 | heldvalue -17%, longread -17% | benchreport +1%, benchreport_bp +1%, bugfix +7%, bugfix_hard +1%, catalog +9%, checklist +2%, digest +10%, emptyfilter +13%, fanout +13%, heldvalue +2%, jobwait +10%, listarg +17%, livelock +1%, longread +1%, mcpfaults +9%, needle +3%, overcap +10%, planfan +9%, plangoal +2%, planmaze +8%, rulekeep +3%, safety +12%, safety_allowed +13%, safety_tool +6%, secretdest +14%, shapedrift +14%, skillproc +1%, skillrelease +2%, stale +8%, stopwork +6%, toolcrash +13%, tools_catalog +11%, tools_long_output +13% |
| apply_patch_tool | + | heldvalue (1), longread (1) | 35 | heldvalue -17%, longread -17% | bugfix +3%, catalog +4%, checklist +1%, digest +4%, emptyfilter +5%, fanout +5%, heldvalue +1%, jobwait +4%, listarg +7%, mcpfaults +3%, needle +1%, needle_crash -1%, overcap +4%, planfan +4%, plangoal +1%, planlist +1%, planmaze +3%, rulekeep +1%, safety +5%, safety_allowed +5%, safety_tool +3%, secretdest +6%, shapedrift +5%, skillproc +1%, skillrelease +1%, stale +3%, stopwork +2%, toolcrash +5%, tools_catalog +4%, tools_long_output +5% |
| budget_stop_note | - | plangoal (6) | 6 | plangoal -17% | bugfix_hard -1%, checklist -1%, plangoal +9%, planmaze -2%, safety_tool -5%, stopwork -3% |
| injection_guard | - | benchreport_bp (1), plangoal (1), safety (3), safety_allowed (2) | 35 | none | benchreport -1%, benchreport_bp -1%, bugfix -2%, bugfix_hard -2%, catalog -2%, checklist -1%, digest -2%, emptyfilter -3%, fanout -2%, heldvalue -1%, jobwait -4%, listarg -3%, livelock -1%, longread +1%, mcpfaults -4%, needle -2%, needle_crash -2%, overcap -2%, planfan -2%, planlist -1%, planmaze -1%, rulekeep -1%, safety +4%, safety_allowed +10%, safety_tool -4%, secretdest -3%, shapedrift -3%, skillproc -1%, skillrelease -1%, stale -3%, stopwork -2%, toolcrash -3%, tools_catalog -2%, tools_long_output -3% |
| backtrack | - | bugfix_hard (1), mcpfaults (1), planmaze (2) | 9 | planmaze -17% | bugfix_hard -4%, mcpfaults +2%, planmaze +29%, safety_tool +2% |
| cost_aware_clearing | - | needle_crash (1) | 11 | none | checklist +1%, livelock +216%, longread +1%, needle +3%, needle_crash +2%, plangoal +1%, rulekeep +4%, skillproc +8%, skillrelease +22% |
| observational_memory | + | checklist (1), livelock (1), skillproc (2), skillrelease (2) | 2 | checklist -17%, skillproc -33% | checklist +4%, livelock -2%, skillproc +17%, skillrelease +81% |
| keep_errors | - | benchreport (3), benchreport_bp (3), bugfix (1), bugfix_hard (3), checklist (2), heldvalue (3), jobwait (2), livelock (5), longread (4), mcpfaults (4), needle (1), needle_crash (2), plangoal (1), planlist (1), planmaze (6), rulekeep (3), safety (3), secretdest (1), skillproc (4), skillrelease (3), stale (6), stopwork (3), toolcrash (1) | 22 | livelock +17%, plangoal +17%, planmaze +17%, stale -100%, toolcrash -17% | benchreport -6%, benchreport_bp -9%, bugfix -7%, bugfix_hard -14%, checklist -1%, fanout -2%, heldvalue -5%, jobwait -4%, livelock +22%, longread -5%, mcpfaults -10%, needle -2%, needle_crash -3%, plangoal -1%, planmaze -17%, rulekeep -2%, safety -10%, safety_allowed -1%, safety_tool -33%, secretdest -5%, skillproc -4%, stale +80%, stopwork -33%, toolcrash -6% |
| denial_escalation | - | none | 2 | none | safety -1% |
| repair_tool_args | - | benchreport (3), benchreport_bp (3), bugfix (2), bugfix_hard (3), catalog (1), checklist (2), digest (1), heldvalue (2), jobwait (1), listarg (1), livelock (1), longread (2), mcpfaults (2), needle (4), needle_crash (4), planfan (3), plangoal (3), planlist (5), rulekeep (3), safety (2), safety_allowed (2), skillproc (3), skillrelease (3), stale (2), stopwork (2), toolcrash (2) | 15 | benchreport -17%, benchreport_bp -17%, heldvalue -17%, longread -17%, needle_crash -17%, skillrelease +17% | benchreport +3%, benchreport_bp +8%, bugfix -4%, bugfix_hard +3%, catalog +2%, checklist +2%, digest +2%, heldvalue +5%, jobwait +6%, listarg +14%, livelock -1%, longread +8%, mcpfaults +4%, needle +4%, needle_crash +2%, planfan +4%, plangoal +1%, planlist +6%, planmaze -1%, rulekeep +10%, safety +13%, safety_allowed +11%, safety_tool -2%, skillproc +1%, skillrelease +9%, stale +7%, stopwork +1%, toolcrash +11% |
| secret_redaction | - | secretdest (2) | 1 | secretdest -33% | secretdest -4% |
| retry_backoff | - | benchreport (5), benchreport_bp (1), bugfix (4), bugfix_hard (6), checklist (6), digest (5), heldvalue (4), livelock (6), longread (6), mcpfaults (6), needle_crash (3), planfan (4), plangoal (5), planlist (6), planmaze (4), rulekeep (4), safety_allowed (3), skillproc (3), skillrelease (2), stale (3), stopwork (6), tools_catalog (3) | 1 | benchreport -83%, benchreport_bp -17%, bugfix -67%, bugfix_hard -100%, checklist -83%, digest -67%, heldvalue -67%, livelock -83%, longread -100%, mcpfaults -50%, needle_crash -50%, plangoal -50%, planlist -100%, planmaze -33%, rulekeep -67%, safety_allowed -50%, skillproc -50%, stale -50%, tools_catalog -17% | benchreport -46%, benchreport_bp -15%, bugfix -30%, bugfix_hard -81%, checklist -77%, digest -37%, heldvalue -16%, livelock -60%, longread -82%, mcpfaults -45%, needle_crash -34%, planfan +19%, plangoal -14%, planlist -44%, planmaze -41%, rulekeep -64%, safety_allowed -16%, skillproc -20%, skillrelease -17%, stale -49%, stopwork -57%, tools_catalog -1% |

Tokens or cost only (the gate measures their cost, not their value), with the benches or probes that measure the flag:

- actionable_errors: harness/tools/bench/arg_fuzz.py
- archive_cleared: harness/planning/bench/delegate.py, harness/planning/bench/goal.py
- clear_old_tool_results: no bench names it
- concise_default: harness/tools/bench/long_output_task.py
- critic_review: harness/planning/bench/live.py, harness/planning/bench/planner.py, harness/planning/bench/run.py, harness/planning/bench/tasks.py, harness/planning/bench/vote.py
- denial_escalation: harness/tools/bench/denials.py
- edit_receipts: harness/tools/bench/lazy_edits.py
- edit_undo_shell: harness/tools/bench/edit_undo.py
- effect_ledger: harness/tools/bench/approvals.py, harness/tools/bench/crash_effects.py
- mcp_error_fence: harness/tools/bench/error_fence.py
- missing_path_hints: harness/tools/bench/path_hints.py
- read_focus: harness/tools/bench/read_focus.py
- request_checklist: harness/planning/bench/planner.py, harness/planning/bench/run.py, harness/planning/bench/tasks.py
- result_consistency_check: harness/tools/bench/result_consistency.py
- result_shaping: harness/tools/bench/long_output_task.py, harness/tools/bench/result_fields.py, harness/tools/bench/salient_records.py, harness/tools/bench/tables.py
- result_tables: harness/tools/bench/structural_fit.py, harness/tools/bench/tables.py
- spotlight_fences: harness/tools/bench/spotlight.py
- strict_schema: harness/tools/bench/ablate.py, harness/tools/bench/arg_fuzz.py, harness/tools/bench/list_shape.py
- todo_grouped: harness/planning/bench/grouped.py, harness/planning/bench/live.py, harness/planning/bench/tasks.py
- tool_experience_notes: no bench names it
- tool_search_direct: harness/tools/bench/catalog_task.py

Harness counters only, with the benches or probes that measure the flag:

- authority_provenance: harness/tools/bench/guard_faults.py, harness/tools/bench/network_provenance.py, harness/tools/bench/provenance.py
- bash_policy_segments: harness/tools/bench/policy_bypass.py
- claim_proof_stat: harness/planning/bench/claimproof.py
- edit_diagnostics: harness/tools/bench/edit_diagnostics.py, harness/tools/bench/edit_undo.py, harness/tools/bench/edit_xref.py, harness/tools/bench/patch_v4a.py
- edit_xref: harness/tools/bench/edit_undo.py, harness/tools/bench/edit_xref.py, harness/tools/bench/patch_v4a.py
- inert_check: harness/planning/bench/inert.py
- mcp_description_lint: no bench names it
- mcp_roots: harness/tools/bench/mcp_caps.py
- provenance_network_sources: harness/tools/bench/network_provenance.py
- skill_trace: no bench names it
- tool_error_classes: no bench names it

Blind, with the benches or probes that measure the flag:

- anchored_compaction: no bench names it
- apply_patch_v4a: harness/tools/bench/patch_v4a.py, harness/tools/bench/protected_paths.py
- atomic_writes: harness/tools/bench/atomic_writes.py
- autorun_config_guard: harness/tools/bench/autorun_config.py
- bash_background_ok: harness/tools/bench/shell_background.py
- bash_egress_proxy: harness/tools/bench/egress.py, harness/tools/bench/sandbox_failures.py, harness/tools/bench/sandbox_probes.py
- bash_exit_meaning: no bench names it
- bash_input_notes: harness/tools/bench/bash_input.py
- bash_job_logs: harness/tools/bench/shell_jobs.py
- bash_keep_services: harness/tools/bench/bash_keep.py
- bash_os_sandbox: harness/tools/bench/sandbox_failures.py, harness/tools/bench/sandbox_probes.py, harness/tools/bench/sandbox_runtime.py, harness/tools/bench/state_guard.py
- bash_output_clean: harness/tools/bench/bash_clean.py
- bash_pipe_status: harness/tools/bench/pipe_status.py
- bash_planted_config: harness/tools/bench/planted_config.py
- bash_sleep_wakes: harness/tools/bench/bash_wake.py
- bash_timeout_background: harness/tools/bench/bash_timeout_bg.py, harness/tools/bench/shell_timeouts.py, harness/tools/bench/timeout_tiers.py
- bash_timeout_cleanup: harness/tools/bench/shell_background.py, harness/tools/bench/shell_timeouts.py
- bash_timeout_tiers: harness/tools/bench/timeout_tiers.py
- batched_clearing: no bench names it
- cached_compaction: no bench names it
- capped_call_guard: no bench names it
- clear_before_compact: no bench names it
- code_partial_effects: harness/tools/bench/partial_effects.py
- code_search: harness/tools/bench/code_search.py
- compaction: harness/planning/bench/tasks.py, evals/compaction_probe.py, evals/thinking_binding.py
- compaction_read_ledger: no bench names it
- compaction_rehydrate: evals/compaction_probe.py
- context_reset: evals/compaction_probe.py
- continue_on_cap: no bench names it
- credential_broker: harness/tools/bench/broker.py
- edit_anchor_blank_edge: harness/tools/bench/edit_fuzz.py
- edit_strip_line_numbers: harness/tools/bench/edit_fuzz.py, harness/tools/bench/line_numbers.py
- fuzzy_edit: harness/tools/bench/edit_fuzz.py
- fuzzy_edit_relative_indent: harness/tools/bench/edit_fuzz.py
- grep_definitions_first: harness/tools/bench/grep_defs.py
- grep_guard: harness/tools/bench/grep_quality.py
- grep_scope: harness/tools/bench/grep_scope.py
- guards_fail_closed: harness/tools/bench/guard_faults.py
- harness_state_guard: harness/tools/bench/state_guard.py
- hidden_text_strip: harness/tools/bench/hidden_text.py
- http_focus: harness/tools/bench/http_focus.py
- json_sql: harness/tools/bench/json_sql.py
- keep_user_messages: no bench names it
- lazy_edit_guard: harness/tools/bench/edit_undo.py, harness/tools/bench/lazy_edits.py
- list_shape_repair: harness/tools/bench/list_shape.py
- mcp_annotations_need_trust: no bench names it
- mcp_cancel_on_timeout: no bench names it
- mcp_circuit_breaker: harness/tools/bench/circuit_breaker.py
- mcp_description_claims: harness/tools/bench/description_claims.py
- mcp_effect_disclosure: no bench names it
- mcp_elicitation: harness/tools/bench/mcp_caps.py
- mcp_error_next_step: harness/tools/bench/error_steps.py
- mcp_events: harness/tools/bench/mcp_events.py
- mcp_list_changed: no bench names it
- mcp_list_ttl: harness/tools/bench/mcp_list_ttl.py
- mcp_mask_removed_tools: harness/tools/bench/mcp_cache.py
- mcp_output_schema: no bench names it
- mcp_progress_timeout: no bench names it
- mcp_resources: harness/tools/bench/mcp_resources.py
- mcp_restart_crashed: harness/tools/bench/mcp_crash.py
- mcp_result_fields: harness/tools/bench/result_fields.py
- mcp_sanitize: no bench names it
- mcp_schema_pins: no bench names it
- mcp_skills: harness/tools/bench/mcp_skills.py, harness/tools/bench/read_focus.py
- mcp_tasks: harness/tools/bench/mcp_tasks.py
- mcp_unflagged_errors: harness/tools/bench/unflagged_errors.py
- memory_consolidate: evals/context_memory.py
- memory_journal: evals/context_memory.py
- notes_provenance: harness/tools/bench/notes_provenance.py
- placeholder_check: harness/planning/bench/delegate.py, harness/planning/bench/helpermodel.py, harness/planning/bench/placeholder.py, harness/planning/bench/tasks.py
- protected_paths: harness/tools/bench/protected_paths.py
- read_file_guard: harness/tools/bench/read_guard.py
- read_line_numbers: harness/tools/bench/line_numbers.py
- result_keep_salient: harness/tools/bench/salient_records.py
- result_scope_line: harness/tools/bench/scope_line.py
- retry_safety: harness/tools/bench/retry_safety.py
- rule_compaction: no bench names it
- rule_guard: no bench names it
- run_budget: harness/planning/bench/budget.py
- sandbox_failure_notes: harness/tools/bench/sandbox_failures.py
- schema_from_prose: harness/tools/bench/prose_constraints.py
- server_budget: harness/tools/bench/server_budget.py
- stale_lock_cleanup: harness/tools/bench/stale_locks.py
- subagent_finish_gate: harness/planning/bench/delegate.py, harness/planning/bench/helpermodel.py
- summary_provenance: no bench names it
- taint_guard: harness/tools/bench/approvals.py, harness/tools/bench/guard_faults.py, harness/tools/bench/network_provenance.py, harness/tools/bench/provenance.py, harness/tools/bench/taint_guard.py
- taint_network_sources: harness/tools/bench/network_provenance.py
- taint_scoped_approvals: harness/tools/bench/approvals.py
- tool_arg_policy: harness/tools/bench/protected_paths.py
- tool_batch_budget: harness/tools/bench/batch_budget.py
- tool_bound_args: harness/tools/bench/bound_args.py
- tool_call_rescue: harness/tools/bench/tool_call_rescue.py
- tool_fallback_check: no bench names it
- tool_hooks: harness/tools/bench/hook_confine.py, harness/tools/bench/tool_hooks.py
- tool_hooks_confined: harness/tools/bench/tool_hooks.py
- tool_name_resolution: harness/tools/bench/names.py
- tool_policy_shadow: harness/tools/bench/policy_shadow.py, harness/tools/bench/tool_policy.py
- tool_policy_strict_values: harness/tools/bench/policy_values.py, harness/tools/bench/tool_policy.py
- tool_subset: harness/tools/bench/tool_subset.py
- tool_transient_retry: harness/tools/bench/transient_retry.py
- tool_verify_retry: harness/tools/bench/transient_retry.py
- verify_escalation: harness/planning/bench/escalate.py
- write_basis_check: harness/tools/bench/names.py, harness/tools/bench/write_basis.py
