"""Guards fail closed, call by call (`guards_fail_closed`, tools round 105).

The tool layer has several guards that decide before a tool runs: argument rules (tool_arg_policy), the taint
guard and its approver, authority provenance and its approver, MCP schema pins and their approver, MCP skill
approvals. Operator hooks already fail closed (round 76). The rest had two gaps:
- an approver's answer was read with bool(), so a callback that returns "no", "false", 0.0-as-text or a
  dict said yes: any non-empty value let the call through;
- a guard that raised an unexpected exception (a bug, a bad regex in a rule, a broken matcher) took the whole
  run down with it, since only ToolError, KeyError, TypeError and ValueError are caught around a tool call;
  KeyError, TypeError and ValueError from inside a guard came back to the model as if its call had failed.
The lead scheduled "a crash, timeout or bad output in any hook or guard denies the call" for this workstream
(intake 32).

With the flag on:
- only an approver answer that is exactly True (or the strings "yes", "allow", "approve", "approved") counts
  as yes; anything else, an exception included, is no, and the result says the approver gave no clear yes;
- an exception inside a guard's decision becomes a refusal of that one call ("the <guard> check failed
  (<error>), so this call was not run; this is a fault in the check, not in your call"), stats
  guard_failures; the run goes on, and the tool does not run.
The tool's own exceptions are untouched: only the guard's decision is wrapped.
Bench: harness/tools/bench/guard_faults.py.
"""
from __future__ import annotations

from ..config import register_flag
from .base import ToolError

FLAG = register_flag("guards_fail_closed", "Tool-layer guards fail closed per call: an approver counts as yes only "
                     "when it answers True (or yes/allow/approve), and an exception inside a guard's decision "
                     "refuses that call with a note instead of passing it through as a tool error or ending the "
                     "run", area="tools")

_YES = {"yes", "allow", "approve", "approved"}


def approved(cfg, answer) -> bool:
    if not cfg.on(FLAG):
        return bool(answer)
    if answer is True:
        return True
    return isinstance(answer, str) and answer.strip().lower() in _YES


def failed(agent, guard: str, name: str, e: BaseException) -> ToolError:
    agent.stats["guard_failures"] = agent.stats.get("guard_failures", 0) + 1
    return ToolError(f"{name} was not run: the {guard} check failed ({type(e).__name__}: {str(e)[:120]}), and a "
                     "check that fails refuses the call. This is a fault in the check, not in your call.",
                     "Finish without this call, or tell the user the check needs fixing.")


def run_check(agent, guard: str, name: str, check, *a, **kw):
    """Call `check`; a ToolError passes through, any other exception becomes a refusal when the flag is on."""
    if not agent.config.on(FLAG):
        return check(*a, **kw)
    try:
        return check(*a, **kw)
    except ToolError:
        raise
    except Exception as e:  # noqa: BLE001 - any fault in a guard refuses the call
        raise failed(agent, guard, name, e) from e
