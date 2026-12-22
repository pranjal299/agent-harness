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
- (round 109) an approver that does not answer within `guards_fail_closed.approver_timeout_s` seconds
  (default 300; 0 turns the limit off) is a no: the call is refused and the run goes on, stats
  approver_timeouts. The approver keeps running in a background thread, since Python cannot stop it; while
  that thread is still out, later asks to the same approver are refused at once (stats approver_busy) instead
  of piling up more waiting threads. A late answer is ignored.
Bench: harness/tools/bench/guard_faults.py.
"""
from __future__ import annotations

import threading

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


TIMED_OUT = "no answer in time"  # not a yes under approved(), with or without the flag
_PENDING: dict[int, threading.Thread] = {}  # approver id -> the thread still waiting on it
_LOCK = threading.Lock()


def ask(agent, approver, *args):
    """Call an approver with a time limit (flag on). Returns its answer, or TIMED_OUT; exceptions pass through."""
    cfg = agent.config
    limit = float(cfg.extra.get("guards_fail_closed.approver_timeout_s", 300) or 0)
    if not cfg.on(FLAG) or limit <= 0:
        return approver(*args)
    key = id(approver)
    with _LOCK:
        t = _PENDING.get(key)
        if t is not None and t.is_alive():
            agent.stats["approver_busy"] = agent.stats.get("approver_busy", 0) + 1
            return TIMED_OUT
        _PENDING.pop(key, None)
    box: dict = {}

    def target():
        try:
            box["answer"] = approver(*args)
        except BaseException as e:  # noqa: BLE001 - handed back to the caller's thread
            box["error"] = e

    t = threading.Thread(target=target, name="harness-approver", daemon=True)
    t.start()
    t.join(limit)
    if t.is_alive():
        with _LOCK:
            _PENDING[key] = t
        agent.stats["approver_timeouts"] = agent.stats.get("approver_timeouts", 0) + 1
        return TIMED_OUT
    if "error" in box:
        raise box["error"]
    return box.get("answer")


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
