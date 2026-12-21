"""Mechanics tests for the context workstream's flags."""
import dataclasses
import tempfile
import unittest
from pathlib import Path

from harness.agent import Agent, SimClock
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call


def _workspace(n_files=6, lines=80):
    d = Path(tempfile.mkdtemp())
    for i in range(n_files):
        body = "\n".join(f"line {j} of file {i} " + "lorem ipsum dolor sit amet " * 4 for j in range(lines))
        (d / f"f{i}.txt").write_text(body + f"\nMARKER-{i}\n")
    return d


def _cfg(**kw):
    base = HarnessConfig.full(context_window=20_000, clear_trigger_tokens=100_000, tool_output_cap=False,
                              read_window=False, env_bootstrap=False, checkpointing=False)
    return dataclasses.replace(base, **kw)


def _reads(n):
    return [call("read_file", path=f"f{i}.txt") for i in range(n)] + [call("finish", summary="done")]


class ClearBeforeCompactTest(unittest.TestCase):
    def test_clears_instead_of_compacting_when_that_is_enough(self):
        d = _workspace()
        res = Agent(ScriptedModel(_reads(6)), d, _cfg(), clock=SimClock()).run("read all")
        self.assertGreater(res.stats["clears"], 0)
        self.assertEqual(res.stats["compactions"], 0)

    def test_off_compacts(self):
        d = _workspace()
        res = Agent(ScriptedModel(_reads(6)), d, _cfg().without("clear_before_compact"), clock=SimClock()).run("read all")
        self.assertGreater(res.stats["compactions"], 0)

    def test_no_effect_without_clearing(self):
        d = _workspace()
        cfg = _cfg().without("clear_old_tool_results")
        res = Agent(ScriptedModel(_reads(6)), d, cfg, clock=SimClock()).run("read all")
        self.assertGreater(res.stats["compactions"], 0)
        self.assertEqual(res.stats["clears"], 0)


class RehydrateTest(unittest.TestCase):
    def test_reattaches_recent_reads_after_compaction(self):
        d = _workspace()
        cfg = _cfg().without("clear_old_tool_results").with_("compaction_rehydrate")
        model = ScriptedModel(_reads(6), compact_text="SUMMARY")
        res = Agent(model, d, cfg, clock=SimClock()).run("read all")
        self.assertGreater(res.stats["compactions"], 0)
        self.assertGreater(res.stats.get("rehydrated_reads", 0), 0)
        compacted = [r for r in model.requests if r.messages and "SUMMARY" in r.messages[0].content]
        self.assertTrue(compacted)
        self.assertIn("Re-attached recent read", compacted[0].messages[0].content)
        self.assertIn("MARKER-", compacted[0].messages[0].content)

    def test_respects_token_budget(self):
        d = _workspace()
        cfg = _cfg().without("clear_old_tool_results").with_("compaction_rehydrate")
        cfg = dataclasses.replace(cfg, extra={"context.rehydrate_tokens": 10})
        model = ScriptedModel(_reads(6), compact_text="SUMMARY")
        res = Agent(model, d, cfg, clock=SimClock()).run("read all")
        self.assertGreater(res.stats["compactions"], 0)
        self.assertEqual(res.stats.get("rehydrated_reads", 0), 0)

    def test_default_off(self):
        self.assertFalse(HarnessConfig.full().on("compaction_rehydrate"))
        self.assertTrue(HarnessConfig.full().on("clear_before_compact"))


class LongReadTaskTest(unittest.TestCase):
    def test_oracle_solves_with_full_config(self):
        from evals.runner import run_episode
        from evals.tasks.longread import LongReadTask
        r = run_episode(LongReadTask, 0, HarnessConfig.full(), "strong")
        self.assertTrue(r["success"], r["error"])


if __name__ == "__main__":
    unittest.main()


class EpisodeEvictionTest(unittest.TestCase):
    def _agent(self, script):
        cfg = _cfg(clear_trigger_tokens=100_000).with_("episode_eviction")
        cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.episode_trigger_tokens": 1_000})
        return Agent(ScriptedModel(script), _workspace(), cfg, clock=SimClock())

    def test_evicts_reads_once_an_action_used_them(self):
        a = self._agent([call("read_file", path="f0.txt"), call("note", text="f0 has MARKER-0"),
                         call("read_file", path="f1.txt"), call("finish", summary="done")])
        a.run("read")
        reads = [m for m in a.messages if m.role == "tool" and m.name == "read_file"]
        self.assertTrue(reads[0].content.startswith("[evicted after use"))
        self.assertIn("MARKER-1", reads[1].content)  # still the open exploration run
        self.assertIn("Noted", [m for m in a.messages if m.name == "note"][0].content)

    def test_failed_action_does_not_consume(self):
        a = self._agent([call("read_file", path="f0.txt"), call("note"),  # missing text: error
                         call("read_file", path="f1.txt"), call("finish", summary="done")])
        a.run("read")
        reads = [m for m in a.messages if m.role == "tool" and m.name == "read_file"]
        self.assertIn("MARKER-0", reads[0].content)

    def test_off_by_default(self):
        self.assertFalse(HarnessConfig.full().on("episode_eviction"))


class ArchiveClearedTest(unittest.TestCase):
    def _run(self, cfg):
        cfg = dataclasses.replace(cfg, clear_trigger_tokens=1_500, clear_keep_last=1)
        script = [call("bash", command="cat f0.txt"), call("read_file", path="f1.txt"),
                  call("bash", command="cat f2.txt"), call("finish", summary="done")]
        a = Agent(ScriptedModel(script), _workspace(), cfg, clock=SimClock())
        res = a.run("run")
        return a, res

    def test_command_output_is_archived_with_a_pointer(self):
        a, res = self._run(_cfg().with_("archive_cleared"))
        first = [m for m in a.messages if m.role == "tool" and m.name == "bash"][0]
        self.assertTrue(first.content.startswith("[cleared to save context"))
        self.assertIn(".harness/archive/bash_1.txt", first.content)
        self.assertIn("MARKER-0", (a.workspace / first.meta["archive"]).read_text())
        self.assertEqual(res.stats.get("archived"), 1)

    def test_archive_is_crash_safe_and_never_overwrites(self):
        from harness.atomic import TMP_SUFFIX
        cfg = dataclasses.replace(_cfg().with_("archive_cleared"), clear_trigger_tokens=1_500, clear_keep_last=1)
        ws = _workspace()
        arch = ws / ".harness" / "archive"
        arch.mkdir(parents=True)
        (arch / "bash_2.txt").write_text("OLDER ARCHIVE")
        (arch / (".bash_9.txt" + TMP_SUFFIX)).write_text("left by a crash")  # not counted
        script = [call("bash", command="cat f0.txt"), call("read_file", path="f1.txt"),
                  call("bash", command="cat f2.txt"), call("finish", summary="done")]
        a = Agent(ScriptedModel(script), ws, cfg, clock=SimClock())
        a.run("run")
        first = [m for m in a.messages if m.role == "tool" and m.name == "bash"][0]
        self.assertEqual((arch / "bash_2.txt").read_text(), "OLDER ARCHIVE")
        self.assertIn("MARKER-0", (a.workspace / first.meta["archive"]).read_text())
        self.assertNotEqual(first.meta["archive"], ".harness/archive/bash_2.txt")
        self.assertFalse([x for x in arch.iterdir() if x.name.startswith(".") and x.name != ".bash_9.txt" + TMP_SUFFIX])

    def test_exploration_output_is_not_archived(self):
        a, _ = self._run(_cfg().with_("archive_cleared"))
        read = [m for m in a.messages if m.role == "tool" and m.name == "read_file"][0]
        self.assertIn("Re-run the call", read.content)
        self.assertNotIn("archive", read.meta)

    def test_off_by_default_and_wording_unchanged(self):
        self.assertFalse(HarnessConfig.full().on("archive_cleared"))
        a, res = self._run(_cfg())
        first = [m for m in a.messages if m.role == "tool" and m.name == "bash"][0]
        self.assertIn("Re-run the call if you need it again.]", first.content)
        self.assertNotIn("archived", res.stats)


class BatchedClearingTest(unittest.TestCase):
    def _agent(self, script, at_least):
        cfg = _cfg(clear_trigger_tokens=100_000).with_("episode_eviction", "batched_clearing")
        cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.episode_trigger_tokens": 1_000,
                                              "context.clear_at_least": at_least,
                                              "context.evict_requires_use": False})  # batching under the plain rule
        return Agent(ScriptedModel(script), _workspace(), cfg, clock=SimClock())

    def test_waits_until_enough_is_spent(self):
        from harness import tokens
        one = tokens.count((_workspace() / "f0.txt").read_text())
        a = self._agent([call("read_file", path="f0.txt"), call("note", text="a"),
                         call("read_file", path="f1.txt"), call("note", text="b"),
                         call("read_file", path="f2.txt"), call("finish", summary="done")], at_least=int(one * 1.5))
        res = a.run("read")
        reads = [m for m in a.messages if m.role == "tool" and m.name == "read_file"]
        self.assertTrue(reads[0].content.startswith("[evicted after use"))  # evicted together with f1
        self.assertTrue(reads[1].content.startswith("[evicted after use"))
        self.assertEqual(res.stats.get("evictions"), 1)
        self.assertGreater(res.stats.get("clears_skipped", 0), 0)

    def test_small_gain_is_skipped(self):
        a = self._agent([call("read_file", path="f0.txt"), call("note", text="a"),
                         call("read_file", path="f1.txt"), call("finish", summary="done")], at_least=10**9)
        res = a.run("read")
        self.assertIn("MARKER-0", [m for m in a.messages if m.name == "read_file"][0].content)
        self.assertNotIn("evictions", res.stats)

    def test_clear_before_compact_is_never_skipped(self):
        cfg = _cfg().with_("batched_clearing")
        cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.clear_at_least": 10**9})
        res = Agent(ScriptedModel(_reads(6)), _workspace(), cfg, clock=SimClock()).run("read all")
        self.assertGreater(res.stats["clears"], 0)
        self.assertEqual(res.stats["compactions"], 0)

    def test_off_by_default(self):
        self.assertFalse(HarnessConfig.full().on("batched_clearing"))


class CacheBreakAttributionTest(unittest.TestCase):
    def _req(self, msgs, system="S"):
        from harness.types import Message, ModelRequest
        return ModelRequest(system=system, messages=[Message(*m) for m in msgs], tools=[])

    def test_append_is_not_a_break_and_edit_is(self):
        from harness.cache import CacheSimulator
        c = CacheSimulator()
        c.account(self._req([("user", "task " * 50)]))
        c.account(self._req([("user", "task " * 50), ("assistant", "ok " * 50)]))
        self.assertEqual(c.breaks, {})
        u = c.account(self._req([("user", "edited " * 50), ("assistant", "ok " * 50)]))
        self.assertIn("user", c.breaks)
        self.assertEqual(c.breaks["user"], u.cache_write_tokens)

    def test_system_change_is_attributed(self):
        from harness.cache import CacheSimulator
        c = CacheSimulator()
        c.account(self._req([("user", "x " * 50)]))
        c.account(self._req([("user", "x " * 50)], system="S2"))
        self.assertIn("system", c.breaks)


class ContextResetTest(unittest.TestCase):
    def _cfg(self, **extra):
        cfg = _cfg().without("clear_old_tool_results").with_("context_reset")
        return dataclasses.replace(cfg, extra={**cfg.extra, **extra})

    def test_no_summary_call_and_log_kept(self):
        model = ScriptedModel([call("note", text="f0 has MARKER-0")] + _reads(6), compact_text="SUMMARY")
        a = Agent(model, _workspace(), self._cfg(), clock=SimClock())
        res = a.run("read all")
        self.assertGreater(res.stats["compactions"], 0)
        self.assertGreater(res.stats.get("resets", 0), 0)
        self.assertFalse([r for r in model.requests if r.purpose == "compact"])  # no model summary
        head = a.messages[0].content
        self.assertIn("Earlier context was discarded", head)
        self.assertIn('read_file({"path": "f0.txt"}) -> ok', head)
        self.assertIn("MARKER-0", head)  # from the notes, kept exactly
        self.assertNotIn("SUMMARY", head)

    def test_nolog_variant(self):
        a = Agent(ScriptedModel(_reads(6)), _workspace(), self._cfg(**{"context.reset_log": False}), clock=SimClock())
        a.run("read all")
        self.assertNotIn("Tool calls made so far", a.messages[0].content)

    def test_failed_calls_are_marked(self):
        from harness.context.manager import action_log
        a = Agent(ScriptedModel([call("read_file", path="nope.txt"), call("finish", summary="x")]),
                  _workspace(), self._cfg(), clock=SimClock())
        a.run("x")
        self.assertIn("FAILED", action_log(a, len(a.messages)))

    def test_off_by_default(self):
        self.assertFalse(HarnessConfig.full().on("context_reset"))


class EvictRequiresUseTest(unittest.TestCase):
    def test_only_results_an_action_used_are_evicted(self):
        cfg = _cfg(clear_trigger_tokens=100_000).with_("episode_eviction")
        cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.episode_trigger_tokens": 1_000,
                                              "context.evict_requires_use": True})
        script = [call("read_file", path="f0.txt"), call("read_file", path="f1.txt"),
                  call("note", text="f1 ends with MARKER-1"), call("read_file", path="f2.txt"),
                  call("finish", summary="done")]
        a = Agent(ScriptedModel(script), _workspace(), cfg, clock=SimClock())
        a.run("read")
        reads = [m for m in a.messages if m.role == "tool" and m.name == "read_file"]
        self.assertIn("MARKER-0", reads[0].content)                     # never used: kept
        self.assertTrue(reads[1].content.startswith("[evicted after use"))  # MARKER-1 went into a note

    def test_default_requires_use(self):
        from harness.context.flags import DEFAULTS
        self.assertTrue(DEFAULTS["evict_requires_use"])


class EvictCommonIdentsTest(unittest.TestCase):
    """An identifier shared by many results (a header, a config path) is no evidence that a note used one."""

    def _run(self, common_min):
        ws = _workspace(n_files=5)
        for p in ws.glob("f*.txt"):
            p.write_text("Applies to config/shared_conf.yaml\n" + p.read_text())
        cfg = _cfg(clear_trigger_tokens=100_000).with_("episode_eviction")
        cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.episode_trigger_tokens": 1_000,
                                              "context.evict_requires_use": True,
                                              "context.evict_common_min": common_min})
        script = [call("read_file", path=f"f{i}.txt") for i in range(4)] + [
            call("note", text="config/shared_conf.yaml: f3 ends with MARKER-3"), call("read_file", path="f4.txt"),
            call("finish", summary="done")]
        a = Agent(ScriptedModel(script), ws, cfg, clock=SimClock())
        a.run("read")
        return [m for m in a.messages if m.role == "tool" and m.name == "read_file"]

    def test_shared_identifier_does_not_count(self):
        reads = self._run(common_min=4)
        self.assertIn("MARKER-0", reads[0].content)                     # only shared header matched: kept
        self.assertTrue(reads[3].content.startswith("[evicted after use"))  # MARKER-3 is its own: evicted

    def test_without_the_filter_the_header_fakes_a_use(self):
        reads = self._run(common_min=0)
        self.assertTrue(reads[0].content.startswith("[evicted after use"))


class EvictMaxAgeTest(unittest.TestCase):
    def test_unused_read_goes_after_max_age_actions(self):
        cfg = _cfg(clear_trigger_tokens=100_000).with_("episode_eviction")
        cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.episode_trigger_tokens": 1_000,
                                              "context.evict_requires_use": True, "context.evict_max_age": 2})
        script = [call("read_file", path="f0.txt"), call("note", text="first"), call("note", text="second"),
                  call("read_file", path="f1.txt"), call("finish", summary="done")]
        a = Agent(ScriptedModel(script), _workspace(), cfg, clock=SimClock())
        a.run("read")
        reads = [m for m in a.messages if m.role == "tool" and m.name == "read_file"]
        self.assertTrue(reads[0].content.startswith("[evicted after use"))
        self.assertEqual(a.stats.get("evict_by_age"), 1)
