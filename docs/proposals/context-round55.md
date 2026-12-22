# Context round 55: check-before-use for notes that name a file (lead round 42 candidate)

Candidate (GitHub Copilot memory, Jan 2026): store facts with a citation to the code, open the cited code before
using a fact, correct the fact if it contradicts.

## Already covered by held_value_check (round 38; on in the preset since lead round 25)
Each note is linked to the file its values came from and that file's digest. When the file changes and the agent
has not read it since, a tail note says so once and the note is marked wherever notes are shown (read_notes, the
rebuilt first message after compaction). Lead's held-out rerun: heldvalue 27 -> 114 of 120 solved, cost per
solved task $1.12 -> $0.28.

The one difference: Copilot re-opens the citation at every use; we only prompt a re-read when the file changed.
On an unchanged file a re-read returns the same facts at the cost of the read, so checking on change is the
cheaper form of the same check. Round 45 also removed an unannotated second copy of the notes from the rebuilt
first message, so the mark now shows everywhere notes do.

No new arm built. The remaining gap is a note whose source the harness cannot link (a value from a command's
output rather than a file); that needs a live run to show it matters.
