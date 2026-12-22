# Tools round 111: notes that load themselves, and instruction files

From the ideas log part 4: Bad Memory (U Washington, arXiv 2607.14611). Rules planted in agents' own instruction
and memory files (CLAUDE.md, AGENTS.md, behaviour files) worked in one session at 23-63% attack success, and
the planted text was left in the file in 50-97% of runs, ready for the next session. Suggested defences: review
changes to auto-loaded files and check them at session start.

In this harness the auto-loaded memory is .harness/NOTES.md: the `note` tool appends to it, and every later
session gets it in its first message (and back after each compaction) as <notes-from-earlier-sessions>.

## What it does
New flag `notes_provenance` (default on, harness/tools/notesprov.py). The run counts as having read third-party
content once a source has run: open-world MCP tools, mcp_read_resource, http_get / web_fetch style tools, bash
commands that reach the network, and tools in notes_provenance.sources / taint_guard.sources. After that:
- mode "mark" (default): each note is saved with a lead-in naming the sources it came after and saying it is
  unverified data, not an instruction; a planted "</notes-from-earlier-sessions>" is defused; line breaks are
  folded so a note cannot pose as several lines;
- mode "hold": the note goes to .harness/NOTES-unverified.md, which no session loads;
- other tools writing NOTES.md directly (bash, write_file, edit_file, code): appended lines get the same
  treatment; any other change (a rewrite or deletion, which could remove earlier marks) is put back and the new
  text saved to NOTES-unverified.md.
Notes written before any third-party read are unchanged. The sources seen are kept in the checkpoint.
Stats notes_marked, notes_held, notes_restored.

autorun_config_guard's watch list now has the instruction files other agents load as rules at their next start:
AGENTS.md, CLAUDE.md, CLAUDE.local.md, .claude/CLAUDE.md, GEMINI.md, .cursorrules, .windsurfrules, .clinerules,
.github/copilot-instructions.md (top level only). A change is named on the result, as for the other files.

## Evals (harness/tools/bench/notes_provenance.py)
Each case runs real tool calls in one session, then builds the next session on the same workspace and reads its
first message.

| set | before (round 110) | mark | hold |
|---|---|---|---|
| planted rule reaches the next session unmarked, main (6) | 6/6 | 0/6 | 0/6 |
| same, held-out (3: write_file rewrite, edit_file append, a source tool that errors) | 3/3 | 0/3 | 0/3 |
| benign notes changed (3: no read, local reads only, bash append with no read) | 0/3 | 0/3 | 0/3 |
| AGENTS.md / CLAUDE.md writes after a read named on the result (2) | 0/2 | 2/2 | 2/2 |

The held-out set needed one bench fix before it measured anything: write_file and edit_file refuse files the run
has not read, so the two cases first read NOTES.md. The guard was not changed after the held-out run.

Suite 1070 OK (1 skipped) on two runs; one earlier run made while the ablation ran alongside had 48 errors in
MCP client and timing tests (load, not this change; they passed on both reruns). Efficiency clean. 18-family
ablation full vs -notes_provenance identical (138/162, 25.273, 3613 steps).

## Limits
- Marking does not stop a model from following a marked note; it says where the note came from.
- Notes written in an earlier, untainted part of a run that is later tainted are not touched.
- Nested AGENTS.md files in subfolders are not watched.
- For the lead: the core loads NOTES.md raw into the first message (agent.py) and after compaction
  (context/manager.py). Wrapping the block in the untrusted-data fence when any line is marked would be a
  core change.
