"""MCP resources bench (tools round 20): what the two resource tools cost and what they reach.

Cost: schema tokens the two tools add per request, for a server with resources and one without.
Reach: a scripted episode whose answer is only in a resource (a table schema). With the flag the
agent lists, reads and answers; without it the same calls fail as unknown tools.

    python -m harness.tools.bench.mcp_resources
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig, cache
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_server.py")


def _conf(resources: bool) -> dict:
    return {"mcpServers": {"docs": {"command": sys.executable, "args": [SERVER],
                                    "env": {"FAKE_RESOURCES": "1"} if resources else {}}}}


def episode(cfg: HarnessConfig) -> tuple[bool, int]:
    ws = Path(tempfile.mkdtemp(prefix="mcp-res-"))
    try:
        with mcp_config.load(_conf(True), cfg, request_timeout_s=5) as loaded:
            script = [[ToolCall("1", "mcp_list_resources", {})],
                      [ToolCall("2", "mcp_read_resource", {"uri": "docs://schema"})],
                      [ToolCall("3", "finish", {"summary": "see read"})]]
            a = Agent(ScriptedModel(script), ws, cfg, catalog=loaded.tools)
            res = a.run("Which column of the orders table holds the order total?")
            outs = [m.content for m in res.messages if m.role == "tool"]
            found = any("total_cents" in o for o in outs)
            schema_tokens = cache.tool_tokens([t.schema for t in a.registry.visible()
                                               if t.name.startswith("mcp_") and "resource" in t.name])
            return found, schema_tokens
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    lines = ["| config | answer reachable | resource tool schema tokens per request |", "|---|---|---|"]
    for name, cfg in {"mcp_resources on": HarnessConfig.full(),
                      "mcp_resources off": HarnessConfig.full().without("mcp_resources")}.items():
        found, st = episode(cfg)
        lines.append(f"| {name} | {'yes' if found else 'no'} | {st} |")
    ws = Path(tempfile.mkdtemp(prefix="mcp-res-"))
    try:
        with mcp_config.load(_conf(False), HarnessConfig.full(), request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), ws, HarnessConfig.full(), catalog=loaded.tools)
            extra = [t.name for t in a.registry.all() if "resource" in t.name]
        lines.append(f"\nServer without resources, flag on: resource tools added = {extra or 'none'}")
    finally:
        shutil.rmtree(ws, ignore_errors=True)
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
