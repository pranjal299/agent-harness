"""A tiny stdio MCP server for tests (stdlib only)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_mcp_server_tools import handle  # noqa: E402

for line in sys.stdin:
    msg = json.loads(line)
    if msg.get("id") is None:
        continue
    sys.stdout.write(json.dumps(handle(msg)) + "\n")
    sys.stdout.flush()
