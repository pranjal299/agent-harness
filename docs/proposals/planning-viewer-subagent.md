# Proposal: viewer sub-agent arm (ws/planning, Dec 22, intake 40)

Status: proposal; needs simulator support from ws/evals before it can be measured.

## Idea

SWE-Edit (arXiv 2604.26102): a viewer sub-agent reads files for the main agent and returns only
the spans that answer its question, and an editor sub-agent makes the edits, so the main agent
never holds raw files; both together cut cost and raised success. Our nearest pieces are
`subagents` (a free-form child task) and `parallel_locate` (regex spans, no model call).

## What ws/planning would build (once it can be measured)

- Flag `viewer_subagent` (off), area planning. Tool `view(path, question)`: runs a read-only child
  (read_file, grep, list_dir only; no writes) with a fixed brief: "Return the lines of <path> that
  answer <question>, each as `path:line: text`, at most `viewer_subagent.max_lines` (default 40)
  lines, nothing else." The child may be on `agent.child_model` (round 18 routing).
- The returned spans count as reads of those lines for the stale-edit check, as child reads do
  today (`run_child` merges `read_state`), so the main agent can edit without opening the file.
- Option `viewer_subagent.only=true` removes read_file from the main agent's tools, the SWE-Edit
  setting; default keeps both.
- Arms: preset vs preset+viewer vs preset+viewer+only, on longread and bugfix_hard, weak/mid/strong,
  seeds 0-29 and 100-129, priced as in bench/helpermodel.py, and with a cheaper viewer model.

## Why it can't be measured yet

The main families' sim policies (evals/tasks/longread.py, bugfix.py) have no sub-agent branch:
only the planning bench tasks check `view.is_subagent`. Without one, a viewer child on those
families acts as the main agent would and never returns spans. Needed from ws/evals:

1. In longread and bugfix(_hard), a sub-agent branch for a brief that asks for the lines of one
   file answering a question: read the file (window by window, as now), then finish with the
   matching `path:line: text` lines. The child keeps the family's own context-rot model, so a
   viewer on a weak profile can miss the line, with the same probability the main agent would.
2. In the main branch, a policy that, when the `view` tool is present, asks it instead of calling
   read_file, and uses the returned line (for bugfix: edits the line it was given).

With those, the measurement is what the paper claims: the main context stays small (fewer rot
misses on long reads, cheaper turns), against the cost of the child's own reads and summary.

## Related arm (intake 48): localizer sub-agent

SHERLOC (arXiv 2606.24820): a read-only localizer hands the repair agent a structured diagnosis
(file, function, line, why). Same blocker as the viewer: bugfix_hard's sim policy needs a
sub-agent branch that, given "find the bug behind this failing test", returns the bug's path and
line (rot applies as for the main agent). With that, a `localize` arm is the viewer tool with a
fixed question, measured on bugfix_hard beside the viewer arms.
