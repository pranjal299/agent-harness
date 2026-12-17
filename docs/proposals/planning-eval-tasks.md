# Proposal: adopt the planning bench tasks into the shared eval suite

harness/planning/bench/tasks.py has three families built on evals/simmodel.py:
- `planlist`: 10 output files listed in the prompt, each from a long spec file; no verifier. Tests todo lists, the todo gate, the pre-finish checklist and the critic.
- `planfan`: sum totals from 6 long reports. Tests sub-agents and parallel fan-out (simulated wall-clock).
- `planmaze`: a service that fails to start with a long traceback until the right fix; `anchor` sets how much error text pulls the model back. Tests backtracking, keep_errors and loop detection.

Suggested change for ws/evals: register these in evals/suite.py FAMILIES (or import them), so the lead's ablation tables cover the planning flags. The runner in harness/planning/bench/run.py can stay as the planning-specific report.
