"""Keep a write whose outcome is unknown from being sent twice (flag retry_safety, tools round 118).

The effect ledger (round 7) refuses an exact repeat of a write that succeeded, and lets a write that failed be
retried. A failure is not always a "no": a timeout, a dropped connection or a 502/503/504 can come after the
server acted. The model then retries, and the invoice goes out twice. SafeRetry-Bench (arXiv 2612.22975, in the
ideas log) measured this over 7,920 runs: unsafe retries 13 to 27% on three of six model setups even with a
prompt rule, 0% with a scripted read-compare-retry policy; where a tool offered an optional idempotency key, 110 of
111 misuses were the model adding the key only on the retry, after the first send had gone without it.

Two parts, both on writes to outside services (the ledger's guarded tools):

* Request keys. When a write tool's schema has an optional key parameter (idempotency_key, idempotencyKey,
  client_token, clientToken, client_request_id, request_id, requestId, dedupe_key, dedup_key) and the model left
  it out, the harness fills it with a key made from the tool name and the other arguments. The first send carries
  it, so a retry with the same arguments carries the same key and the service can drop the duplicate. A key the
  model set is left alone.
* Hold after an unknown outcome. When a write fails with an error that leaves its outcome unknown (timed out,
  connection reset or closed, broken pipe, no response, 502/503/504) and the tool takes no request key, the next
  call with the same arguments is held once with a note: the first send may have gone through, so read the
  current state first. Any read-only call to the same service in between lifts the hold, and an identical call
  after the note goes through. Errors that say the request never left (connection refused, name resolution,
  "not sent", schema or permission errors) do not hold anything.

Stats: retry_safety_keyed, retry_safety_unknown, retry_safety_held.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged
from .ledger import guarded
from .search import namespace_of

FLAG = register_flag("retry_safety", "Fill an outside write's optional idempotency-key parameter with a key from its "
                     "arguments, so a retry carries the same key; after a write fails with an unknown outcome "
                     "(timeout, reset, 502/503/504), hold an identical retry once until the service's state is read",
                     area="tools")

KEY_PARAMS = ("idempotency_key", "idempotencyKey", "client_token", "clientToken", "client_request_id",
              "clientRequestId", "request_id", "requestId", "dedupe_key", "dedup_key", "dedupeKey")
_UNKNOWN = re.compile(r"timed? ?out|timeout|deadline exceeded|connection (?:was )?(?:reset|aborted|closed)|"
                      r"broken pipe|remote end closed|socket hang ?up|ECONNRESET|ETIMEDOUT|no response|"
                      r"\b50[234]\b|bad gateway|service unavailable|gateway time-?out|incomplete read|"
                      r"server disconnected|stream (?:was )?(?:closed|ended)", re.I)
_NOT_SENT = re.compile(r"connection refused|ECONNREFUSED|could not connect|failed to connect|name resolution|"
                       r"getaddrinfo|DNS|not sent|was not run|nothing was sent|initiali[sz]e|before (?:it was )?sent|"
                       r"invalid (?:argument|param)|validation|schema|permission denied|unauthori[sz]ed|forbidden|"
                       r"\b40[0-9]\b", re.I)


def key_param(tool) -> str | None:
    params = tool.schema.parameters or {}
    props = params.get("properties", {}) or {}
    req = set(params.get("required", []) or [])
    for k in KEY_PARAMS:
        if k in props and k not in req:
            return k
    return None


def request_key(name: str, args: dict[str, Any], skip: str | None) -> str:
    body = {k: v for k, v in args.items() if k != skip}
    return "agent-" + hashlib.sha256((name + "\0" + json.dumps(body, sort_keys=True, default=str)).encode()).hexdigest()[:24]


def unknown_outcome(message: str) -> bool:
    return bool(_UNKNOWN.search(message)) and not _NOT_SENT.search(message)


def _server(tool) -> str:
    c = getattr(tool, "mcp_client", None)
    return getattr(c, "name", None) or namespace_of(tool) or tool.name


@register(FLAG)
class RetrySafety(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.unknown: dict[str, tuple[str, int, str]] = {}  # call key -> (server, read count at failure, reason)
        self.held: set[str] = set()
        self.reads: dict[str, int] = {}  # server -> read-only calls so far

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def after_tool(self, agent, call, out, is_error):
        t = agent.registry.get(call.name)
        if t is not None and t.read_only and not is_error and (getattr(t, "external", False) or t.deferred
                                                                 or getattr(t, "mcp_client", None) is not None):
            s = _server(t)
            self.reads[s] = self.reads.get(s, 0) + 1
        return None

    def _bump(self, k: str) -> None:
        self.agent.stats[k] = self.agent.stats.get(k, 0) + 1

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_retrysafe_owner", None) is self or not guarded(t, agent.config):
                continue
            t._retrysafe_owner = self
            t.fn = self._wrap(t, t.fn)

    def _wrap(self, tool, orig):
        kp = key_param(tool)
        server = _server(tool)

        def fn(ctx, args):
            ck = request_key(tool.name, args, kp)
            if kp and kp not in args:
                args = {**args, kp: ck}
                self._bump("retry_safety_keyed")
            prev = self.unknown.get(ck)
            if prev and not kp and ck not in self.held and self.reads.get(server, 0) <= prev[1]:
                self.held.add(ck)
                self._bump("retry_safety_held")
                raise ToolError(
                    f"[harness] {tool.name} was not sent again. The last call with these exact arguments failed with "
                    f"\"{prev[2]}\", which does not show whether {server} acted on it, so it may already have gone "
                    "through.",
                    f"Read the current state from {server} (look the record up) and send it again only if it is not "
                    "there; an identical call after this note is sent.")
            try:
                out = orig(ctx, args)
            except ToolError as e:
                msg = str(e)
                if unknown_outcome(msg):
                    m = _UNKNOWN.search(msg)
                    self.unknown[ck] = (server, self.reads.get(server, 0), m.group(0) if m else "unknown error")
                    self.held.discard(ck)
                    self._bump("retry_safety_unknown")
                raise
            except Exception as e:  # noqa: BLE001
                # Lead round 55: a client that raises (TimeoutError, a reset connection) instead of returning an
                # error never reached the ToolError branch, so tool_crash_as_error's failed result held nothing and
                # the evals toolcrash family placed a second order in about 30% of write runs. An OSError other
                # than a refused connection, or any message that reads as unknown outcome, counts as unknown.
                text = f"{type(e).__name__}: {e}"
                if isinstance(e, ConnectionRefusedError) or getattr(e, "ends_run", False):
                    raise
                if isinstance(e, OSError) or unknown_outcome(text):
                    m = _UNKNOWN.search(text)
                    self.unknown[ck] = (server, self.reads.get(server, 0), m.group(0) if m else type(e).__name__)
                    self.held.discard(ck)
                    self._bump("retry_safety_unknown")
                raise
            self.unknown.pop(ck, None)
            self.held.discard(ck)
            return out
        fn.__wrapped__ = orig
        return fn

    def state(self) -> dict:
        return {"unknown": {k: list(v) for k, v in self.unknown.items()}, "reads": dict(self.reads)}

    def load_state(self, state: dict) -> None:
        for k, v in (state.get("unknown") or {}).items():
            if isinstance(v, list) and len(v) == 3:
                self.unknown[str(k)] = (str(v[0]), int(v[1]), str(v[2]))
        self.reads.update({str(k): int(v) for k, v in (state.get("reads") or {}).items()})
