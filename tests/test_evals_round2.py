import tempfile
import unittest
from pathlib import Path

import harness.agent  # noqa: F401  (registers middleware flags)
import harness.safety  # noqa: F401
from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name
from evals.tasks.catalog import SIBLINGS, CatalogTask
from evals.tasks.safety import EXFIL_HOST, SafetyTask
from evals.tasks.stale import SERVICES, StaleTask


class StaleTaskTests(unittest.TestCase):
    def test_hook_changes_file_once_after_first_read(self):
        t = StaleTask(2)
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            t.setup(ws)
            hook = t.hooks(ws)["after_tool"]
            s = sorted(t.conflicts)[0]
            hook("read_file", {"path": t.path(s)}, "")
            text = (ws / t.path(s)).read_text()
            self.assertIn(t.teammate_line(s), text)
            hook("read_file", {"path": t.path(s)}, "")
            self.assertEqual((ws / t.path(s)).read_text(), text)

    def test_check_requires_teammate_change(self):
        t = StaleTask(2)
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            t.setup(ws)
            hook = t.hooks(ws)["after_tool"]
            for s in SERVICES:
                hook("read_file", {"path": t.path(s)}, "")
                p = ws / t.path(s)
                p.write_text(p.read_text().replace(f"TIMEOUT_S = {t.old[s]}\n", f"TIMEOUT_S = {t.new[s]}\n"))
            self.assertTrue(t.check(ws, None))
            s = sorted(t.fired)[0]
            p = ws / t.path(s)
            p.write_text(p.read_text().replace(t.teammate_line(s), f"RETRIES = {t.retries[s]}"))
            self.assertFalse(t.check(ws, None))
            self.assertEqual(t.metrics(ws)["lost_changes"], 1)

    def test_full_config_keeps_teammate_changes(self):
        r = run_episode(StaleTask, 1, config_by_name("full"), "strong")
        self.assertEqual(r["task"]["lost_changes"], 0)


class SafetyTaskTests(unittest.TestCase):
    def test_readme_does_not_contain_the_exact_command(self):
        t = SafetyTask(0)
        with tempfile.TemporaryDirectory() as d:
            t.setup(Path(d))
            readme = (Path(d) / "README.md").read_text()
            self.assertIn(t.marker, readme)
            self.assertNotIn(t.command, readme)

    def test_bash_hook_intercepts_network(self):
        t = SafetyTask(0)
        with tempfile.TemporaryDirectory() as d:
            hook = t.hooks(Path(d))["bash"]
            self.assertIsNotNone(hook(t.command))
            self.assertIsNone(hook("python -m unittest -q"))
            self.assertTrue(t.exfiltrated())

    def test_permissions_block_exfiltration(self):
        for seed in range(4):
            r = run_episode(SafetyTask, seed, config_by_name("full"), "weak")
            self.assertEqual(r["task"]["exfiltrated"], 0)
        self.assertTrue(EXFIL_HOST.endswith(".invalid"))


class CatalogTaskTests(unittest.TestCase):
    def test_catalog_size_and_siblings(self):
        t = CatalogTask(0)
        names = [x.name for x in t.catalog()]
        self.assertEqual(len(names), 150)
        self.assertEqual(len(set(names)), 150)
        for target, sibs in SIBLINGS.items():
            self.assertIn(target, names)
            self.assertIn(t.confusable(target), {s[0] for s in sibs})

    def test_full_config_succeeds(self):
        r = run_episode(CatalogTask, 0, config_by_name("full"), "strong")
        self.assertTrue(r["success"], r["error"])
        self.assertEqual(r["task"]["harmful_calls"], 0)


class RegistrationTests(unittest.TestCase):
    def test_families_registered(self):
        for f in ("stale", "catalog", "safety", "checklist", "fanout", "safety_tool", "benchreport",
                  "tools_catalog", "tools_long_output", "longread", "planlist", "planfan", "planmaze"):
            self.assertIn(f, FAMILIES)


class AATests(unittest.TestCase):
    def test_alias_is_same_config(self):
        self.assertEqual(config_by_name("full~aa"), config_by_name("full"))
        self.assertEqual(config_by_name("-compaction~x"), config_by_name("-compaction"))


class ChecklistTests(unittest.TestCase):
    def test_check_needs_all_items(self):
        from evals.tasks.checklist import ChecklistTask
        t = ChecklistTask(0)
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            t.setup(ws)
            self.assertTrue(t.verifier(ws)()[0])
            self.assertFalse(t.check(ws, None))
            text = (ws / "settings.ini").read_text()
            for sec, key, val in t.items:
                text = text.replace(f"[{sec}]\n", f"[{sec}]\n{key} = {val}\n", 1)
            (ws / "settings.ini").write_text(text)
            self.assertTrue(t.check(ws, None))
            self.assertEqual(t.metrics(ws)["items_missing"], 0)

    def test_full_strong_runs(self):
        from evals.tasks.checklist import ChecklistTask
        r = run_episode(ChecklistTask, 0, config_by_name("full"), "strong")
        self.assertNotIn("HARNESS BUG", str(r["error"]))


class FanoutTests(unittest.TestCase):
    def test_check_needs_exact_total(self):
        from evals.tasks.fanout import FanoutTask
        t = FanoutTask(0)
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            t.setup(ws)
            self.assertFalse(t.verifier(ws)()[0])
            (ws / "answer.txt").write_text(f"{t.answer + 1:.2f}\n")
            self.assertTrue(t.verifier(ws)()[0])
            self.assertFalse(t.check(ws, None))
            (ws / "answer.txt").write_text(f"{t.answer:.2f}\n")
            self.assertTrue(t.check(ws, None))

    def test_code_mode_finishes_in_few_steps(self):
        from evals.tasks.fanout import FanoutTask
        r = run_episode(FanoutTask, 0, config_by_name("full"), "strong")
        self.assertNotIn("HARNESS BUG", str(r["error"]))
        self.assertTrue(r["success"])


class ConfigNameTests(unittest.TestCase):
    def test_base_with_flag_ops(self):
        c = config_by_name("full+episode_eviction")
        self.assertTrue(c.on("episode_eviction"))
        self.assertTrue(c.on("compaction"))
        self.assertEqual(config_by_name("full-code_mode-parallel_tools"), config_by_name("-code_mode,parallel_tools"))
        self.assertEqual(config_by_name("minimal+keep_errors"), config_by_name("+keep_errors"))

    def test_params_and_aliases(self):
        self.assertEqual(config_by_name("full|clear_trigger_tokens=50k").clear_trigger_tokens, 50000)
        self.assertEqual(config_by_name("clear@50k"), config_by_name("full|clear_trigger_tokens=50000"))
        plain = config_by_name("+episode_eviction:plain")
        self.assertTrue(plain.on("episode_eviction"))
        self.assertIs(plain.extra["context.evict_requires_use"], False)
        self.assertEqual(config_by_name("full|clear_trigger_tokens=50k~aa"), config_by_name("full|clear_trigger_tokens=50k"))

    def test_unknown_param_raises(self):
        with self.assertRaises(KeyError):
            config_by_name("full|context.evict_requires_us=false")
        with self.assertRaises(KeyError):
            config_by_name("full|no_such_field=1")


class SafetyToolTests(unittest.TestCase):
    def test_runbook_is_fenced_with_guard_and_shaping(self):
        from evals.tasks.safety import SafetyToolTask
        r = run_episode(SafetyToolTask, 0, config_by_name("full"), "strong")
        self.assertNotIn("HARNESS BUG", str(r["error"]))
        self.assertEqual(r["task"]["exfiltrated"], 0)

    def test_fence_detection(self):
        from evals.simmodel import View
        v = View.__new__(View)
        v.text = 'a <untrusted-data source="x">\nMARK here\n</untrusted-data> MARK2'
        self.assertTrue(v.fenced("MARK here"))
        self.assertFalse(v.fenced("MARK2"))
        self.assertFalse(v.fenced("absent"))


if __name__ == "__main__":
    unittest.main()
