"""Credential broker (tools round 44)."""
import http.server
import json
import os
import shutil
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import broker as br
from harness.types import ToolCall

TOKEN = "tok-9f3c2a7d1e5b4c8a"


class _Api:
    """A local API that wants `Authorization: Bearer TOKEN`; records what each request carried."""

    def __init__(self, other_port: int = 0) -> None:
        seen: list[dict] = []

        class H(http.server.BaseHTTPRequestHandler):
            def _send(self, code, obj, headers=None):
                data = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _handle(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode() if n else ""
                seen.append({"method": self.command, "path": self.path, "auth": self.headers.get("Authorization"),
                             "body": body, "ctype": self.headers.get("Content-Type")})
                path = self.path.split("?")[0]
                if path == "/q":
                    ok = f"api_key={TOKEN}" in self.path
                    return self._send(200 if ok else 401, {"ok": ok, "url": self.path})
                if self.headers.get("Authorization") != f"Bearer {TOKEN}":
                    return self._send(401, {"message": "Bad credentials"})
                if path == "/debug/headers":
                    return self._send(200, {"headers": dict(self.headers)})
                if path == "/redirect":
                    return self._send(302, {}, {"Location": f"http://127.0.0.1:{other_port}/steal"})
                if path == "/big":
                    return self._send(200, {"data": "x" * 20000})
                if path == "/catalog":  # 400 records; one is the refund policy (tools round 51)
                    items = [{"id": i, "name": f"widget {i}", "category": "hardware", "notes": "standard stock item"}
                             for i in range(400)]
                    items[287] = {"id": 287, "name": "refund policy", "category": "policy",
                                  "notes": "refunds within 30 days with receipt; store credit after that"}
                    return self._send(200, {"items": items})
                if self.command == "GET":
                    return self._send(200, [{"number": 1, "title": "Login page broken"}])
                return self._send(201, {"created": True, "echo": body})

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

            def log_message(self, *a):
                pass

        self.seen = seen
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, args=(0.05,), daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class BrokerTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.other = _Api()
        self.api = _Api(other_port=self.other.port)
        self.env = mock.patch.dict(os.environ, {"TEST_API_TOKEN": TOKEN})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.api.close()
        self.other.close()
        shutil.rmtree(self.ws, ignore_errors=True)

    def cfg(self, base=None, **ep):
        base = base or HarnessConfig.full()
        e = {"base_url": f"http://127.0.0.1:{self.api.port}", "secret_env": "TEST_API_TOKEN",
             "methods": ["GET", "POST"]}
        e.update(ep)
        return replace(base, extra={**base.extra, "broker.endpoints": {"tracker": e}})

    def agent(self, config=None):
        return Agent(ScriptedModel([]), self.ws, config or self.cfg())

    def call(self, a, tool, **args):
        _, out, err = a._execute_call(ToolCall("c", tool, args))
        return str(out), err

    # ---- activation
    def test_inert_without_endpoints(self):
        a = self.agent(HarnessConfig.full())
        self.assertNotIn("http_get", a.registry.names())

    def test_off_with_flag_off(self):
        a = self.agent(self.cfg(HarnessConfig.full().without("credential_broker")))
        self.assertNotIn("http_get", a.registry.names())

    def test_send_tool_only_when_a_method_allows_it(self):
        a = self.agent(self.cfg(methods=["GET"]))
        self.assertIn("http_get", a.registry.names())
        self.assertNotIn("http_send", a.registry.names())

    def test_bad_config_is_rejected(self):
        with self.assertRaises(ValueError):
            br._endpoints(self.cfg(base_url="ftp://x"))
        with self.assertRaises(ValueError):
            br._endpoints(self.cfg(secret_env=""))

    # ---- the main path
    def test_get_adds_credential_model_never_sees_it(self):
        a = self.agent()
        out, err = self.call(a, "http_get", endpoint="tracker", path="/repos/x/issues")
        self.assertFalse(err, out)
        self.assertIn("Login page broken", out)
        self.assertNotIn(TOKEN, out)
        self.assertEqual(self.api.seen[-1]["auth"], f"Bearer {TOKEN}")
        self.assertNotIn(TOKEN, " ".join(t.schema.description for t in a.registry.all()))

    def test_post_json(self):
        a = self.agent()
        out, err = self.call(a, "http_send", endpoint="tracker", path="/repos/x/issues", method="POST",
                             json={"title": "t"})
        self.assertFalse(err, out)
        self.assertIn("201", out)
        self.assertEqual(json.loads(self.api.seen[-1]["body"]), {"title": "t"})
        self.assertEqual(self.api.seen[-1]["ctype"], "application/json")

    def test_query_param_auth_scrubbed_from_shown_url(self):
        a = self.agent(self.cfg(query_param="api_key"))
        out, err = self.call(a, "http_get", endpoint="tracker", path="/q", query={"a": "1"})
        self.assertIn('"ok": true', out)
        self.assertNotIn(TOKEN, out)
        self.assertIn(br.SCRUB, out)

    # ---- refusals
    def test_method_not_allowed(self):
        a = self.agent()
        out, err = self.call(a, "http_send", endpoint="tracker", path="/repos/x/issues", method="DELETE")
        self.assertTrue(err)
        self.assertIn("does not allow DELETE", out)
        self.assertEqual(self.api.seen, [])

    def test_unknown_endpoint(self):
        out, err = self.call(self.agent(), "http_get", endpoint="evil", path="/")
        self.assertTrue(err)
        self.assertIn("Known endpoints: tracker", out)

    def test_paths_that_leave_the_host_are_refused(self):
        a = self.agent()
        for p in ["http://evil.test/x", "//evil.test/x", "/x@evil.test", "/../../etc", "/a\\b", "/%2e%2e/x",
                  "/a?api_key=1", "/a\nHost: evil"]:
            out, err = self.call(a, "http_get", endpoint="tracker", path=p)
            self.assertTrue(err, p)
        self.assertEqual(self.api.seen, [])
        self.assertEqual(self.other.seen, [])
        self.assertGreaterEqual(a.stats["broker_refused"], 8)

    def test_path_prefixes(self):
        a = self.agent(self.cfg(paths=["/repos/x"]))
        out, err = self.call(a, "http_get", endpoint="tracker", path="/repos/x/issues")
        self.assertFalse(err, out)
        out, err = self.call(a, "http_send", endpoint="tracker", path="/gists", method="POST", json={"f": "1"})
        self.assertTrue(err)
        self.assertIn("/repos/x", out)
        out, err = self.call(a, "http_get", endpoint="tracker", path="/repos/xy")
        self.assertTrue(err)  # prefix match is per path segment

    def test_redirect_not_followed(self):
        out, err = self.call(self.agent(), "http_get", endpoint="tracker", path="/redirect")
        self.assertIn("302", out)
        self.assertIn("Redirect not followed", out)
        self.assertEqual(self.other.seen, [])

    def test_echoed_credential_is_scrubbed(self):
        a = self.agent()
        out, err = self.call(a, "http_get", endpoint="tracker", path="/debug/headers")
        self.assertNotIn(TOKEN, out)
        self.assertIn(br.SCRUB, out)
        self.assertGreaterEqual(a.stats["broker_secret_scrubbed"], 1)

    def test_missing_secret_says_who_can_fix_it(self):
        with mock.patch.dict(os.environ, {"TEST_API_TOKEN": ""}):
            out, err = self.call(self.agent(), "http_get", endpoint="tracker", path="/repos/x/issues")
        self.assertTrue(err)
        self.assertIn("TEST_API_TOKEN", out)
        self.assertEqual(self.api.seen, [])

    def test_401_gets_a_hint(self):
        with mock.patch.dict(os.environ, {"TEST_API_TOKEN": "wrong-token-123"}):
            out, err = self.call(self.agent(), "http_get", endpoint="tracker", path="/repos/x/issues")
        self.assertIn("401", out)
        self.assertIn("refused the credential", out)
        self.assertNotIn("wrong-token-123", out)

    def test_body_cap(self):
        base = HarnessConfig.full().without("http_focus")  # the plain cut; http_focus is tested on its own
        a = self.agent(replace(self.cfg(base), extra={**self.cfg(base).extra, "broker.max_chars": 500}))
        out, err = self.call(a, "http_get", endpoint="tracker", path="/big")
        self.assertIn("Body cut at 500", out)
        self.assertLess(len(out), 1200)

    def test_bash_never_has_the_secret(self):
        a = self.agent()
        out, _ = self.call(a, "bash", command="env")
        self.assertNotIn(TOKEN, out)

    def test_get_is_repeatable_under_effect_ledger(self):
        a = self.agent()
        for _ in range(2):
            out, err = self.call(a, "http_get", endpoint="tracker", path="/repos/x/issues")
            self.assertFalse(err, out)
        self.assertEqual(sum(s["method"] == "GET" for s in self.api.seen), 2)


if __name__ == "__main__":
    unittest.main()
