"""Bench for mcp_restart_crashed (tools round 62): does restarting a crashed stdio MCP server save the work?

Episodes run through the real loader (mcp_config.load) and the real MCP tools against a real subprocess
(tests/fixtures/fake_mcp_crashy.py) that crashes on purpose. Each episode is 8 planned calls, alternating
`append` (writes a line; not safe to repeat) and `lookup` (read-only). Crash scenarios:

  between-K   the server dies right after answering call K, before the next call (K = 2, 4, 6)
  mid-read-K  the server dies while running lookup call K, after doing the work but before answering
  mid-write-K the same during append call K, so the line is written but the agent never hears so
  loop        the server dies after call 2 and every restart dies at startup

Two scripted agents, the same in every arm:
  naive    on an error, sends the same call again once
  careful  on an error that says the call may or may not have taken effect, checks (one extra call, reading
           the log) and sends again only if the line is missing; on any other error, sends again once

Measured per arm, summed: planned calls whose effect landed exactly once, calls lost (never landed),
duplicate effects (a line written twice), tool calls made, restarts.

    python -m harness.tools.bench.mcp_crash
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from harness import HarnessConfig
from harness.tools import mcp_config
from harness.tools.base import ToolContext, ToolError

FIXTURE = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_crashy.py")
PLAN = [("append", {"line": f"L{i}"}) if i % 2 == 1 else ("lookup", {"key": f"k{i}"}) for i in range(1, 9)]
SCENARIOS = [("between-2", "between", 2), ("between-4", "between", 4), ("between-6", "between", 6),
             ("mid-read-4", "midcall", 4), ("mid-read-6", "midcall", 6),
             ("mid-write-3", "midcall", 3), ("mid-write-5", "midcall", 5), ("loop", "loop", 2)]


def episode(mode, at, flag_on, agent):
    d = Path(tempfile.mkdtemp())
    try:
        log = d / "log.txt"
        log.write_text("")
        env = {"CRASHY_MODE": mode, "CRASHY_AT": str(at), "CRASHY_STATE": str(d / "s.json"), "CRASHY_LOG": str(log)}
        conf = {"mcpServers": {"crashy": {"command": sys.executable, "args": [FIXTURE], "env": env, "trusted": True}}}
        cfg = HarnessConfig.full() if flag_on else HarnessConfig.full().without(mcp_config.RESTART)
        calls = 0
        with mcp_config.load(conf, cfg) as servers:
            tools = {t.name.rsplit("__", 1)[-1].rsplit(".", 1)[-1]: t for t in servers.tools}
            ctx = ToolContext(workspace=d, config=cfg)
            client = next(iter(servers.clients.values())) if hasattr(servers, "clients") else None

            def call(name, args):
                nonlocal calls
                calls += 1
                try:
                    return False, tools[name].fn(ctx, args)
                except ToolError as e:
                    return True, str(e)

            for name, args in PLAN:
                if client is not None:
                    client._wait_dead(0.3)  # the model's think time between calls
                err, text = call(name, args)
                if not err:
                    continue
                if agent == "careful" and "may or may not" in text:
                    calls += 1  # one call to check the state the tool changes
                    if name == "append" and args["line"] + "\n" in log.read_text():
                        continue
                call(name, args)
            restarts = client.restarts if client is not None else 0
        lines = log.read_text().splitlines()
        want = [a["line"] for n, a in PLAN if n == "append"]
        once = sum(lines.count(w) == 1 for w in want)
        dup = sum(max(0, lines.count(w) - 1) for w in want)
        lost = sum(lines.count(w) == 0 for w in want)
        return once, lost, dup, calls, restarts
    finally:
        shutil.rmtree(d, True)


def main():
    print(f"{len(SCENARIOS)} scenarios x 8 planned calls (4 appends each, {4 * len(SCENARIOS)} appends in all)")
    print(f"{'arm':28} {'landed once':>11} {'lost':>5} {'dup':>4} {'calls':>6} {'restarts':>8}")
    for agent in ("naive", "careful"):
        for flag_on in (False, True):
            tot = [0] * 5
            for _, mode, at in SCENARIOS:
                for i, v in enumerate(episode(mode, at, flag_on, agent)):
                    tot[i] += v
            arm = f"{agent}, restart {'on' if flag_on else 'off'}"
            print(f"{arm:28} {tot[0]:>11} {tot[1]:>5} {tot[2]:>4} {tot[3]:>6} {tot[4]:>8}")


if __name__ == "__main__":
    main()
