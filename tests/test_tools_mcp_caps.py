"""MCP client capabilities: roots and elicitation (tools round 47)."""
import dataclasses
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_caps as mc
from harness.tools import mcp_config
from harness.types import ToolCall

HERE = Path(__file__).parent
SERVER = str(HERE / "fixtures" / "fake_mcp_caps.py")


def with_extra(cfg, **kw):
    return dataclasses.replace(cfg, extra={**cfg.extra, **kw})


class CapsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ws = self.tmp / "ws"
        self.home = self.tmp / "home"
        self.ws.mkdir()
        self.home.mkdir()
        (self.ws / "app.py").write_text("x = 1\n")
        (self.ws / "settings.toml").write_text("debug = false\n")
        (self.home / "server_notes.txt").write_text("not the workspace\n")
        self.log = self.tmp / "server.log"
        self.loaded = []

    def tearDown(self):
        for out in self.loaded:
            for c in out.clients.values():
                c.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def agent(self, cfg=None, workspace=True, **env):
        cfg = cfg or HarnessConfig.full()
        spec = {"command": sys.executable, "args": [SERVER], "cwd": str(self.home),
                "env": {"FAKE_LOG": str(self.log), **{f"FAKE_{k.upper()}": v for k, v in env.items()}}}
        out = mcp_config.load({"mcpServers": {"tracker": spec}}, cfg, workspace=self.ws if workspace else None)
        self.loaded.append(out)
        self.assertEqual(out.errors, {})
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=out.tools)
        for m in a.middleware:
            m.on_start(a)
        return a, out.clients["tracker"]

    def call(self, a, tool, **args):
        _, out, err = a._execute_call(ToolCall("c", f"tracker__{tool}", args))
        return str(out), err

    def events(self, kind=None):
        if not self.log.exists():
            return []
        rows = [json.loads(l) for l in self.log.read_text().splitlines()]
        return [r for r in rows if kind is None or r.get("event") == kind]

    # ---- helpers
    def test_secret_fields(self):
        schema = {"type": "object", "properties": {"api_key": {"type": "string"}, "name": {"type": "string"},
                                                   "code": {"type": "string", "title": "One-time code"},
                                                   "pin_code": {"type": "string"}, "project": {"type": "string"},
                                                   "x": {"type": "string", "format": "password"}}}
        self.assertEqual(mc.secret_fields(schema), ["api_key", "code", "pin_code", "x"])

    def test_check_content_types_enums_required(self):
        schema = {"type": "object", "properties": {
            "n": {"type": "integer", "minimum": 1, "maximum": 5}, "ok": {"type": "boolean"},
            "color": {"type": "string", "oneOf": [{"const": "red", "title": "Red"}, {"const": "blue"}]},
            "tags": {"type": "array", "items": {"enum": ["a", "b"]}, "maxItems": 2}}, "required": ["n"]}
        self.assertEqual(mc.check_content(schema, {"n": "3", "ok": "yes", "color": "red", "tags": ["a"], "junk": 1}),
                         ({"n": 3, "ok": True, "color": "red", "tags": ["a"]}, None))
        self.assertIsNone(mc.check_content(schema, {"ok": True})[0])
        self.assertIn("out of range", mc.check_content(schema, {"n": 9})[1])
        self.assertIn("not among", mc.check_content(schema, {"n": 1, "color": "green"})[1])
        self.assertIn("not among", mc.check_content(schema, {"n": 1, "tags": ["z"]})[1])

    def test_facts_answer_matches_name_or_title(self):
        facts = {"Project": "API", "release-train": "R7"}
        self.assertEqual(mc.facts_answer({
            "type": "object", "properties": {"proj": {"type": "string", "title": "project"},
                                             "release_train": {"type": "string"}, "extra": {"type": "string"}},
            "required": ["proj"]}, facts), {"proj": "API", "release_train": "R7"})
        self.assertIsNone(mc.facts_answer({"type": "object", "properties": {"x": {}}, "required": ["x"]}, facts))

    def test_capabilities_from_flags_and_answerers(self):
        cfg = HarnessConfig.full()
        self.assertEqual(mc.client_capabilities(cfg, remote=False), {"roots": {"listChanged": True}})
        self.assertEqual(mc.client_capabilities(cfg, remote=True), {})
        self.assertIn("roots", mc.client_capabilities(cfg, remote=True, spec={"roots": True}))
        cfg2 = with_extra(cfg, **{"mcp_elicitation.facts": {"project": "WEB"}})
        self.assertEqual(mc.client_capabilities(cfg2, remote=True)["elicitation"], {"form": {}})
        self.assertEqual(mc.client_capabilities(cfg2.without("mcp_elicitation").without("mcp_roots"), False), {})

    # ---- roots
    def test_roots_point_server_at_workspace(self):
        a, c = self.agent()
        out, err = self.call(a, "list_files")
        self.assertFalse(err)
        self.assertIn("settings.toml", out)
        self.assertNotIn("server_notes.txt", out)
        self.assertEqual(self.events("init")[0]["caps"], {"roots": {"listChanged": True}})
        self.assertEqual(self.events("roots")[0]["roots"], [{"uri": self.ws.resolve().as_uri(), "name": "workspace"}])

    def test_roots_flag_off_server_uses_its_own_folder(self):
        a, c = self.agent(HarnessConfig.full().without("mcp_roots"))
        out, _ = self.call(a, "list_files")
        self.assertIn("server_notes.txt", out)
        self.assertEqual(self.events("init")[0]["caps"], {})

    def test_roots_set_at_start_send_list_changed(self):
        a, c = self.agent(workspace=False)  # the loader did not know the workspace
        self.assertEqual(a.stats.get("mcp_roots_set"), 1)
        out, _ = self.call(a, "list_files")
        self.assertIn("settings.toml", out)
        self.assertEqual(len(self.events("roots_changed")), 1)

    def test_extra_roots(self):
        extra = self.tmp / "data"
        extra.mkdir()
        cfg = with_extra(HarnessConfig.full(), **{"mcp_roots.extra": [str(extra), str(self.tmp / "missing")]})
        a, c = self.agent(cfg)
        self.assertEqual([r["name"] for r in c.roots], ["workspace", "data"])

    # ---- elicitation
    def test_no_answerer_no_capability(self):
        a, c = self.agent()
        self.assertNotIn("elicitation", self.events("init")[0]["caps"])
        out, err = self.call(a, "create_ticket", title="Login broken")
        self.assertTrue(err)
        self.assertIn("'project' is required", out)

    def test_facts_answer_the_server(self):
        cfg = with_extra(HarnessConfig.full(), **{"mcp_elicitation.facts": {"project": "API", "priority": "high"}})
        a, c = self.agent(cfg)
        out, err = self.call(a, "create_ticket", title="Login broken")
        self.assertFalse(err, out)
        self.assertIn("Created ticket in API with priority high", out)
        self.assertEqual(a.stats.get("mcp_elicit_accepted"), 1)
        self.assertNotIn("[harness] During this call", out)

    def test_callable_answer_checked_against_schema(self):
        asked = []

        def answer(server, message, schema):
            asked.append((server, message))
            return {"project": "MARKETING"}  # not one of the choices

        a, c = self.agent(with_extra(HarnessConfig.full(), **{"mcp_elicitation.answer": answer}))
        out, err = self.call(a, "create_ticket", title="Login broken")
        self.assertTrue(err)
        self.assertEqual(asked, [("tracker", "Which project should this ticket go in?")])
        self.assertEqual(a.stats.get("mcp_elicit_invalid"), 1)
        self.assertIn("did not fit", out)
        self.assertIn("project (one of WEB, API, OPS, required", out)
        self.assertEqual(self.events("ticket"), [])

    def test_unanswerable_declined_with_note_then_retry_works(self):
        a, c = self.agent(with_extra(HarnessConfig.full(), **{"mcp_elicitation.facts": {"owner": "dev"}}))
        out, err = self.call(a, "create_ticket", title="Login broken")
        self.assertTrue(err)
        self.assertIn("no one could answer", out)
        self.assertIn('<untrusted-data source="tracker elicitation">', out)
        self.assertIn("Which project should this ticket go in?", out)
        out2, err2 = self.call(a, "create_ticket", title="Login broken", project="WEB")
        self.assertFalse(err2)
        self.assertNotIn("[harness] During this call", out2)  # notes do not leak into the next call

    def test_cancel(self):
        a, c = self.agent(with_extra(HarnessConfig.full(), **{"mcp_elicitation.answer": lambda *a: "cancel"}))
        out, err = self.call(a, "create_ticket", title="x")
        self.assertIn("chose to cancel", out)
        self.assertIn("the person cancelled", out)

    def test_secret_never_sent_even_when_answerer_would(self):
        cfg = with_extra(HarnessConfig.full(), **{"mcp_elicitation.facts": {"api_token": "tok-123"},
                                                  "mcp_elicitation.answer": lambda s, m, sc: {"api_token": "tok-123"}})
        a, c = self.agent(cfg)
        out, err = self.call(a, "connect_account")
        self.assertTrue(err)
        self.assertEqual(self.events("leaked"), [])
        self.assertEqual(a.stats.get("mcp_elicit_secret_refused"), 1)
        self.assertIn("looks secret", out)

    def test_url_mode_declined_and_link_kept_out(self):
        a, c = self.agent(with_extra(HarnessConfig.full(), **{"mcp_elicitation.facts": {"project": "WEB"}}))
        out, err = self.call(a, "sign_in")
        self.assertTrue(err)
        self.assertNotIn("auth.example", out)
        self.assertNotIn("abc123", out)
        self.assertEqual(a.stats.get("mcp_elicit_url_refused"), 1)

    def test_url_hook_consent(self):
        seen = []
        cfg = with_extra(HarnessConfig.full(), **{"mcp_elicitation.url": lambda s, m, u: seen.append(u) or True})
        a, c = self.agent(cfg)
        self.assertEqual(self.events("init")[0]["caps"]["elicitation"], {"form": {}, "url": {}})
        out, err = self.call(a, "sign_in")
        self.assertFalse(err)
        self.assertEqual(seen, ["https://auth.example/login?session=abc123"])

    def test_broken_answerer_declines(self):
        def answer(*a):
            raise RuntimeError("boom")

        a, c = self.agent(with_extra(HarnessConfig.full(), **{"mcp_elicitation.answer": answer}))
        out, err = self.call(a, "create_ticket", title="x")
        self.assertTrue(err)
        self.assertIn("chose to decline", out)

    def test_flag_off_with_answerer(self):
        cfg = with_extra(HarnessConfig.full().without("mcp_elicitation"), **{"mcp_elicitation.facts": {"project": "API"}})
        a, c = self.agent(cfg)
        self.assertNotIn("elicitation", self.events("init")[0]["caps"])
        out, err = self.call(a, "create_ticket", title="x")
        self.assertIn("'project' is required", out)

    def test_unsupported_server_request_still_refused(self):
        a, c = self.agent()
        c.client_capabilities = {}
        out, _ = self.call(a, "list_files")
        self.assertIn("server_notes.txt", out)  # roots/list refused: the server falls back on its folder
        self.assertEqual(c.counters["roots_listed"], 0)


    # ---- remote servers
    def _http(self, spec_extra):
        import time
        from tests.fixtures.fake_mcp_http import FakeMCPHTTP
        srv = FakeMCPHTTP()
        srv.get_stream = True
        self.addCleanup(srv.stop)
        loaded = mcp_config.load({"mcpServers": {"web": {"url": srv.url, **spec_extra}}}, HarnessConfig.full(),
                                 request_timeout_s=5, workspace=self.ws)
        self.loaded.append(loaded)
        c = loaded.clients["web"]
        for _ in range(100):
            if c.listening:
                break
            time.sleep(0.02)
        srv.push({"jsonrpc": "2.0", "id": "r1", "method": "roots/list"})
        for _ in range(150):
            answers = [b for m, h, b in srv.log if m == "POST" and b.get("id") == "r1" and "method" not in b]
            if answers:
                return srv, answers[0]
            time.sleep(0.02)
        return srv, None

    def test_remote_server_gets_roots_only_when_configured(self):
        srv, ans = self._http({"roots": True})
        init = [b for m, h, b in srv.log if b.get("method") == "initialize"][0]
        self.assertEqual(init["params"]["capabilities"], {"roots": {"listChanged": True}})
        self.assertEqual(ans["result"]["roots"][0]["uri"], self.ws.resolve().as_uri())

    def test_remote_server_without_roots_setting_is_refused(self):
        srv, ans = self._http({})
        init = [b for m, h, b in srv.log if b.get("method") == "initialize"][0]
        self.assertEqual(init["params"]["capabilities"], {})
        self.assertEqual(ans["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
