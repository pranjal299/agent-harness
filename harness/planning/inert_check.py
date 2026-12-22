"""inert_check: does the task's check tell a finished task from an untouched one? (round 28)

Idea from intake 36 (nomArmy via a Redreamality survey, Oct 2026): after the checks pass, revert
the change and run them again; if they still pass, they prove nothing about the change. Reverting
every change gives back the workspace the run started from, so this runs the task's check once
at the start of the run instead, before the agent touches anything. That also covers edits made
through the shell, which a revert built on the edit tools would miss.

If the check already passes at the start, a later pass is not evidence that the work was done.
The run is then recorded as unverified (stats: verifier_passed_at_start, unverified_finish), so a
report can tell "claimed done" from "verified done". With inert_check.action=refuse, the first
finish is also sent back once, asking the agent to check its work another way.

Passing at the start is expected for some tasks (a refactor that must keep the tests green, a
change whose tests the agent is asked to write), so the default only records it. Top-level run
only; costs one extra run of the check.

Parameters (HarnessConfig.extra):
    inert_check.action    default "note"; "refuse" sends the first finish back once
"""
from __future__ import annotations

from harness.config import register_flag
from harness.middleware import Middleware, register

INERT = register_flag("inert_check", "Run the task's check before any change; a pass then marks the run unverified",
                      area="planning", default=False)

REFUSE = ("[harness] The task's checks already passed before you changed anything, so their passing now "
          "doesn't show that the task is done. Check your work another way (for example, run or write a "
          "test that fails without your change), then call finish again.")


@register(INERT)
class InertCheck(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.baseline: bool | None = None
        self.refused = False

    def on_start(self, agent):
        if agent.depth > 0 or self.baseline is not None or agent.step > 0:
            return  # a resumed run's workspace is no longer the one it started from
        if agent.verifier is None or not agent.config.verify_before_finish:
            return
        try:
            ok, _ = agent.verifier()
        except Exception:  # a check that can't run at the start tells us nothing either way
            return
        self.baseline = bool(ok)
        agent.stats["inert_check_runs"] = agent.stats.get("inert_check_runs", 0) + 1
        agent.stats["verifier_passed_at_start"] = int(self.baseline)

    def on_finish(self, agent, summary):
        if not self.baseline:
            return None
        agent.stats["unverified_finish"] = 1
        if agent.config.extra.get("inert_check.action", "note") == "refuse" and not self.refused:
            self.refused = True
            return (False, REFUSE)
        return None

    def state(self):
        return {"baseline": self.baseline, "refused": self.refused}

    def load_state(self, data):
        self.baseline = data.get("baseline")
        self.refused = data.get("refused", False)
