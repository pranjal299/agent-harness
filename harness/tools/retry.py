"""Harness-owned retry of temporary failures in external tools (flag tool_transient_retry, tools round 65).

"Retry, Repeat or Quit" (arXiv 2612.08648, ideas log) injected one "temporarily unavailable" failure into
96 tool tasks across 15 models: models retried only 22.4% of these outages and stopped in 65.9%; several
retried none. Its first recommendation: "Outages should be retried by the harness itself, since most models
will not retry them." A second log entry (arXiv 2609.35381) found that error advice naming the exact call
to make next works far better than "wait" (rate limits: 88% vs 6% recovery).

What this middleware does, for external tools only (MCP tools and the credential broker's http tools, which
carry `tool.external`, plus names in tool_transient_retry.tools):

  * A failure that reads as temporary (rate limit, 429/502/503/504, overloaded, "temporarily unavailable",
    connection reset/refused, DNS lookup failure) on a tool that is safe to send twice (read-only; or
    idempotent from a trusted server when mcp_annotations_need_trust is on) is sent again by the harness, up
    to `tool_transient_retry.max` times (default 2), waiting base*2^i seconds (default 1 s) or the
    "retry after N" the error gives, as long as the total wait stays under `tool_transient_retry.max_wait_s`
    (default 8 s). A success says, outside the fence, that it came after a retry.
  * A temporary failure on a tool that may change things is never resent: the error gets one line that names
    the call to repeat once the model has checked it did not take effect.
  * When retries run out, the error says how many were tried over how long and names the call to make later.

Verify before resending (flag tool_verify_retry, round 66; arXiv 2608.02645 in the ideas log: an error reply
does not mean the write failed, so check the state first). For a write tool listed in
`tool_verify_retry.checks`, e.g.

    {"tool": "shop__post", "check": "shop__read_log", "check_args": {}, "expect": "{line}", "resend": true}

a temporary failure, or a "may or may not have taken effect" error, runs the read-only check tool. If its result
contains `expect` (filled from the call's arguments) the call took effect and the model is told so, as a success
and not sent again. If not, and `resend` is true, the harness sends it once more and checks again on failure. If
the check itself fails, the round 65 note stands. Tools without a check are unchanged.

Round 70: eventually consistent services. A write that landed may not show in the check's read for a moment;
taking that read as "absent" resends a write that is already there. `settle_s` on a check (or the default
`tool_verify_retry.settle_s`), a number or a list of up to 5 waits, makes the harness wait and check again
before it calls the write absent (stats verify_rechecks, verify_settled). An MCP server's config entry can
carry its own pairs, with the server's own tool names:

    "shop": {"command": ..., "verify": [{"tool": "post", "check": "log", "expect": "{line}",
                                         "resend": true, "settle_s": [1, 2]}]}

mcp_config attaches each pair to its tool (`tool.verify_check`), which wins over the config list. A pair whose
check tool is missing or not read-only is dropped with a load warning; an untrusted server's read-only hints do
not count, so its pairs are dropped too.

Timeouts are not retried by default (a slow query tends to time out again at the same cost); set
`tool_transient_retry.timeouts` to include them. Messages that already say a call "may or may not have taken
effect" (round 62) are left alone. The broker's http tools return 429/5xx as ordinary results; their status
line counts as a failure here.
"""
from __future__ import annotations

import fnmatch
import json
import re
import threading

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

VERIFY = register_flag("tool_verify_retry", "When a write tool fails temporarily or its outcome is unknown, run the "
                       "read-only check configured for it; report that it took effect, or resend it once if the check "
                       "shows it did not (tool_verify_retry.checks)", area="tools")
FLAG = register_flag("tool_transient_retry", "The harness resends external tool calls that fail temporarily (rate "
                     "limit, 5xx, unavailable, connection reset) when the tool is safe to repeat, with backoff; "
                     "errors on tools that change things name the call to repeat instead", area="tools")

MARK = "[harness]"
TRANSIENT = re.compile(
    r"temporar(il)?y (unavailable|failure|error)|try again (later|shortly|in)|rate.?limit|too many requests"
    r"|\b(429|502|503|504)\b|service unavailable|bad gateway|gateway time-?out|overloaded|server is busy"
    r"|connection (reset|refused|aborted)|econnreset|econnrefused|etimedout|eai_again|broken pipe"
    r"|temporary failure in name resolution|name or service not known|network is unreachable|throttl", re.I)
TIMEOUT = re.compile(r"timed? ?out|deadline exceeded", re.I)
AMBIGUOUS = re.compile(r"may or may not have taken effect|whether it took effect is unknown", re.I)
RETRY_AFTER = re.compile(r"retry[ -]after[:\s]+(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|secs?|seconds?)?"
                         r"|(?:try again|wait) in (\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|secs?|seconds?)", re.I)
HTTP_STATUS = re.compile(r"\A\S+ \S+ -> (\d{3})\b")


def retry_after(text: str) -> float | None:
    m = RETRY_AFTER.search(text)
    if not m:
        return None
    num, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    v = float(num)
    return v / 1000 if unit and unit.lower().startswith("m") else v


def is_transient(text: str, timeouts: bool = False) -> bool:
    if AMBIGUOUS.search(text):
        return False
    head = text[:600]
    return bool(TRANSIENT.search(head) or (timeouts and TIMEOUT.search(head)))


def safe_to_repeat(tool, cfg) -> bool:
    if getattr(tool, "read_only", False):
        return True
    if getattr(tool, "idempotent", False):
        return bool(getattr(tool, "trusted_server", False)) or not (cfg is not None and cfg.on("mcp_annotations_need_trust"))
    return False


def _call_text(name: str, args: dict) -> str:
    s = json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
    return f"{name}({s if len(s) <= 120 else s[:117] + '...'})"


def _key(name: str, args) -> str:
    return name + "\x00" + json.dumps(args, sort_keys=True, default=str)


@register(FLAG)
class TransientRetry(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        ex = agent.config.extra
        self.max = int(ex.get("tool_transient_retry.max", 2))
        self.base = float(ex.get("tool_transient_retry.base_s", 1.0))
        self.max_wait = float(ex.get("tool_transient_retry.max_wait_s", 8.0))
        self.timeouts = bool(ex.get("tool_transient_retry.timeouts", False))
        self.extra_tools = set(ex.get("tool_transient_retry.tools", ()))
        self.unsafe_too = bool(ex.get("tool_transient_retry.unsafe_too", False))  # bench arm only: resend writes too
        self.verify_on = agent.config.on(VERIFY)
        self.checks = list(ex.get("tool_verify_retry.checks", ()))
        self.settle = ex.get("tool_verify_retry.settle_s", ())
        self.notes: dict[str, str] = {}
        self.lock = threading.Lock()

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)  # tools added later (an MCP server's list changed) get wrapped too
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_retry_owner", None) is self:
                continue
            if not (getattr(t, "external", False) or t.name in self.extra_tools):
                continue
            t._retry_owner = self
            t.fn = self._wrap(t, t.fn, agent)

    def _bump(self, key: str, n: int = 1) -> None:
        self.agent.stats[key] = self.agent.stats.get(key, 0) + n

    def _wrap(self, tool, orig, agent):
        def fn(ctx, args):
            return self._run(tool, orig, ctx, args, agent)
        return fn

    def _failure(self, out) -> str | None:
        """The text of a failure reported as an ordinary result (the broker's 429/5xx status line)."""
        m = HTTP_STATUS.match(out or "")
        if m and m.group(1) in ("429", "502", "503", "504"):
            return out
        return None

    def _run(self, tool, orig, ctx, args, agent):
        safe = safe_to_repeat(tool, agent.config) or self.unsafe_too
        waited, tries, resent = 0.0, 0, 0
        while True:
            err: ToolError | None = None
            try:
                out = orig(ctx, args)
                text = self._failure(out)
            except ToolError as e:
                err, out = e, None
                text = e.message
            check = self._check_for(tool) if not safe else None
            ambiguous = check is not None and text is not None and bool(AMBIGUOUS.search(text))
            if text is None or not (is_transient(text, self.timeouts) or ambiguous):
                if tries:
                    self._bump("transient_retry_recovered" if err is None else "transient_retry_other_error")
                    if err is None:
                        with self.lock:
                            self.notes[_key(tool.name, args)] = (
                                f"{MARK} {tool.name} failed temporarily and succeeded after {tries} "
                                f"retr{'y' if tries == 1 else 'ies'} by the harness ({waited:.0f} s waited).")
                if err is not None:
                    raise err
                return out
            self._bump("transient_failures")
            call = _call_text(tool.name, args)
            if check is not None:
                landed = self._verify(check, ctx, args, agent)
                if landed is False:  # eventually consistent services: look again before calling it absent
                    for w in self._settle(check):
                        agent.clock.sleep(w)
                        waited += w
                        self._bump("verify_rechecks")
                        landed = self._verify(check, ctx, args, agent)
                        if landed is not False:
                            if landed:
                                self._bump("verify_settled")
                            break
                if landed is True:
                    self._bump("verify_landed")
                    return (f"{MARK} {tool.name} reported a failure ({text.splitlines()[0][:120]}), but a check with "
                            f"{check['check']} shows it took effect, so it was not sent again.")
                if landed is False and check.get("resend") and resent < 1:
                    self._bump("verify_resent")
                    delay = retry_after(text) or self.base
                    if waited + delay <= self.max_wait:
                        agent.clock.sleep(delay)
                        waited += delay
                        resent += 1
                        tries += 1
                        continue
                if landed is False:
                    self._bump("verify_absent")
                    msg = (f"{MARK} A check with {check['check']} shows {tool.name} did not take effect. "
                           f"Call {call} again" + (" later." if resent else "."))
                    return self._give_back(err, out, msg)
            if not safe:
                self._bump("transient_not_resent")
                msg = (f"{MARK} This looks like a temporary failure. {tool.name} may change things, so the harness "
                       f"did not send it again. If it did not take effect, call {call} again"
                       + (f" after {retry_after(text):g} s." if retry_after(text) else "."))
                return self._give_back(err, out, msg)
            hint = retry_after(text)
            delay = hint if hint is not None else self.base * (2 ** tries)
            if tries >= self.max or waited + delay > self.max_wait:
                self._bump("transient_retry_exhausted")
                if tries:
                    msg = (f"{MARK} The harness sent it {tries + 1} times over {waited:.0f} s and it is still failing. "
                           f"Call {call} again later, or get the information another way.")
                else:
                    msg = (f"{MARK} The service asks for a {delay:g} s wait, longer than the harness waits for you. "
                           f"Do other work first, then call {call} again.")
                return self._give_back(err, out, msg)
            agent.clock.sleep(delay)
            waited += delay
            tries += 1
            self._bump("transient_retries")

    def _settle(self, check: dict) -> list[float]:
        raw = check.get("settle_s", self.settle)
        raw = [raw] if isinstance(raw, (int, float)) else (raw or [])
        try:
            return [max(0.0, float(w)) for w in raw][:5]
        except (TypeError, ValueError):
            return []

    def _check_for(self, tool) -> dict | None:
        if not self.verify_on:
            return None
        own = getattr(tool, "verify_check", None)  # from the MCP server's config entry (round 70)
        if isinstance(own, dict) and own.get("check"):
            return own
        name = tool.name
        for c in self.checks:
            if isinstance(c, dict) and c.get("check") and fnmatch.fnmatchcase(name, str(c.get("tool", ""))):
                return c
        return None

    def _verify(self, check: dict, ctx, args: dict, agent) -> bool | None:
        """True: the effect is there; False: it is not; None: the check could not tell."""
        tool = agent.registry.get(check["check"])
        if tool is None or not getattr(tool, "read_only", False):
            return None  # a check must not change anything itself
        try:
            expect = str(check.get("expect", "")).format_map({k: v for k, v in args.items()})
        except (KeyError, IndexError, ValueError):
            return None
        if not expect:
            return None
        try:
            res = tool.fn(ctx, dict(check.get("check_args") or {}))
        except ToolError:
            return None
        if self._failure(res):
            return None
        self._bump("verify_checks")
        return expect in res

    @staticmethod
    def _give_back(err, out, msg):
        if err is not None:
            raise ToolError(err.message, ((err.hint + "\n") if err.hint else "") + msg)
        return out + "\n" + msg

    def after_tool(self, agent, call, out, is_error):
        name, args = call.name, call.args
        if name == "call_tool" and isinstance(args, dict):  # catalog tools run through call_tool
            name, args = args.get("name", name), args.get("arguments", args)
        with self.lock:
            note = self.notes.pop(_key(name, args), None)
        if note and not is_error:
            return (out or "") + "\n" + note
        return None
