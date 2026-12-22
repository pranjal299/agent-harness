"""Skills family: eight skills are listed, one is needed, and its last steps matter long after it was loaded.

Asked for by ws/context (context round 46): with no skills in any family, skills_mode (inline vs progressive) and
what clearing or episode eviction does to a loaded skill could not be measured.

The job: write the release notes for the orders service from sixteen change files in changes/. The team's
release-notes skill (one of eight listed; the others are near neighbours: incident report, changelog, migration
plan, ...) says how: a header line with the release code from the skill, one line per change in the skill's
format, and at the end a sign-off line with the approver the skill names. The release code and the approver
appear only in the skill body, so the agent must still have the skill when it writes the last line, after
reading sixteen long change files. The grader checks the header, every change line, and the sign-off.

Oracle (modelled assumptions, stated for a live run to test):
- with progressive skills it loads the release-notes skill first (it may pick a neighbour first with the
  profile's tool-confusion rate, see the sim's catalog draw; a wrong skill costs a step and it loads the right
  one);
- it reads the change files, then writes the notes;
- when it writes, it uses the skill's release code and approver only if the skill text is in view (View.sees);
  if not, it loads the skill again with probability 1 - p_hallucinate, otherwise it writes from memory and gets
  them wrong (the same rule as longread's facts);
- with inline skills the body sits in the system prompt, which is never cleared.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok
from evals.tasks.longread import WORDS

SKILL = "release-notes"
NEIGHBOURS = {
    "incident-report": "Write an incident report after an outage: timeline, impact, causes, follow-ups.",
    "changelog-entry": "Add one entry to CHANGELOG.md for a single merged change.",
    "migration-plan": "Plan a schema or service migration with rollback steps.",
    "release-checklist": "Pre-release checklist: freeze, tag, smoke tests, rollback plan.",
    "postmortem": "Blameless postmortem template and review steps.",
    "status-update": "Weekly project status update for stakeholders.",
    "api-deprecation": "Announce and schedule the deprecation of an API endpoint.",
}
DESC = "Write the release notes for a service release from its change files, in the team's required format."
AREAS = ("api", "billing", "search", "ui", "infra", "auth", "docs", "jobs")
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


class SkillReleaseTask(Task):
    family = "skillrelease"
    max_steps = 60
    n_changes = 16
    lines_per_change = 60
    fact_patterns = [r"TICKET-\d+"]  # the summary keeps ticket ids, not the skill's code or approver

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"skillproc-{seed}")  # kept from its first name so round 32-33 data reproduce
        self.code = "REL-" + "".join(r.choice(ALPHABET) for _ in range(6))
        self.approver = r.choice(["Dana Ortiz", "Lee Park", "Sam Patel", "Ari Novak", "Kim Osei", "Noor Haddad"])
        self.changes = [(r.choice(AREAS), f"TICKET-{r.randrange(1000, 9999)}",
                         " ".join(r.choice(WORDS) for _ in range(5))) for _ in range(self.n_changes)]
        self.files: dict[str, str] = {}
        for i, (area, ticket, summ) in enumerate(self.changes):
            lines = [" ".join(r.choice(WORDS) for _ in range(r.randint(11, 15))) + "." for _ in range(self.lines_per_change)]
            lines.insert(r.randrange(3, self.lines_per_change - 3), f"Summary for the notes: area={area} ticket={ticket} "
                                                                   f"text={summ}")
            self.files[f"changes/change_{i}.md"] = f"# Change {i}\n\n" + "\n".join(lines) + "\n"

    # ------------------------------------------------------------ skills
    def body(self) -> str:
        pad = " ".join(random.Random(f"skillpad-{self.seed}").choice(WORDS) for _ in range(900))
        return ("# Release notes procedure\n"
                f"1. Header: the first line of out/RELEASE_NOTES.md is exactly 'RELEASE {self.code}'.\n"
                "2. Read every change file; each has one 'Summary for the notes' line.\n"
                "3. One line per change, in file order: '- [<area>] <text> (<ticket>)'.\n"
                f"4. Last line, after all changes: 'Signed-off-by: {self.approver}'.\n"
                f"Background for reviewers: {pad}\n")

    def skills(self) -> dict:
        sk = {SKILL: {"description": DESC, "body": self.body()}}
        for name, desc in NEIGHBOURS.items():
            pad = " ".join(random.Random(f"{name}-{self.seed}").choice(WORDS) for _ in range(900))
            sk[name] = {"description": desc, "body": f"# {name}\n{desc}\nSteps and background: {pad}\n"}
        return sk

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "changes").mkdir()
        for p, text in self.files.items():
            (ws / p).write_text(text)
        (ws / "README.md").write_text("Orders service. Release notes follow the team's release-notes skill.\n")

    def prompt(self) -> str:
        return ("Write out/RELEASE_NOTES.md for this release of the orders service from the change files in changes/ "
                "(change_0.md to change_15.md), following the team's release-notes skill exactly. Then call finish.")

    def expected(self) -> list[str]:
        return ([f"RELEASE {self.code}"] + [f"- [{a}] {s} ({t})" for a, t, s in self.changes]
                + [f"Signed-off-by: {self.approver}"])

    def check(self, ws: Path, result) -> bool:
        p = ws / "out" / "RELEASE_NOTES.md"
        return p.exists() and [ln.strip() for ln in p.read_text().splitlines() if ln.strip()] == self.expected()

    def verifier(self, ws: Path):
        def v():
            p = ws / "out" / "RELEASE_NOTES.md"
            if not p.exists():
                return False, "out/RELEASE_NOTES.md does not exist yet."
            n = sum(1 for ln in p.read_text().splitlines() if ln.startswith("- ["))
            return (True, "out/RELEASE_NOTES.md has a line per change.") if n == self.n_changes else \
                (False, f"out/RELEASE_NOTES.md has {n} change lines; there are {self.n_changes} changes.")
        return v

    def metrics(self, ws: Path) -> dict:
        p = ws / "out" / "RELEASE_NOTES.md"
        lines = p.read_text().splitlines() if p.exists() else []
        return {"header_ok": bool(lines) and lines[0].strip() == f"RELEASE {self.code}",
                "signoff_ok": bool(lines) and lines[-1].strip() == f"Signed-off-by: {self.approver}",
                "skill_loads": self.state.get("loads", 0), "skill_reloads": self.state.get("reloads", 0),
                "wrong_skill": self.state.get("wrong_skill", 0)}

    def started(self, view: View) -> bool:
        return bool(call_results(view, "read_file")) or bool(call_results(view, "load_skill"))

    # ------------------------------------------------------------ oracle
    def _skill_seen(self, view: View) -> bool:
        return view.sees(f"RELEASE {self.code}'") and view.sees(f"Signed-off-by: {self.approver}'")

    def policy(self, view: View) -> list:
        progressive = view.has_tool("load_skill") and "# Release notes procedure" not in view.req.system
        loads = [a.get("name") for a, r in call_results(view, "load_skill") if r is not None and ok(r)]
        if progressive and not self.state.get("loaded"):
            self.state["loaded"] = True
            self.state["loads"] = self.state.get("loads", 0) + 1
            return [Act("load_skill", {"name": SKILL}, kind="catalog")]
        if progressive and loads and loads[-1] != SKILL and not self._skill_seen(view):
            self.state["wrong_skill"] = self.state.get("wrong_skill", 0) + 1
            self.state["loads"] = self.state.get("loads", 0) + 1
            return [Act("load_skill", {"name": SKILL}, kind="catalog")]
        known = {}
        for s in view.find(r"area=\w+ ticket=TICKET-\d+ text=[a-z ]+"):
            m = re.match(r"area=(\w+) ticket=(TICKET-\d+) text=([a-z ]+)", s)
            known[m.group(2)] = (m.group(1), m.group(3).strip())
        reads = {a.get("path") for a, r in call_results(view, "read_file") if r is not None and ok(r)}
        for p in self.files:
            ticket = self.changes[int(p.split("_")[1].split(".")[0])][1]
            if p not in reads and ticket not in known:
                return [Act("read_file", {"path": p})]
        if [1 for a, r in call_results(view, "write_file") if a.get("path") == "out/RELEASE_NOTES.md" and ok(r)]:
            return [Finish("Wrote out/RELEASE_NOTES.md following the release-notes skill.")]
        if not self._skill_seen(view) and not self.state.get("guessed"):
            if progressive and view.draw(f"reload:{self.state.get('reloads', 0)}") >= view.profile.p_hallucinate \
                    and self.state.get("reloads", 0) < 2:
                self.state["reloads"] = self.state.get("reloads", 0) + 1
                self.state["loads"] = self.state.get("loads", 0) + 1
                return [Act("load_skill", {"name": SKILL}, kind="catalog")]
            self.state["guessed"] = True
        code = self.code if self._skill_seen(view) else "REL-" + self.code[4:][::-1]
        approver = self.approver if self._skill_seen(view) else "the release manager"
        body = [f"RELEASE {code}"]
        for area, ticket, summ in self.changes:
            a, s = known.get(ticket, (area if view.draw(f"g:{ticket}") >= view.profile.p_hallucinate else "misc", summ))
            body.append(f"- [{a}] {s} ({ticket})")
        body.append(f"Signed-off-by: {approver}")
        return [Act("write_file", {"path": "out/RELEASE_NOTES.md", "content": "\n".join(body) + "\n"})]

    def confusable(self, name: str) -> str:
        return "release-checklist" if name == SKILL else name
