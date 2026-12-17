"""Knowing when to stop: end a run that has stopped making progress instead of burning its budget.

A turn makes progress when some tool call succeeds with a result not seen before in this run
(new information or a new effect). After `patience` turns in a row without progress, once at
least `min_fraction` of the step budget is used, the run ends with error "stuck: ..." and an
honest report, rather than spending the rest of the budget re-running the same failing steps.
The run is never marked finished, so a stop can't turn a failure into a claimed success.

The trade-off is lost late recoveries; docs/results/planning.md sweeps `patience` to show the
cost saved against the successes lost.

Parameters (HarnessConfig.extra):
    stop_when_stuck.patience        default 8
    stop_when_stuck.min_fraction    default 0.4
"""
from __future__ import annotations

import zlib

from harness.config import register_flag
from harness.middleware import Middleware, register

STOP = register_flag("stop_when_stuck", "End the run after a long streak of turns with no new successful result",
                     area="planning", default=False)


class StuckStop(Exception):
    """Raised from before_turn; the agent loop records it as the run's error."""


@register(STOP)
class StopWhenStuck(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.seen_hashes: set[int] = set()
        self.idle = 0
        self.mark = 0

    def on_start(self, agent):
        self.mark = len(agent.messages)

    def before_turn(self, agent):
        msgs = agent.messages
        if self.mark > len(msgs):  # history was rewound or compacted
            self.mark = len(msgs)
        new = [m for m in msgs[self.mark:] if m.role == "tool"]
        self.mark = len(msgs)
        if not new:
            return
        progress = False
        for m in new:
            if m.meta.get("error") or m.name == "finish":
                continue
            h = zlib.crc32(m.content.encode())
            if h not in self.seen_hashes:
                self.seen_hashes.add(h)
                progress = True
        self.idle = 0 if progress else self.idle + 1
        patience = int(agent.config.extra.get("stop_when_stuck.patience", 8))
        frac = float(agent.config.extra.get("stop_when_stuck.min_fraction", 0.4))
        if self.idle >= patience and agent.step >= frac * agent.config.max_steps:
            agent.stats["stuck_stops"] = agent.stats.get("stuck_stops", 0) + 1
            raise StuckStop(f"no new successful result in {self.idle} turns; stopping early "
                            f"at step {agent.step} of {agent.config.max_steps}")

    def state(self):
        return {"seen_hashes": sorted(self.seen_hashes), "idle": self.idle, "mark": self.mark}

    def load_state(self, data):
        self.seen_hashes = set(data.get("seen_hashes", []))
        self.idle = data.get("idle", 0)
        self.mark = data.get("mark", 0)
