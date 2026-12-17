"""Task families and named configs used by the ablation suite."""
from __future__ import annotations

from harness.config import FLAGS, HarnessConfig
from evals.tasks.bugfix import BugfixTask
from evals.tasks.longread import LongReadTask
from evals.tasks.needle import NeedleCrashTask, NeedleTask

FAMILIES = {
    "bugfix": BugfixTask,
    "needle": NeedleTask,
    "needle_crash": NeedleCrashTask,
    "longread": LongReadTask,
}


def config_by_name(name: str) -> HarnessConfig:
    if name == "full":
        return HarnessConfig.full()
    if name == "minimal":
        return HarnessConfig.minimal()
    if name.startswith("-"):
        return HarnessConfig.full().without(name[1:])
    if name.startswith("+"):
        return HarnessConfig.minimal().with_(name[1:])
    raise KeyError(name)
