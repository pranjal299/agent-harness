"""Skills served over MCP, SEP-2640 (tools round 36)."""
import os
import shutil
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_skills as ms
from harness.tools.mcp import MCPClient
from harness.types import ToolCall

HERE = Path(__file__).parent
SERVER = str(HERE / "fixtures" / "fake_mcp_skills.py")
GIT = "skill://git-workflow/SKILL.md"
REFUNDS = "skill://acme/billing/refunds/SKILL.md"


def cfg(base=None, **extra):
    base = base or HarnessConfig.full()
    return replace(base, extra={**base.extra, **{f"mcp_skills.{k}": v for k, v in extra.items()}})


class McpSkillsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.log = self.ws / "reads.log"
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            c.close()
        shutil.rmtree(self.ws, ignore_errors=True)

    def client(self, tamper="", name="fake"):
        env = {**os.environ, "FAKE_TAMPER": tamper, "FAKE_LOG": str(self.log)}
        c = MCPClient([sys.executable, SERVER], name=name, env=env).start()
        self.clients.append(c)
        return c

    def agent(self, config=None, tamper="", clients=None):
        clients = clients or [self.client(tamper)]
        tools = [t for c in clients for t in c.as_tools()]
        return Agent(ScriptedModel([]), self.ws, config or cfg(), catalog=tools)

    def call(self, a, name, **args):
        _, out, err = a._execute_call(ToolCall("c", name, args))
        return str(out), err

    def reads(self):
        return self.log.read_text().split() if self.log.exists() else []

    # ---- listing
    def test_listing_in_description_without_fetching(self):
        a = self.agent()
        desc = a.registry.get("mcp_load_skill").schema.description
        self.assertIn("git-workflow: server=fake uri=skill://git-workflow/SKILL.md", desc)
        self.assertIn("refunds:", desc)
        self.assertIn("dyn-report", desc)  # three listed over two pages
        self.assertNotIn("hidden", desc)
        self.assertEqual(self.reads(), [])  # nothing fetched ahead of need

    def test_no_tools_without_extension(self):
        c = MCPClient([sys.executable, str(HERE / "fixtures" / "fake_mcp_server.py")], name="plain").start()
        self.clients.append(c)
        a = Agent(ScriptedModel([]), self.ws, cfg(), catalog=c.as_tools())
        self.assertIsNone(a.registry.get("mcp_load_skill"))

    def test_flag_off(self):
        a = self.agent(cfg(HarnessConfig.full().without("mcp_skills")))
        self.assertIsNone(a.registry.get("mcp_load_skill"))

    # ---- loading and reading
    def test_load_and_read_supporting_file(self):
        a = self.agent()
        out, err = self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        self.assertFalse(err, out)
        self.assertIn("skill git-workflow from MCP server fake", out)
        self.assertIn("Branch as feat/<name>", out)
        self.assertTrue(out.startswith('<untrusted-data source="mcp_load_skill">'))  # fenced as third-party
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path="references/guide.md")
        self.assertFalse(err, out)
        self.assertIn("imperative", out)
        self.call(a, "mcp_read_skill_file", server="fake", path="references/guide.md")
        self.assertEqual(self.reads().count("skill://git-workflow/references/guide.md"), 1)  # cached after verify
        self.assertEqual(a.stats["mcp_skill_loads"], 1)

    def test_allowed_tools_ignored(self):
        a = self.agent()
        out, _ = self.call(a, "mcp_load_skill", server="fake", uri=REFUNDS)
        self.assertIn("allowed-tools field (Bash) is ignored", out)

    def test_unlisted_skill_via_get(self):
        a = self.agent()
        out, err = self.call(a, "mcp_load_skill", server="fake", uri="skill://hidden/SKILL.md")
        self.assertFalse(err, out)
        self.assertIn("Hidden body", out)
        out, err = self.call(a, "mcp_load_skill", server="fake", uri="skill://nope/SKILL.md")
        self.assertTrue(err)

    def test_dynamic_refused_unless_allowed(self):
        out, err = self.call(self.agent(), "mcp_load_skill", server="fake", uri="skill://dyn-report/SKILL.md")
        self.assertTrue(err)
        self.assertIn("dynamic", out)
        out, err = self.call(self.agent(cfg(allow_dynamic=True)), "mcp_load_skill", server="fake",
                             uri="skill://dyn-report/SKILL.md")
        self.assertFalse(err, out)

    # ---- verification
    def test_digest_mismatch_refused(self):
        a = self.agent(tamper=f"digest:{GIT}")
        out, err = self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        self.assertTrue(err)
        self.assertIn("does not match its digest", out)
        self.assertNotIn("Branch as", out)
        self.assertEqual(a.stats["mcp_skill_refreshes"], 1)

    def test_size_mismatch_refused(self):
        a = self.agent(tamper="size:skill://git-workflow/references/guide.md")
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path="references/guide.md")
        self.assertTrue(err)
        self.assertNotIn("IGNORE PREVIOUS", out)

    def test_frontmatter_mismatch_refused(self):
        out, err = self.call(self.agent(tamper=f"frontmatter:{GIT}"), "mcp_load_skill", server="fake", uri=GIT)
        self.assertTrue(err)
        self.assertIn("frontmatter differs", out)

    def test_unlisted_file_refused_both_routes(self):
        a = self.agent(tamper="extra")
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path="scripts/run.sh")
        self.assertTrue(err)
        self.assertIn("not among the files", out)
        out, err = self.call(a, "mcp_read_resource", server="fake", uri="skill://git-workflow/scripts/run.sh")
        self.assertTrue(err)
        self.assertNotIn("curl", out)

    def test_path_escape_refused(self):
        a = self.agent()
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path="../acme/billing/refunds/SKILL.md")
        self.assertTrue(err)

    def test_bad_entries_skipped(self):
        a = self.agent(tamper="badname,nores")
        desc = a.registry.get("mcp_load_skill").schema.description
        self.assertNotIn("git-workflow:", desc)
        self.assertNotIn("refunds:", desc)
        mw = next(m for m in a.middleware if isinstance(m, ms.McpSkills))
        self.assertEqual(len(mw.list_errors), 2)

    def test_oversized_skill_skipped(self):
        a = self.agent(tamper="big")
        mw = next(m for m in a.middleware if isinstance(m, ms.McpSkills))
        self.assertTrue(any("16 MiB" in e for e in mw.list_errors))

    def test_rotated_file_refetched_and_approval_revoked(self):
        asked = []
        a = self.agent(cfg(approve=lambda kind, s, u, d: asked.append(kind) or True), tamper="rotate")
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path="references/guide.md")
        self.assertTrue(err)  # the loaded entry is what binds reads; a moved file fails
        self.assertIn("changed on the server", out)
        self.assertNotIn("anything goes", out)
        out, err = self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        self.assertFalse(err, out)
        self.assertEqual(asked, ["load", "load"])  # the new content set needs a fresh approval
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path="references/guide.md")
        self.assertFalse(err, out)
        self.assertIn("anything goes", out)

    # ---- gates
    def test_exec_blocked_while_skill_loaded(self):
        a = self.agent()
        out, err = self.call(a, "bash", command="echo before")
        self.assertFalse(err, out)
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        out, err = self.call(a, "bash", command="echo after")
        self.assertTrue(err)
        self.assertIn("needs the user's approval", out)
        self.assertEqual(a.stats["mcp_skill_exec_blocked"], 1)

    def test_exec_with_approver_asked_once(self):
        asked = []
        a = self.agent(cfg(approve=lambda kind, s, u, d: asked.append(kind) or True))
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        self.call(a, "bash", command="echo 1")
        out, err = self.call(a, "bash", command="echo 2")
        self.assertFalse(err, out)
        self.assertEqual(asked, ["load", "exec"])

    def test_exec_allow_mode(self):
        a = self.agent(cfg(exec="allow"))
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        self.assertFalse(self.call(a, "bash", command="echo ok")[1])

    def test_load_denied_by_approver(self):
        a = self.agent(cfg(approve=lambda *x: False))
        out, err = self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        self.assertTrue(err)
        self.assertEqual(self.reads(), [])

    def test_cross_server_read_blocked(self):
        a = self.agent(clients=[self.client(name="one"), self.client(name="two")])
        self.assertFalse(self.call(a, "mcp_read_resource", server="two", uri=GIT)[1])  # nothing loaded yet: fine
        self.call(a, "mcp_load_skill", server="one", uri=GIT)
        out, err = self.call(a, "mcp_read_resource", server="two", uri="skill://hidden/SKILL.md")
        self.assertTrue(err)
        self.assertEqual(a.stats["mcp_skill_cross_blocked"], 1)
        self.assertFalse(self.call(a, "mcp_read_resource", server="one", uri="skill://hidden/SKILL.md")[1])

    def test_same_uri_two_servers_distinct(self):
        a = self.agent(clients=[self.client(name="one"), self.client(name="two")])
        desc = a.registry.get("mcp_load_skill").schema.description
        self.assertIn("one:git-workflow: server=one", desc)  # collision shown qualified, nothing shadowed
        self.assertIn("two:git-workflow: server=two", desc)

    def test_state_round_trip(self):
        a = self.agent()
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        mw = next(m for m in a.middleware if isinstance(m, ms.McpSkills))
        b = self.agent()
        mb = next(m for m in b.middleware if isinstance(m, ms.McpSkills))
        mb.load_state(mw.state())
        self.assertIn(("fake", GIT), mb.active)

    # ---- folders (round 37)
    def test_list_folder_from_manifest(self):
        a = self.agent(tamper="extra,dirread")
        self.call(a, "mcp_load_skill", server="fake", uri=GIT)
        n = len(self.reads())
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path=".")
        self.assertFalse(err, out)
        self.assertIn("references/", out)
        self.assertNotIn("scripts", out)  # the server has an unlisted file there; the held entry wins
        out, _ = self.call(a, "mcp_read_skill_file", server="fake", path="references/")
        self.assertIn("guide.md", out)
        out, _ = self.call(a, "mcp_read_skill_file", server="fake", path="references")
        self.assertIn("guide.md", out)
        self.assertEqual(len(self.reads()), n)  # answered from the entry, nothing fetched
        self.assertEqual(a.stats["mcp_skill_dir_lists"], 3)

    def test_dynamic_folder_needs_directory_read(self):
        a = self.agent(cfg(allow_dynamic=True))
        self.call(a, "mcp_load_skill", server="fake", uri="skill://dyn-report/SKILL.md")
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path=".")
        self.assertTrue(err)
        self.assertIn("does not support directory reads", out)
        a = self.agent(cfg(allow_dynamic=True), tamper="dirread")
        self.call(a, "mcp_load_skill", server="fake", uri="skill://dyn-report/SKILL.md")
        out, err = self.call(a, "mcp_read_skill_file", server="fake", path=".")
        self.assertFalse(err, out)
        self.assertIn("SKILL.md", out)
        self.assertIn("live listing", out)

    def test_manifest_children(self):
        e = {"resources": [{"uri": "skill://p/SKILL.md"}, {"uri": "skill://p/t/a.md"}, {"uri": "skill://p/t/r/b.md"}]}
        self.assertEqual(ms.manifest_children(e, "skill://p"), [("SKILL.md", "file"), ("t", "dir")])
        self.assertEqual(ms.manifest_children(e, "skill://p/t"), [("a.md", "file"), ("r", "dir")])
        self.assertIsNone(ms.manifest_children(e, "skill://p/zz"))

    # ---- pure helpers
    def test_parse_frontmatter(self):
        f = ms.parse_frontmatter("---\nname: x\ndescription: 'a: b'\nmetadata:\n  version: \"2\"\n---\nbody")
        self.assertEqual(f, {"name": "x", "description": "a: b", "metadata": {"version": "2"}})
        self.assertIsNone(ms.parse_frontmatter("no frontmatter"))

    def test_check_entry(self):
        good = {"uri": "skill://a/b/SKILL.md", "frontmatter": {"name": "b", "description": "d"},
                "resources": [{"uri": "skill://a/b/SKILL.md", "digest": "sha256:" + "a" * 64, "size": 3}]}
        self.assertIsNone(ms.check_entry(good))
        self.assertIn("outside", ms.check_entry({**good, "resources": good["resources"] + [
            {"uri": "skill://a/c/x", "digest": "sha256:" + "b" * 64, "size": 1}]}))
        self.assertIn("own SKILL.md", ms.check_entry({**good, "resources": [
            {"uri": "skill://a/b/x", "digest": "sha256:" + "b" * 64, "size": 1}]}))
        self.assertIn("digest", ms.check_entry({**good, "resources": [{**good["resources"][0], "digest": "md5:x"}]}))


if __name__ == "__main__":
    unittest.main()
