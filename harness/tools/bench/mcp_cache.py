"""Cache cost of an MCP tool-list change mid-session (tools round 21).

A server that sends notifications/tools/list_changed can add, drop or reword tools. The tool
block sits at the front of every request, so any byte that changes there makes the provider
re-bill everything after it (later tools, the system prompt, the whole conversation) at the
cache-write price. Masking a dropped tool (keep its schema, make calls fail) avoids that for
removals. Additions are appended at the end, so they only add their own schema; rewording is
unavoidable and breaks the cache either way.

Episode: 4 turns that read 60-line outputs, one call that changes the server's tools, 4 more
turns, finish. Usage comes from the harness's prefix-cache simulator.

    python -m harness.tools.bench.mcp_cache
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_server.py")
SCENARIOS = {"remove only": "remove", "add only": "add", "reword only": "reword",
             "remove + add": "remove,add", "remove + add + reword": "remove,add,reword"}


def episode(mode: str, cfg: HarnessConfig, pre: int = 4, post: int = 4) -> dict:
    conf = {"mcpServers": {"fake": {"command": sys.executable, "args": [SERVER],
                                    "env": {"FAKE_LIST_CHANGED": "1", "FAKE_CHANGE_MODE": mode}}}}
    ws = Path(tempfile.mkdtemp(prefix="mcp-cache-"))
    try:
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            n = iter(range(1000))
            script = [[ToolCall(f"c{next(n)}", "fake__big", {"n": 60})] for _ in range(pre)]
            script.append([ToolCall(f"c{next(n)}", "fake__unlock", {})])
            script += [[ToolCall(f"c{next(n)}", "fake__big", {"n": 60})] for _ in range(post)]
            script.append([ToolCall(f"c{next(n)}", "finish", {"summary": "done"})])
            a = Agent(ScriptedModel(script), ws, cfg, catalog=loaded.tools)
            res = a.run("read the output a few times")
            u = res.usage
            return {"write": u.cache_write_tokens, "read": u.cache_read_tokens,
                    "rewritten": sum(a.cache.breaks.values()), "cost": u.cost(),
                    "masked": sorted(t.name for t in a.registry.all() if getattr(t, "masked", False))}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run() -> list[tuple[str, dict, dict]]:
    on, off = HarnessConfig.full(), HarnessConfig.full().without("mcp_mask_removed_tools")
    return [(name, episode(mode, off), episode(mode, on)) for name, mode in SCENARIOS.items()]


def main() -> str:
    lines = ["| change | re-billed tokens (delete / mask) | cache writes (delete / mask) | "
             "cost $ (delete / mask) | masked |", "|---|---|---|---|---|"]
    for name, off, on in run():
        lines.append(f"| {name} | {off['rewritten']} / {on['rewritten']} | {off['write']} / {on['write']} | "
                     f"{off['cost']:.4f} / {on['cost']:.4f} | {', '.join(on['masked']) or '-'} |")
    lines.append("\nRemove only, by how far into the session the change lands (turns before it):")
    lines.append("| turns before | re-billed tokens (delete / mask) | cost $ (delete / mask) |")
    lines.append("|---|---|---|")
    on, off = HarnessConfig.full(), HarnessConfig.full().without("mcp_mask_removed_tools")
    for pre in (2, 8, 16):
        a, b = episode("remove", off, pre=pre), episode("remove", on, pre=pre)
        lines.append(f"| {pre} | {a['rewritten']} / {b['rewritten']} | {a['cost']:.4f} / {b['cost']:.4f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
