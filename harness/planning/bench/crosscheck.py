"""Cross-check planning defaults on main's bugfix family (40 seeds). Run: PYTHONPATH=. python3 -m harness.planning.bench.crosscheck"""
import sys
from harness.config import HarnessConfig
import harness.planning  # noqa
from evals.runner import run_episode
from evals.tasks.bugfix import BugfixTask
from harness.planning.bench import tasks as T
base=HarnessConfig.full()
variants={"full":base,"+backtrack":base.with_("backtrack"),"gate4":base.with_("todo_gate")}
variants["gate4"].extra["todo_gate.max_refusals"]=4
for fam in [BugfixTask, T.PlanFanoutTask]:
  for prof in ["weak","mid","strong"]:
    row=[]
    for name,cfg in variants.items():
      ok=sum(bool(run_episode(fam,s,cfg,prof)["success"]) for s in range(40))
      row.append(f"{name}={ok}/40")
    print(fam.__name__,prof," ".join(row))
