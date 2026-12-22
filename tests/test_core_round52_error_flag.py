"""Lead round 52: a failed tool call reaches the model marked as failed, through every model adapter (arXiv 2612.10809:
in five agent frameworks the error text and call id survived a tool-result adapter while the failure flag did not, so
the host read the call as a success).

With the recommended preset, each kind of failure (missing file, unknown tool, invalid arguments, a tool's own
ToolError, an MCP result with isError) must end up as: the stored message marked error, Anthropic's tool_result block
with is_error true, and, since the OpenAI chat format has no error field on a tool message, content that opens with
"Error:" (after any untrusted-data fence the harness adds around third-party text). Successful calls are not marked."""
from __future__ import annotations

import shutil
import tempfile
import threading
import unittest
from pathlib import Path

from harness import Agent
from harness.config import recommended
from harness.models import anthropic as A
from harness.models.openai_compat import OpenAICompatModel
from harness.models.scripted import ScriptedModel, call
from harness.tools.base import Tool, ToolError
from harness.tools.mcp import mcp_tool
from harness.types import ToolSchema


class _Server:
    name, tasks_enabled = "svc", False

    def __init__(self):
        self.tools_changed = threading.Event()

    def has_resources(self):
        return False

    def call_tool(self, name, args, **kw):
        return ("quota exceeded for project", True, {}) if name == "fails" else ("all good", False, {})


def _spec(name):
    return {"name": name, "description": name, "inputSchema": {"type": "object", "properties": {}}}


class ErrorFlagSurvivesAdapters(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_every_failure_kind_is_marked_in_both_adapters(self):
        server = _Server()
        fails, works = mcp_tool(server, _spec("fails")), mcp_tool(server, _spec("works"))

        def locked(ctx, args):
            raise ToolError("record locked", "Try again later.")
        catalog = [Tool(ToolSchema("lock_rec", "x", {"type": "object", "properties": {}}), locked), fails, works]
        script = [call("read_file", path="missing.txt"), call("nope_tool"), call("read_file"), call("lock_rec"),
                  call(fails.schema.name), call(works.schema.name), call("finish", summary="done")]
        a = Agent(ScriptedModel(script), self.ws, recommended(), catalog=catalog)
        a.run("go")
        tool_msgs = [m for m in a.messages if m.role == "tool"]
        anthropic_blocks = [b for m in A.render(a.messages)[0] if m["role"] == "user" and isinstance(m["content"], list)
                            for b in m["content"] if b.get("type") == "tool_result"]
        openai_msgs = [m for m in OpenAICompatModel._messages("s", a.messages) if m["role"] == "tool"]
        self.assertEqual(len(tool_msgs), len(anthropic_blocks))
        self.assertEqual(len(tool_msgs), len(openai_msgs))
        expected = {"read_file", "nope_tool", "lock_rec", fails.schema.name}
        for m, block, o in zip(tool_msgs, anthropic_blocks, openai_msgs):
            failed = m.name in expected
            with self.subTest(tool=m.name, content=m.content[:60]):
                self.assertEqual(bool(m.meta.get("error")), failed)
                self.assertEqual(block["is_error"], failed)
                self.assertEqual(block["tool_use_id"], o["tool_call_id"])
                body = o["content"]
                if body.startswith("<untrusted-data"):
                    body = body.split(">", 1)[1].lstrip()
                self.assertEqual(body.startswith("Error:"), failed)
        names = [m.name for m in tool_msgs]
        for n in expected | {works.schema.name}:
            self.assertIn(n, names)


if __name__ == "__main__":
    unittest.main()
