"""Model adapters against a local fake HTTP server: request shape, response parsing, full loop."""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

from harness.agent import Agent, SimClock
from harness.config import HarnessConfig
from harness.models.anthropic import AnthropicModel
from harness.models.openai_compat import OpenAICompatModel
from harness.types import TransientModelError

os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1,localhost"


class Fake:
    """Scripted HTTP API: a queue of (status, body) and a log of received payloads."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.received = []
        fake = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers["content-length"])
                fake.received.append((self.path, {k.lower(): v for k, v in self.headers.items()}, json.loads(self.rfile.read(n))))
                status, body = fake.replies.pop(0)
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def anth_tool(id_, name, inp):
    return {"content": [{"type": "tool_use", "id": id_, "name": name, "input": inp}], "stop_reason": "tool_use",
            "usage": {"input_tokens": 100, "cache_read_input_tokens": 900, "cache_creation_input_tokens": 50, "output_tokens": 20}}


def oai_tool(id_, name, args_raw):
    return {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
        {"id": id_, "type": "function", "function": {"name": name, "arguments": args_raw}}]}, "finish_reason": "tool_calls"}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 20, "prompt_tokens_details": {"cached_tokens": 800}}}


class AdapterTest(unittest.TestCase):
    def test_anthropic_full_loop(self):
        fake = Fake([(200, anth_tool("t1", "write_file", {"path": "a.txt", "content": "hi\n"})),
                     (529, {"error": {"type": "overloaded_error"}}),
                     (200, anth_tool("t2", "finish", {"summary": "wrote a.txt"}))])
        try:
            ws = tempfile.mkdtemp()
            model = AnthropicModel("test-model", api_key="k", base_url=fake.url)
            res = Agent(model, ws, HarnessConfig.full(retry_base_delay=0.01), clock=SimClock()).run("write a.txt")
            self.assertTrue(res.finished, res.error)
            self.assertEqual(Path(ws, "a.txt").read_text(), "hi\n")
            self.assertEqual(res.stats["retries"], 1)
            self.assertEqual(res.usage.cache_read_tokens, 1800)
            path, headers, body = fake.received[-1]
            self.assertEqual(path, "/v1/messages")
            self.assertEqual(headers["x-api-key"], "k")
            roles = [m["role"] for m in body["messages"]]
            self.assertTrue(all(a != b for a, b in zip(roles, roles[1:])), roles)
            self.assertEqual(body["system"][0]["cache_control"], {"type": "ephemeral"})
            self.assertIn("cache_control", body["messages"][-1]["content"][-1])
            self.assertEqual(body["messages"][-1]["content"][-1]["type"], "tool_result")
            names = [t["name"] for t in body["tools"]]
            self.assertEqual(names, [t["name"] for t in fake.received[0][2]["tools"]])  # stable order for caching
        finally:
            fake.close()

    def test_openai_repairs_malformed_args(self):
        fake = Fake([(200, oai_tool("c1", "write_file", '{"path": "b.txt", "content": "x\\n",}')),
                     (200, oai_tool("c2", "finish", '{"summary": "ok"}'))])
        try:
            ws = tempfile.mkdtemp()
            model = OpenAICompatModel("m", api_key="k", base_url=fake.url)
            res = Agent(model, ws, HarnessConfig.full(), clock=SimClock()).run("write b.txt")
            self.assertTrue(res.finished, res.error)
            self.assertEqual(res.stats["repaired_args"], 1)
            self.assertEqual(Path(ws, "b.txt").read_text(), "x\n")
            self.assertEqual(res.usage.cache_read_tokens, 1600)
            body = fake.received[-1][2]
            self.assertEqual(body["messages"][0]["role"], "system")
            self.assertEqual(body["messages"][-1]["role"], "tool")
        finally:
            fake.close()

    def test_transient_error_classified(self):
        fake = Fake([(429, {"error": "rate"})])
        try:
            with self.assertRaises(TransientModelError):
                from harness.types import ModelRequest, Message
                AnthropicModel("m", api_key="k", base_url=fake.url).complete(
                    ModelRequest(system="s", messages=[Message("user", "hi")], tools=[]))
        finally:
            fake.close()


if __name__ == "__main__":
    unittest.main()
