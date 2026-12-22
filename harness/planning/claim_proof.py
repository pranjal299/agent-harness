"""claim_proof_stat: did the agent run a check after its last edit before it claimed done? (round 30)

Claim-proof gap (Soei, Intel, arXiv 2610.39468): completion was claimed with no check after the
last edit in 23% of edit episodes. This counts that gap in run stats, so it can be tracked per
family and per preset, beside verify_before_finish (which runs the task's own check for the agent
and so hides the gap in success numbers).

An edit is a successful call of a file-writing tool. A check is a bash command (passing or not) that runs
tests, a type checker or a linter (`claim_proof.check_pattern`), or a call of a tool named in
`claim_proof.check_tools`. Stats on a finish, top-level run only:
    claim_edits          1 if the run edited anything
    claim_unchecked      1 if it then finished with no check after its last edit
    claim_no_check_ever  1 if it edited and never ran a check at all
Edits made through bash are not seen (a shell redirect is not tracked).

With `claim_proof.action=nudge` an unchecked finish is also sent back once, asking for a check, but
only when the harness has no task check of its own to run (verify_before_finish without a
verifier), since otherwise the harness checks anyway.

Default on: it only records stats.
"""
from __future__ import annotations

import re

from harness.config import register_flag
from harness.middleware import Middleware, register

CLAIM = register_flag("claim_proof_stat", "Record finishes claimed with no check run after the last edit",
                      area="planning", default=True)

EDIT_TOOLS = frozenset({"write_file", "edit_file", "multi_edit", "apply_patch", "create_file"})
CHECK_RE = (r"\b(pytest|unittest|nose2|tox|nox|npm (run )?test|yarn test|pnpm test|go test|cargo (test|check)|"
            r"make (test|check)|mvn test|gradle test|dotnet test|ruby -Itest|rspec|mypy|pyright|tsc|ruff|eslint|"
            r"flake8|pylint|py_compile)\b")
NUDGE = ("[harness] You changed files after your last check (or never ran one). Run the tests or another "
         "check on the final version, then call finish again.")


@register(CLAIM)
class ClaimProof(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        ex = agent.config.extra
        self.check_re = re.compile(ex.get("claim_proof.check_pattern", CHECK_RE), re.I)
        self.check_tools = set(ex.get("claim_proof.check_tools", ("run_tests",)))
        self.edited = False
        self.checked_since_edit = False
        self.checked_ever = False
        self.nudged = False

    def after_tool(self, agent, call, out, is_error):
        if call.name in EDIT_TOOLS:
            if not is_error:
                self.edited, self.checked_since_edit = True, False
        elif call.name in self.check_tools or (
                call.name == "bash" and isinstance(call.args, dict) and self.check_re.search(str(call.args.get("command", "")))):
            self.checked_since_edit = self.checked_ever = True  # a failing check is still a check
        return None

    def on_finish(self, agent, summary):
        if agent.depth > 0 or not self.edited:
            return None
        agent.stats["claim_edits"] = 1
        unchecked = not self.checked_since_edit
        agent.stats["claim_unchecked"] = int(unchecked)
        agent.stats["claim_no_check_ever"] = int(not self.checked_ever)
        has_task_check = agent.verifier is not None and agent.config.verify_before_finish
        if (unchecked and not has_task_check and not self.nudged
                and agent.config.extra.get("claim_proof.action", "stat") == "nudge"):
            self.nudged = True
            agent.stats["claim_nudges"] = 1
            return (False, NUDGE)
        return None

    def state(self):
        return {"edited": self.edited, "since": self.checked_since_edit, "ever": self.checked_ever, "nudged": self.nudged}

    def load_state(self, data):
        self.edited = bool(data.get("edited"))
        self.checked_since_edit = bool(data.get("since"))
        self.checked_ever = bool(data.get("ever"))
        self.nudged = bool(data.get("nudged"))
