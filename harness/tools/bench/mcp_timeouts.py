"""MCP timeout benchmark (tools round 18): long calls, progress and cancellation.

A slow stdio server (tests/fixtures/fake_mcp_slow.py) runs a job in 0.1s steps. The client's
timeout is 0.5s. Scenarios:
  long_with_progress  1.5s job that reports progress: should finish
  long_silent         1.5s job with no progress: times out; did it still do its work afterwards?
  endless_progress    30s job that keeps reporting progress: must stop at the cap (2s here)
Each runs over stdio and over streamable HTTP.
Configs: old (timeout only), +progress reset, +cancel, both.

    python -m harness.tools.bench.mcp_timeouts
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from harness.tools.mcp import MCPClient

FIXTURE = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_slow.py"
SCENARIOS = {"long_with_progress": (1.5, True), "long_silent": (1.5, False), "endless_progress": (30, True)}
CONFIGS = {"timeout only": (False, False), "progress reset": (True, False), "cancel": (False, True), "both": (True, True)}


def run_one(progress_reset: bool, cancel: bool, seconds: float, progress: bool, effects: Path,
            transport: str = "stdio") -> tuple[bool, float, bool]:
    effects.write_text("")
    srv = None
    if transport == "http":
        sys.path.insert(0, str(FIXTURE.parents[2]))
        from tests.fixtures.fake_mcp_http import FakeMCPHTTP
        from harness.tools.mcp import MCPHTTPClient
        srv = FakeMCPHTTP()
        c: MCPClient = MCPHTTPClient(srv.url, name="slow", request_timeout_s=0.5)
    else:
        c = MCPClient([sys.executable, str(FIXTURE)], name="slow", env={"FAKE_EFFECTS": str(effects)}, request_timeout_s=0.5)
    c.progress_resets_timeout, c.cancel_on_timeout, c.max_call_s = progress_reset, cancel, 2.0
    try:
        with c:
            t0 = time.monotonic()
            _, is_error, _ = c.call_tool("work", {"seconds": seconds, "progress": progress, "effect": "x"})
            took = time.monotonic() - t0
            if is_error:
                time.sleep(min(seconds, 2.0) + 0.3)  # give an uncancelled job time to finish its work anyway
        done_work = bool(srv.effects) if srv else bool(effects.read_text().strip())
    finally:
        if srv:
            srv.stop()
    return not is_error, took, is_error and done_work


def main(runs: int = 3) -> str:
    effects = Path(tempfile.mkdtemp(prefix="mcp-timeouts-")) / "effects.txt"
    lines = ["| scenario | " + " | ".join(CONFIGS) + " |", "|---" * (len(CONFIGS) + 1) + "|"]
    for transport in ("stdio", "http"):
      for scen, (secs, prog) in SCENARIOS.items():
        cells = []
        for pr, ca in CONFIGS.values():
            res = [run_one(pr, ca, secs, prog, effects, transport) for _ in range(runs)]
            ok = sum(r[0] for r in res)
            ghosts = sum(r[2] for r in res)
            took = max(r[1] for r in res)
            cells.append(f"{ok}/{runs} done, {ghosts} ghost, {took:.1f}s")
        lines.append(f"| {transport}: {scen} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
