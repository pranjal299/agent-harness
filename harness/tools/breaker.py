"""Circuit breaker per MCP server (tools round 73).

Idea (an OpenClaw incident write-up in the ideas log: a sustained 429 made the agent re-send the same message
500+ times; the fix was typed error handling plus a circuit breaker), and arXiv 2612.08648 (models re-issue
failing calls 0-70% of the time by family). Round 65's harness retry already resends a call that fails
temporarily, with backoff. During a long outage that is the wrong unit: every model call to a server that is
down still costs up to 3 sends and a few seconds of backoff, and the model, seeing "failed temporarily",
often tries the next call to the same server, and the next.

Here the harness counts, per MCP server, the model calls in a row that ended in a temporary failure after any
retry (rate limit, 5xx, unavailable, connection refused or reset, timeouts, the server process exiting). At
`mcp_circuit_breaker.failures` (default 3) the breaker opens: for `cooldown_s` (default 30 s on the agent's
clock) every call to any tool of that server is answered at once, without reaching it:

  "[harness] shop is not taking calls: its last 3 calls failed with temporary errors (503). The harness is
   holding calls to shop for 30 s more. Do the work that does not need shop first, then call it again; if
   the work cannot go on without it, finish and say what could not be done."

When the time is up, the next call goes through as a probe. If it works, the breaker closes; if it fails with
a temporary error, the breaker opens again for twice as long (capped at `max_cooldown_s`, default 300 s). An
error that is not temporary (bad arguments, not found, a sign-in error) shows the server is answering, so it
resets the count. A held call never reached the server, so holding a write is safe: nothing was sent.

The breaker wraps each MCP tool's fn outside the retry wrapper, so it counts model calls, not resends, and it
works inside run_code too. The status code in the note comes from the harness's own reading of the error, not
the server's words. Stats: breaker_opened, breaker_held, breaker_probes, breaker_closed. Flag
mcp_circuit_breaker (on by default; nothing changes until a server fails `failures` times in a row).
"""
from __future__ import annotations

import re
import threading
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged
from .retry import is_transient

FLAG = register_flag("mcp_circuit_breaker", "After an MCP server's calls fail temporarily 3 times in a row "
                     "(after retries), hold every call to that server for a cool-down (30 s, doubling to 300 s "
                     "while probes fail) and tell the model to do other work first "
                     "(mcp_circuit_breaker.failures/.cooldown_s/.max_cooldown_s)", area="tools")

GONE = re.compile(r"server (exited|closed|is not running|crashed)|connection (lost|closed)|broken pipe"
                  r"|transport error|timed? ?out", re.I)
STATUS = re.compile(r"\b(429|500|502|503|504)\b")
MARK = "is not taking calls"


class _State:
    __slots__ = ("fails", "open_until", "cooldown", "status", "probing")

    def __init__(self, cooldown: float) -> None:
        self.fails = 0
        self.open_until: float | None = None
        self.cooldown = cooldown
        self.status = ""
        self.probing = False


@register(FLAG)
class CircuitBreaker(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        ex = agent.config.extra
        self.threshold = max(1, int(ex.get("mcp_circuit_breaker.failures", 3)))
        self.base = float(ex.get("mcp_circuit_breaker.cooldown_s", 30.0))
        self.cap = max(self.base, float(ex.get("mcp_circuit_breaker.max_cooldown_s", 300.0)))
        self.states: dict[str, _State] = {}
        self.lock = threading.Lock()

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_breaker_owner", None) is self or getattr(t, "mcp_client", None) is None:
                continue
            t._breaker_owner = self
            t.fn = self._wrap(t, t.fn, agent)

    def _bump(self, key: str) -> None:
        self.agent.stats[key] = self.agent.stats.get(key, 0) + 1

    @staticmethod
    def temporary(text: str) -> bool:
        return is_transient(text, timeouts=True) or bool(GONE.search(text[:600]))

    def _wrap(self, tool, orig, agent):
        server = getattr(tool.mcp_client, "name", "") or tool.name.split("__")[0]

        def fn(ctx, args):
            now = agent.clock.now()
            with self.lock:
                st = self.states.setdefault(server, _State(self.base))
                if st.open_until is not None:
                    if now < st.open_until or st.probing:
                        self._bump("breaker_held")
                        left = max(1.0, st.open_until - now) if now < st.open_until else 1.0
                        code = f" ({st.status})" if st.status else ""
                        raise ToolError(
                            f"[harness] {server} {MARK}: its last {st.fails} calls failed with temporary errors"
                            f"{code}. The harness is holding calls to {server} for {left:.0f} s more, so "
                            f"{tool.name} was not sent.",
                            f"Do the work that does not need {server} first, then call it again; if the work cannot "
                            f"go on without it, finish and say what could not be done.")
                    st.probing = True
                    self._bump("breaker_probes")
            try:
                out = orig(ctx, args)
            except ToolError as e:
                self._record(server, self.temporary(e.message), e.message)
                raise
            except Exception as e:  # noqa: BLE001  a crashed transport counts as a temporary failure
                self._record(server, True, str(e))
                raise
            self._record(server, False, "")
            return out
        return fn

    def _record(self, server: str, temporary: bool, text: str) -> None:
        now = self.agent.clock.now()
        with self.lock:
            st = self.states.setdefault(server, _State(self.base))
            was_probe = st.probing
            st.probing = False
            if not temporary:
                if st.open_until is not None:
                    self._bump("breaker_closed")
                st.fails, st.open_until, st.cooldown, st.status = 0, None, self.base, ""
                return
            st.fails += 1
            m = STATUS.search(text)
            st.status = m.group(1) if m else ("timeout" if re.search(r"timed? ?out", text, re.I) else "")
            if was_probe:
                st.cooldown = min(self.cap, st.cooldown * 2)
                st.open_until = now + st.cooldown
                self._bump("breaker_opened")
            elif st.fails >= self.threshold:
                st.open_until = now + st.cooldown
                self._bump("breaker_opened")

    def state(self) -> dict[str, Any]:
        return {s: {"fails": v.fails, "cooldown": v.cooldown} for s, v in self.states.items()}

    def load_state(self, data: dict[str, Any]) -> None:
        for s, v in (data or {}).items():  # cool-down times are clock readings, so only the counts carry over
            st = self.states.setdefault(s, _State(self.base))
            st.fails = int(v.get("fails", 0))
            st.cooldown = float(v.get("cooldown", self.base))
