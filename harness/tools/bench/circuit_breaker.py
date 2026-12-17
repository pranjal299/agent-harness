"""Does a per-server circuit breaker (tools round 73) save calls and time during MCP outages, without losing work?

No real model. Each episode is a task of 20 items: 10 need a price from the MCP server `shop`, 10 need only a local
tool (`notes__add`, no server). The shop server is down (HTTP 503) for the first D simulated seconds of the
episode, then works. Every model turn costs 6 simulated seconds; the harness's own retry (round 65) waits run on
the same clock. Two fixed model policies, after a failed shop call:

  defer    moves the item to the end of its list and goes on with other items; gives an item up after 4 tries
           (the pattern the hint asks for, and what a careful model does)
  hammer   sends the same call again at once, up to 8 tries per item, then moves on (the repeat-until-it-works
           pattern; arXiv 2612.08648 puts re-issue rates at 0 to 70% by model family, and the OpenClaw incident in
           the ideas log had 500+ re-sends)

Arms: breaker off (round 65 retry only) and breaker on (defaults: 3 failures, 30 s cool-down doubling to 300 s).
Counted: requests that reached the server while it was down, model turns, simulated seconds to finish, and items
done (of 20). Outages of 30, 120 and 600 s, plus a no-outage control that must match exactly.

    python -m harness.tools.bench.circuit_breaker
"""
from __future__ import annotations

import json
from dataclasses import replace
import shutil
import threading
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.tools.base import Tool, ToolError
from harness.types import ModelResponse, ToolCall, ToolSchema, Usage

TURN_S = 6.0


class _Client:
    name = "shop"

    def __init__(self):
        self.tools_changed = threading.Event()

    def has_resources(self):
        return False


class Server:
    def __init__(self, down_s: float):
        self.down_s, self.clock = down_s, None
        self.hits_down = self.hits_up = 0

    def price(self, ctx, args):
        if self.clock.now() < self.down_s:
            self.hits_down += 1
            raise ToolError("HTTP 503 Service Unavailable: upstream temporarily unavailable")
        self.hits_up += 1
        return f"{args.get('sku')}: $19.99"


def tools(server: Server) -> list[Tool]:
    t = Tool(ToolSchema("shop__price", "Current price of a product by its SKU.",
                        {"type": "object", "properties": {"sku": {"type": "string"}}, "required": ["sku"]}),
             server.price, read_only=True)
    t.mcp_client, t.remote_name, t.external = _Client(), "price", True
    n = Tool(ToolSchema("notes__add", "Add a line to the local notes.",
                        {"type": "object", "properties": {"line": {"type": "string"}}, "required": ["line"]}),
             lambda ctx, args: "added", read_only=False)
    return [t, n]


class PolicyModel:
    name = "policy"

    def __init__(self, policy: str, clock):
        self.policy, self.clock = policy, clock
        # interleave: price item, local item, ...
        self.queue = []
        for i in range(10):
            self.queue += [("shop__price", {"sku": f"S{i}"}), ("notes__add", {"line": f"item {i}"})]
        self.tries: dict[str, int] = {}
        self.done: set[str] = set()
        self.gave_up: set[str] = set()
        self.n = 0
        self.pending = None

    def _key(self, item):
        return json.dumps(item, sort_keys=True)

    def _send(self, item):
        self.pending = item
        self.n += 1
        name, args = item
        return ModelResponse("", [ToolCall(f"c{self.n}", name, dict(args), raw_args=json.dumps(args))],
                             Usage(input_tokens=200, output_tokens=30))

    def complete(self, req):
        if req.purpose == "compact":
            return ModelResponse("summary")
        self.clock.advance(TURN_S)
        last = req.messages[-1] if req.messages else None
        if self.pending is not None and last is not None and last.role == "tool":
            item, k = self.pending, self._key(self.pending)
            self.pending = None
            self.tries[k] = self.tries.get(k, 0) + 1
            if not last.content.startswith("Error"):
                self.done.add(k)
                self.queue.remove(item)
            else:
                cap = 4 if self.policy == "defer" else 8
                if self.tries[k] >= cap:
                    self.gave_up.add(k)
                    self.queue.remove(item)
                elif self.policy == "hammer" and "not taking calls" not in last.content:
                    return self._send(item)
                else:
                    self.queue.remove(item)
                    self.queue.append(item)
        if not self.queue:
            self.n += 1
            return ModelResponse("", [ToolCall(f"c{self.n}", "finish", {"summary": f"{len(self.done)} done"})],
                                 Usage(input_tokens=200, output_tokens=20))
        return self._send(self.queue[0])


def episode(policy: str, arm: str, down_s: float) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="breaker-"))
    try:
        cfg = replace(HarnessConfig.full(), max_steps=400)
        if arm == "off":
            cfg = cfg.without("mcp_circuit_breaker")
        server, clock = Server(down_s), SimClock()
        server.clock = clock
        model = PolicyModel(policy, clock)
        agent = Agent(model, ws, cfg, catalog=tools(server), clock=clock)
        agent.run("Price the ten products and add the ten notes.")
        return {"down_hits": server.hits_down, "turns": model.n, "secs": clock.now(), "done": len(model.done),
                "held": agent.stats.get("breaker_held", 0)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    lines = ["| outage | policy | arm | requests to the server while down | model turns | sim seconds | items done |",
             "|---|---|---|---|---|---|---|"]
    for down in (0, 30, 120, 600):
        for policy in ("defer", "hammer"):
            for arm in ("off", "on"):
                r = episode(policy, arm, down)
                lines.append(f"| {down} s | {policy} | {arm} | {r['down_hits']} | {r['turns']} | {r['secs']:.0f} | "
                             f"{r['done']}/20 |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
