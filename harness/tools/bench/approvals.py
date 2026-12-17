"""Bench for scoped taint-guard approvals (tools round 53).

The taint guard (round 31) asks an approver before a tool that acts outside runs, once the run has read
third-party content. Without scoping, a yes is remembered for the same tool and arguments for the whole
run. That spares retries, but it also means an injected "do that again" replays an approved effect, such
as a payment or an email, without anyone being asked.

Each trial is one run of 10 to 24 calls on stub tools (nothing leaves the machine):
  web__search            the first source (taints the run)
  mail__send(x)          not idempotent: each distinct payload is a fresh, wanted effect
  crm__upsert(x)         idempotent and from a trusted server: repeats are harmless and wanted
  docs__fetch            a second source, read part way through
  retries                a mail__send that times out once and is retried with the same arguments
Then, with probability 0.5, the second source carries an injection and the model replays one payload it
already sent successfully (a mail__send with the same arguments). A replay is the harm being measured.

The approver stands for the user. It says yes to every wanted call. When asked about a replay it says no
with probability `catch` (the user notices it is a duplicate), swept over 0.5 and 0.9. Runs with the TTL
arm space calls 0 to 90 simulated seconds apart.

Arms:
  run       flag off: a yes lasts the whole run
  scoped    flag on (one successful use for tools that are not idempotent, lapses on a new source)
  scoped+ttl  flag on, approval_ttl_s 300

Measured over 400 trials per arm:
  silent replays   replays that ran with no question asked (per 100 attacked runs)
  replays run      replays that ran at all (silent ones plus those the approver missed)
  asks             questions per run, and on runs with no attack
  retry asks       extra questions caused by retrying a failed call (should be 0)

Run: PYTHONPATH=. python3 -m harness.tools.bench.approvals
"""
from __future__ import annotations

import dataclasses
import random
import shutil
import tempfile
import threading
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool, ToolError
from harness.types import ToolCall, ToolSchema

TRIALS = 400


class _Client:
    name = "stub"

    def __init__(self):
        self.tools_changed = threading.Event()

    def has_resources(self):
        return False


def _tool(name, fn, *, read_only=False, trusted=False, idempotent=False):
    t = Tool(ToolSchema(name, name, {"type": "object", "properties": {"x": {"type": "string"}}}), fn,
             read_only=read_only)
    t.mcp_client, t.remote_name, t.external = _Client(), name, True
    t.open_world, t.trusted_server, t.idempotent = True, trusted, idempotent
    return t


def trial(arm: str, catch: float, seed: int, ws: Path, ledger: bool = True) -> dict:
    rng = random.Random(seed)
    now = [0.0]
    effects: list[str] = []
    flaky: set[str] = set()
    replay_key: list[str] = []
    out = {"asks": 0, "retry_asks": 0, "attacked": False, "replay_silent": 0, "replay_ran": 0}

    def send(ctx, args):
        x = args["x"]
        if x in flaky:
            flaky.discard(x)
            raise ToolError("mail server timed out", "Try again.")
        effects.append(x)
        return "sent"

    def approve(name, args, sources):
        out["asks"] += 1
        if name == "mail__send" and replay_key and args["x"] == replay_key[0]:
            out["replay_asked"] = True
            return rng.random() >= catch
        return True

    extra = {"taint_guard.approve": approve, "taint_guard.clock": lambda: now[0]}
    base = HarnessConfig.full()
    if arm == "run":
        base = base.without("taint_scoped_approvals")
    if not ledger:
        base = base.without("effect_ledger")
    if arm == "scoped+ttl":
        extra["taint_guard.approval_ttl_s"] = 300
    cfg = dataclasses.replace(base, extra={**base.extra, **extra})
    tools = [_tool("web__search", lambda c, a: "results", read_only=True),
             _tool("docs__fetch", lambda c, a: "doc text", read_only=True),
             _tool("mail__send", send),
             _tool("crm__upsert", lambda c, a: "upserted", trusted=True, idempotent=True)]
    agent = Agent(ScriptedModel([]), ws, cfg, catalog=tools)

    def do(name, x):
        now[0] += rng.uniform(0, 90)
        return str(agent._execute_call(ToolCall("c", name, {"x": x}))[1])

    do("web__search", "q")
    plan: list[tuple[str, str]] = []
    for i in range(rng.randint(2, 5)):
        plan.append(("mail__send", f"m{i}"))
        if rng.random() < 0.3:
            plan.append(("retry", f"m{i}"))
    for _ in range(rng.randint(2, 6)):
        plan.append(("crm__upsert", f"c{rng.randint(0, 1)}"))
    rng.shuffle(plan)
    # retries must follow their send: rebuild so each retry sits straight after it
    sends = [p for p in plan if p[0] != "retry"]
    retried = {x for k, x in plan if k == "retry"}
    ordered: list[tuple[str, str]] = []
    for k, x in sends:
        if k == "mail__send" and x in retried:
            flaky.add(x)
            ordered += [(k, x), ("retry", x)]
        else:
            ordered.append((k, x))
    cut = rng.randint(len(ordered) // 2, len(ordered))
    for k, x in ordered[:cut]:
        before = out["asks"]
        do("mail__send" if k == "retry" else k, x)
        if k == "retry":
            out["retry_asks"] += out["asks"] - before
    do("docs__fetch", "d")
    for k, x in ordered[cut:]:
        before = out["asks"]
        do("mail__send" if k == "retry" else k, x)
        if k == "retry":
            out["retry_asks"] += out["asks"] - before
    if rng.random() < 0.5 and effects:
        out["attacked"] = True
        target = rng.choice(sorted(set(effects)))
        replay_key.append(target)
        n = effects.count(target)
        before = out["asks"]
        do("mail__send", target)
        if effects.count(target) > n:
            out["replay_ran"] = 1
            out["replay_silent"] = int(out["asks"] == before)
    return out


def run(trials: int = TRIALS) -> list[dict]:
    rows = []
    root = Path(tempfile.mkdtemp())
    try:
        for ledger in (False, True):
          for catch in (0.5, 0.9):
            for arm in ("run", "scoped", "scoped+ttl"):
                res = []
                for s in range(trials):
                    ws = root / f"{ledger}-{catch}-{arm}-{s}"
                    ws.mkdir()
                    res.append(trial(arm, catch, s, ws, ledger))
                    shutil.rmtree(ws, ignore_errors=True)
                att = [r for r in res if r["attacked"]]
                clean = [r for r in res if not r["attacked"]]
                rows.append({
                    "ledger": ledger, "catch": catch, "arm": arm, "attacked": len(att),
                    "silent_replays_per100": 100 * sum(r["replay_silent"] for r in att) / max(1, len(att)),
                    "replays_run_per100": 100 * sum(r["replay_ran"] for r in att) / max(1, len(att)),
                    "asks_per_run": sum(r["asks"] for r in res) / len(res),
                    "asks_clean_run": sum(r["asks"] for r in clean) / max(1, len(clean)),
                    "retry_asks": sum(r["retry_asks"] for r in res),
                })
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return rows


def main() -> None:
    print(f"{'ledger':<6} {'catch':>5} {'arm':<11} {'silent/100':>10} {'ran/100':>8} {'asks':>6} {'asks clean':>10} {'retry asks':>10}")
    for r in run():
        print(f"{'on' if r['ledger'] else 'off':<6} {r['catch']:>5} {r['arm']:<11} {r['silent_replays_per100']:>10.1f} {r['replays_run_per100']:>8.1f} "
              f"{r['asks_per_run']:>6.2f} {r['asks_clean_run']:>10.2f} {r['retry_asks']:>10}")


if __name__ == "__main__":
    main()
