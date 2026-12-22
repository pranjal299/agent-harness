"""finish_disclosure: the harness adds what it knows is open or unverified to the final summary (round 32).

FIDA-Bench (arXiv 2612.21511): 42-71% of agents' final messages leave out deviations (work left
undone, files touched beyond the ask, stand-ins). Asking the model to disclose them relies on the
same model that left them out. Here the harness writes the disclosure itself, from what it
recorded during the run, so it doesn't depend on the model's account:

- to-do items still open
- items the request listed that have no evidence on disk (request_checklist's check)
- the task's check already passed before any change (inert_check)
- files edited after the last check the agent ran (claim_proof_stat), unless the harness ran the
  task's own check at finish
- optionally (failed_calls=true), tool calls that failed and were never followed by a success of the
  same tool on the same target: off by default, since a failed read of a wrong path is often harmless

The lines go after the model's summary, under "[harness] Not done or not verified:", and into
stats["disclosures"]. Top-level finished runs only. Nothing is added when there is nothing to
say, so a clean run's summary is unchanged.

Parameters (HarnessConfig.extra):
    finish_disclosure.failed_calls   default False; list unresolved failed calls
    finish_disclosure.max_lines      default 8
"""
from __future__ import annotations

from harness.config import register_flag
from harness.middleware import Middleware, register

DISCLOSE = register_flag("finish_disclosure",
                         "Harness-written list of open or unverified work appended to the final summary",
                         area="planning", default=False)

HEAD = "[harness] Not done or not verified:"
WRITE_TOOLS = frozenset({"write_file", "edit_file", "multi_edit", "apply_patch", "create_file"})
QUIET_TOOLS = frozenset({"finish", "todo_write", "note", "read_notes"})


def _target(call) -> str:
    a = call.args if isinstance(call.args, dict) else {}
    for k in ("path", "file", "url", "mode", "id", "name", "query"):
        if a.get(k):
            return f"{k}={str(a[k])[:60]}"
    return ""


def unresolved_failures(agent) -> list[str]:
    """Failed calls with no later success of the same tool on the same target."""
    calls = {c.id: c for m in agent.messages for c in m.tool_calls}
    last: dict[tuple[str, str], tuple[bool, str]] = {}
    for m in agent.messages:
        if m.role != "tool":
            continue
        c = calls.get(m.tool_call_id)
        if c is None or c.name in QUIET_TOOLS:
            continue
        first = next((ln for ln in m.content.splitlines() if ln.strip()), "")[:100]
        last[(c.name, _target(c))] = (bool(m.meta.get("error")), first)
    return [f"{name}({tgt}) failed: {first}" for (name, tgt), (err, first) in last.items() if err]


def disclosures(agent) -> list[str]:
    ex = agent.config.extra
    out: list[str] = []
    open_items = [t for t in agent.ctx.todos if t.get("status") != "done"]
    if open_items:
        out.append(f"{len(open_items)} to-do item(s) still open: " + "; ".join(str(t.get('content'))[:60] for t in open_items[:4]))
    try:
        from harness.planning.critic import touched_paths
        from harness.planning.request_checklist import assess, criteria_from
        crit = criteria_from(agent.task_prompt or "")
        if len(crit) >= 2:
            unmet, _ = assess(crit, touched_paths(agent), agent.workspace)
            if unmet:
                out.append(f"{len(unmet)} of {len(crit)} items in the request have no evidence on disk: "
                           + "; ".join(u.split(' [now:')[0][:60] for u in unmet[:4]))
    except Exception:
        pass  # the request check is best effort here
    if agent.stats.get("verifier_passed_at_start"):
        out.append("The task's check already passed before any change, so its passing doesn't show the work is done.")
    # "never checked" is left out: most tasks have no test to run, so it would be on nearly every run
    task_checked = agent.verifier is not None and agent.config.verify_before_finish  # passed, or no finish
    if agent.stats.get("claim_unchecked") and not agent.stats.get("claim_no_check_ever") and not task_checked:
        out.append("Files were changed after the last test or check run.")
    if ex.get("finish_disclosure.failed_calls", False):
        fails = unresolved_failures(agent)
        if fails:
            out.append(f"{len(fails)} failed call(s) not retried successfully: " + "; ".join(fails[:3]))
    return out[:int(ex.get("finish_disclosure.max_lines", 8))]


@register(DISCLOSE)
class FinishDisclosure(Middleware):
    def on_end(self, agent, result):
        if agent.depth > 0 or not result.finished:
            return
        lines = disclosures(agent)
        result.stats["disclosures"] = lines
        agent.stats["disclosures"] = lines
        if lines:
            result.summary = (result.summary or "").rstrip() + "\n\n" + HEAD + "\n" + "\n".join(f"- {x}" for x in lines)
