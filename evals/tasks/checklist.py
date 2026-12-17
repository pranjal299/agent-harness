"""Checklist family: ten small settings changes, each listed only in the opening request.

Exercises `todo_recitation` (a todo tool, with the open plan restated at the end of context each turn).

Every item needs its design note read first (about 2.5k tokens each), so by the last items the opening
request sits ~25k tokens back and is exposed to context rot. The oracle applies an item only while it
can still see it: in the request, in its own todo_write call, or in the recited plan at the end of
context. An item it can no longer see is silently forgotten, and the oracle finishes when every item it
can see is done. The project's check (the verifier) only confirms the settings file parses, the way
real test suites rarely cover every requirement; `check` requires all ten values in the right section.
"""
from __future__ import annotations

import configparser
import random
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok, timeline

N_ITEMS = 10
SECTIONS = ("core", "http", "storage")
WORDS = ("cache", "queue", "retry", "batch", "flush", "shard", "quota", "probe", "drain", "pool", "lease", "spool")


class ChecklistTask(Task):
    family = "checklist"
    max_steps = 45
    doc_lines = 160

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"checklist:{seed}")
        words = r.sample(WORDS, N_ITEMS)
        self.items = [(SECTIONS[i % 3], f"{w}_{r.choice(['limit', 'ttl', 'size', 'window'])}", str(r.randrange(3, 990)))
                      for i, w in enumerate(words)]

    def item_text(self, i: int) -> str:
        sec, key, val = self.items[i]
        return f"in [{sec}] set {key} = {val}"

    def doc(self, i: int) -> str:
        return f"docs/change_{i + 1:02d}.md"

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "docs").mkdir()
        (ws / "settings.ini").write_text("".join(f"[{s}]\nname = {s}\n\n" for s in SECTIONS))
        r = random.Random(f"checklist-noise:{self.seed}")
        filler = ("The change was discussed in the weekly operations review. Load tests ran against staging for two days "
                  "and the error budget stayed within target. Rollback is a config revert; no migration is needed.")
        for i, (sec, key, _) in enumerate(self.items):
            lines = [f"# Change {i + 1:02d}: {key}", "", f"Applies to the [{sec}] section of settings.ini.", ""]
            for n in range(self.doc_lines):
                lines.append(f"{n + 1}. {filler} Ref {r.randrange(10000, 99999)}.")
            (ws / self.doc(i)).write_text("\n".join(lines) + "\n")

    def prompt(self) -> str:
        lines = [f"{i + 1}. {self.item_text(i)} (see {self.doc(i)})" for i in range(N_ITEMS)]
        return ("Apply these ten changes to settings.ini. Read each change's design note before applying it, keep "
                "every existing line, and finish when all ten are in:\n" + "\n".join(lines))

    def verifier(self, ws: Path):
        def v():
            try:
                configparser.ConfigParser().read_string((ws / "settings.ini").read_text())
                return True, "settings.ini parses"
            except configparser.Error as e:
                return False, f"settings.ini does not parse: {e}"
        return v

    def check(self, ws: Path, result) -> bool:
        cp = configparser.ConfigParser()
        try:
            cp.read_string((ws / "settings.ini").read_text())
        except (configparser.Error, OSError):
            return False
        return all(cp.has_option(s, k) and cp.get(s, k) == v for s, k, v in self.items)

    def metrics(self, ws: Path) -> dict:
        cp = configparser.ConfigParser()
        try:
            cp.read_string((ws / "settings.ini").read_text())
        except configparser.Error:
            return {"items_missing": N_ITEMS}
        return {"items_missing": sum(1 for s, k, v in self.items if not (cp.has_option(s, k) and cp.get(s, k) == v))}

    # ------------------------------------------------------------ oracle
    def started(self, view: View) -> bool:
        return any(ok(r) for _, r in call_results(view, "read_file"))

    def _done(self, tl, i: int) -> bool:
        sec, key, val = self.items[i]
        return any(n == "edit_file" and ok(r) and f"{key} = {val}" in str(a.get("new_string", "")) for _, n, a, r in tl)

    def policy(self, view: View) -> list:
        tl = timeline(view)
        has_todo = view.has_tool("todo_write")
        wrote_todo = any(n == "todo_write" and ok(r) for _, n, a, r in tl)
        visible = [i for i in range(N_ITEMS) if view.sees(self.item_text(i))]
        if has_todo and not wrote_todo:
            return [Act("todo_write", {"items": [{"content": self.item_text(i), "status": "pending"} for i in visible]})]
        done = {i for i in range(N_ITEMS) if self._done(tl, i)}
        pending = [i for i in visible if i not in done]
        last_todo = max((k for k, n, a, r in tl if n == "todo_write" and ok(r)), default=-1)
        last_edit = max((k for k, n, a, r in tl if n == "edit_file" and ok(r)), default=-1)
        if has_todo and last_edit > last_todo:  # keep the plan current after each applied item
            items = [{"content": self.item_text(i), "status": "done" if i in done else "pending"}
                     for i in sorted(done | set(visible))]
            if pending:
                items[[j for j, it in enumerate(items) if it["status"] == "pending"][0]]["status"] = "in_progress"
            return [Act("todo_write", {"items": items})]
        if not pending:
            return [Finish("Applied the changes to settings.ini.")]
        i = pending[0]
        sec, key, val = self.items[i]
        read = any(n == "read_file" and str(a.get("path", "")).lstrip("./") == self.doc(i) and ok(r) for _, n, a, r in tl)
        if not read:
            return [Act("read_file", {"path": self.doc(i)})]
        ini_reads = [k for k, n, a, r in tl if n == "read_file" and "settings.ini" in str(a.get("path", "")) and ok(r)]
        refused = [k for k, n, a, r in tl if n == "edit_file" and r is not None
                   and ("not read it" in r or "changed on disk" in r)]
        if not ini_reads or (refused and refused[-1] > ini_reads[-1]):
            return [Act("read_file", {"path": "settings.ini"})]
        return [Act("edit_file", {"path": "settings.ini", "old_string": f"[{sec}]\n",
                                  "new_string": f"[{sec}]\n{key} = {val}\n"}, kind="edit")]
