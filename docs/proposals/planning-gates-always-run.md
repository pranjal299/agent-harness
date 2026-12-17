# Proposal: let completion gates run even when verify_before_finish is off

Owner of the change: lead (harness/agent.py, tests/test_harness.py) and ws/tools (harness/tools/meta.py).

Today `meta.finish` and `Agent._handle_text_only` only call `agent.verify()` when `verify_before_finish` is on, so middleware `on_finish` hooks (todo_gate, completion_checklist, critic_review) silently stop working when that flag is ablated. That mixes two ablations into one.

Change on ws/planning (commit on this branch, 4 lines):
- `Agent.verify()`: run middleware `on_finish` hooks always; skip only the task verifier when the flag is off.
- `Agent._handle_text_only`: always call `self.verify(text)`.
- `meta.finish`: call `ctx.agent.verify` whenever an agent is attached.
- `tests/test_harness.py::test_checkpoint_resume`: build both configs with `.without("todo_gate")`, since that test finishes with an open todo on purpose.

Full test suite passes with the change.
