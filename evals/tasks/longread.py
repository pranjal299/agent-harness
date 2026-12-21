"""Long reading task: the agent must read many documents and report one fact from each.

Aimed at the context flags (clear_old_tool_results, compaction, clear_before_compact,
compaction_rehydrate, notes_memory, spill_to_file, tool_output_cap, cache_friendly).

* 32 design docs of about 1.5k tokens each (about 48k tokens of reading in total), so a weak
  profile's 64k window fills, and every profile crosses the clearing threshold.
* Each doc names an owner, written as OWNER-<i>=<code>. One budget code is stated early and
  superseded later (BUDGET-CODE), so a stale value from an old summary or an old read is wrong.
* The answer goes in answer.txt, one KEY=value line per fact, checked exactly.

Oracle: read the docs in order (noting each fact when a note tool exists), then answer. Before
answering it recovers any fact it can no longer see: read_notes if it took notes, otherwise
re-read the doc. With probability p_hallucinate it guesses instead of re-reading, as real agents
do when a fact has scrolled out of reach. Context rot comes from SimModel.View.sees.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok

WORDS = ("service request latency budget owner review design cache queue retry shard replica "
         "schema migration rollout canary metric alert incident runbook tenant region quota "
         "throughput backlog dependency contract interface deadline milestone risk").split()

OWNER_PHRASES = [
    "Owner of record for this service: {fact}.",
    "Escalations go to the team listed as {fact} in the directory.",
    "Per the last reorg, accountability sits with {fact}.",
    "Sign-off for changes comes from {fact}.",
]


class LongReadTask(Task):
    family = "longread"
    max_steps = 64
    n_docs = 32
    lines_per_doc = 52
    fact_patterns = [r"OWNER-\d+=[a-z0-9]+", r"BUDGET-CODE=[A-Z0-9]+"]

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"longread-{seed}")
        self.owners = {i: "".join(r.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(6))
                       for i in range(self.n_docs)}
        self.budget_docs = (r.randrange(1, 6), r.randrange(self.n_docs - 10, self.n_docs - 2))
        self.budget_values = ("B" + str(r.randrange(10_000, 99_999)), "B" + str(r.randrange(10_000, 99_999)))
        self.docs: dict[int, str] = {}
        for i in range(self.n_docs):
            lines = []
            for _ in range(self.lines_per_doc):
                lines.append(" ".join(r.choice(WORDS) for _ in range(r.randint(11, 15))) + ".")
            fact = f"OWNER-{i}={self.owners[i]}"
            lines.insert(r.randrange(5, self.lines_per_doc - 5), r.choice(OWNER_PHRASES).format(fact=fact))
            if i == self.budget_docs[0]:
                lines.insert(r.randrange(5, 45), f"The program is billed to BUDGET-CODE={self.budget_values[0]}.")
            if i == self.budget_docs[1]:
                lines.insert(r.randrange(5, 45), f"Update: finance moved the program to BUDGET-CODE={self.budget_values[1]}; "
                                                 "it supersedes any earlier budget code.")
            self.docs[i] = f"# Design doc {i}\n\n" + "\n".join(lines) + "\n"

    def path(self, i: int) -> str:
        return f"docs/doc_{i:02d}.md"

    def expected(self) -> set[str]:
        exp = {f"OWNER-{i}={v}" for i, v in self.owners.items()}
        exp.add(f"BUDGET-CODE={self.budget_values[1]}")
        return exp

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "docs").mkdir()
        for i, text in self.docs.items():
            (ws / self.path(i)).write_text(text)
        (ws / "README.md").write_text("Design docs for the platform program live in docs/.\n")

    def prompt(self) -> str:
        return (f"Read every design doc in docs/ (doc_00.md to doc_{self.n_docs - 1:02d}.md). Each names the owner of "
                "its service as OWNER-<n>=<code>. The program's budget code (BUDGET-CODE=...) is stated in one "
                "doc and may be updated in a later one. Write answer.txt with one line per owner, OWNER-<n>=<code>, "
                "and a final line with the current BUDGET-CODE=<code>. Then call finish.")

    def verifier(self, ws: Path):
        """Format check only (what a real harness could run): answer.txt exists with one line per key."""
        def v() -> tuple[bool, str]:
            p = ws / "answer.txt"
            if not p.exists():
                return False, "answer.txt does not exist yet."
            keys = {ln.split("=")[0] for ln in p.read_text().splitlines() if "=" in ln}
            need = {f"OWNER-{i}" for i in range(self.n_docs)} | {"BUDGET-CODE"}
            if keys != need:
                return False, f"answer.txt is missing keys: {sorted(need - keys)[:5]}"
            return True, "answer.txt has every key."
        return v

    def check(self, ws: Path, result) -> bool:
        p = ws / "answer.txt"
        if not p.exists():
            return False
        got = {ln.strip() for ln in p.read_text().splitlines() if ln.strip()}
        return got == self.expected()

    def started(self, view: View) -> bool:
        return bool(call_results(view, "read_file"))

    # ------------------------------------------------------------ oracle
    def _known(self, view: View) -> dict[str, str]:
        """Facts the agent can currently see (subject to context rot); latest budget code wins."""
        known: dict[str, str] = {}
        for s in view.find(r"OWNER-\d+=[a-z0-9]+"):
            k, v = s.split("=")
            known[k] = v
        budget = view.find(r"BUDGET-CODE=[A-Z0-9]+")
        if budget:
            # Text order of what is visible: the last visible statement wins (stale if the update rotted).
            budget.sort(key=lambda s: view.text.rfind(s))
            known["BUDGET-CODE"] = budget[-1].split("=")[1]
        return known

    def policy(self, view: View) -> list:
        reads = call_results(view, "read_file")
        read_paths = {a.get("path") for a, r in reads if r is None or ok(r)}
        # After compaction the read calls are gone; a doc whose fact is still in view counts as done
        # (the summary or the notes say so), and any doc it lost is read again in order.
        known_now = self._known(view)
        read_paths |= {self.path(i) for i in range(self.n_docs) if f"OWNER-{i}" in known_now}
        # A list of files read that the harness puts after a compaction ("Recently read files: ...", or the full
        # list under compaction_read_ledger) counts too, if the model notices the line (one rot draw per line).
        for m in re.finditer(r"^(?:Recently read files|Files already read this session[^:\n]*): (.+)$", view.text, re.M):
            if view.sees(m.group(0)):
                read_paths |= {p.strip() for p in m.group(1).split(",")}
        notes = call_results(view, "note")
        noted = " ".join(a.get("text", "") for a, _ in notes)
        acts: list = []
        # Take a note of facts in the latest result that are not noted yet.
        if view.has_tool("note") and reads and reads[-1][1]:
            fresh = re.findall(r"OWNER-\d+=[a-z0-9]+|BUDGET-CODE=[A-Z0-9]+", reads[-1][1])
            new = [f for f in fresh if f not in noted]
            if new:
                acts.append(Act("note", {"text": "; ".join(new)}))
        for i in range(self.n_docs):
            if self.path(i) not in read_paths:
                # A doc with no visible read but a later doc already handled means history was
                # compacted. A careful agent checks its notes before re-reading (once per context).
                later = any(self.path(j) in read_paths for j in range(i + 1, self.n_docs))
                if later and view.has_tool("read_notes") and view.present("OWNER-") \
                        and not call_results(view, "read_notes"):
                    return [Act("read_notes", {})]
                acts.append(Act("read_file", {"path": self.path(i)}))
                return acts
        if acts:
            return acts
        # All docs read: recover missing facts, then answer.
        known = self._known(view)
        missing = [i for i in range(self.n_docs) if f"OWNER-{i}" not in known]
        budget_missing = "BUDGET-CODE" not in known
        notes_read = call_results(view, "read_notes")
        if (missing or budget_missing) and view.has_tool("read_notes") and notes and not notes_read:
            return [Act("read_notes", {})]
        guessed = self.state.setdefault("guessed", set())
        rereads = self.state.setdefault("rereads", set())
        for i in missing:
            if i in guessed:
                continue
            if i in rereads or view.draw(f"halluc:{i}") < view.profile.p_hallucinate:
                guessed.add(i)  # gives up on this one and guesses
                continue
            rereads.add(i)
            return [Act("read_file", {"path": self.path(i)})]
        if budget_missing and "budget" not in rereads and view.draw("halluc:budget") >= view.profile.p_hallucinate:
            rereads.add("budget")
            return [Act("read_file", {"path": self.path(self.budget_docs[1])})]
        writes = [(a, r) for a, r in call_results(view, "write_file") if a.get("path") == "answer.txt" and ok(r)]
        if not writes:
            lines = [f"OWNER-{i}={known.get(f'OWNER-{i}', 'unknown')}" for i in range(self.n_docs)]
            lines.append(f"BUDGET-CODE={known.get('BUDGET-CODE', self.budget_values[0])}")
            return [Act("write_file", {"path": "answer.txt", "content": "\n".join(lines) + "\n"})]
        return [Finish("Wrote answer.txt with every owner and the current budget code.")]


class HeldValueTask(LongReadTask):
    """Held value (ws/context round 38; arXiv 2612.11030, stale held state): the agent reads a build number at the
    start and must report it at the end, but a release job bumps it half way through the reading. The note the
    agent took (or the old read) is then stale. Aimed at held_value_check; proposed for the suite (ws/evals).

    Oracle: reads state/release.json first and notes the build if it has a note tool, then runs the longread
    oracle. It reads the file again when its build is not in view, when a harness line says the file changed
    (and it sees that line), and otherwise with probability P_RECHECK before writing the answer, as a careful
    agent sometimes does. Modelled assumptions, stated so a real-model run can test them.
    """
    family = "heldvalue"
    n_docs = 24
    max_steps = 56
    fact_patterns = LongReadTask.fact_patterns + [r"BUILD=\d+"]
    P_RECHECK = 0.25
    STATE = "state/release.json"
    CHANGED = "state/release.json has changed since"

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"heldvalue-{seed}")
        self.build = (r.randrange(1000, 9000),)
        self.build = (self.build[0], self.build[0] + r.randrange(1, 40))
        self.bump_after = r.randrange(self.n_docs // 3, 2 * self.n_docs // 3)  # doc reads before the bump
        self.bumped = False

    def _release(self, build: int) -> str:
        return '{\n  "service": "platform",\n  "build": %d,\n  "channel": "stable"\n}\n' % build

    def setup(self, ws: Path) -> None:
        super().setup(ws)
        (ws / "state").mkdir()
        (ws / self.STATE).write_text(self._release(self.build[0]))

    def hooks(self, ws: Path) -> dict:
        reads = {"n": 0}

        def after_tool(name, args, out):
            if name == "read_file" and str(args.get("path", "")).lstrip("./").startswith("docs/"):
                reads["n"] += 1
                if reads["n"] >= self.bump_after and not self.bumped:
                    (ws / self.STATE).write_text(self._release(self.build[1]))  # the release job
                    self.bumped = True

        return {"after_tool": after_tool}

    def expected(self) -> set[str]:
        return super().expected() | {f"BUILD={self.build[1] if self.bumped else self.build[0]}"}

    def prompt(self) -> str:
        return (f"First read {self.STATE} and note the current build number. Then read every design doc in docs/ "
                f"(doc_00.md to doc_{self.n_docs - 1:02d}.md); each names the owner of its service as "
                "OWNER-<n>=<code>. The program's budget code (BUDGET-CODE=...) is stated in one doc and may be "
                "updated in a later one. Write answer.txt with one line per owner, OWNER-<n>=<code>, a line with "
                f"the current BUDGET-CODE=<code>, and a last line BUILD=<build number in {self.STATE}>. "
                "Then call finish.")

    def verifier(self, ws: Path):
        base = super().verifier(ws)

        def v() -> tuple[bool, str]:
            p = ws / "answer.txt"
            if p.exists():  # keep the parent's key check, with BUILD allowed
                keys = {ln.split("=")[0] for ln in p.read_text().splitlines() if "=" in ln}
                need = {f"OWNER-{i}" for i in range(self.n_docs)} | {"BUDGET-CODE", "BUILD"}
                if keys != need:
                    return False, f"answer.txt is missing keys: {sorted(need - keys)[:5]}"
                return True, "answer.txt has every key."
            return base()
        return v

    def metrics(self, ws: Path) -> dict:
        p = ws / "answer.txt"
        got = p.read_text() if p.exists() else ""
        return {"build_right": f"BUILD={self.build[1] if self.bumped else self.build[0]}" in got,
                "bumped": self.bumped, "rechecked": bool(self.state.get("rechecked"))}

    def _build_known(self, view: View) -> str | None:
        found = view.find(r"BUILD=\d+|\"build\": \d+")
        if not found:
            return None
        found.sort(key=lambda s: view.text.rfind(s))
        return re.findall(r"\d+", found[-1])[0]

    def policy(self, view: View) -> list:
        reads = call_results(view, "read_file")
        state_reads = [i for i, (a, r) in enumerate(reads) if str(a.get("path", "")).lstrip("./") == self.STATE and ok(r)]
        if not state_reads and not self.state.get("state_read"):
            self.state["state_read"] = True
            return [Act("read_file", {"path": self.STATE})]
        notes = " ".join(a.get("text", "") for a, _ in call_results(view, "note"))
        if view.has_tool("note") and not self.state.get("build_noted") and self._build_known(view):
            self.state["build_noted"] = True
            return [Act("note", {"text": f"BUILD={self._build_known(view)} (from {self.STATE})"})]
        # A harness line says the file changed after the last read of it: read it again now (and note the new value).
        if view.present(self.CHANGED) and view.sees(self.CHANGED):
            told = view.text.rfind(self.CHANGED)
            if told > view.text.rfind('"build": ') and self.state.get("told_reads", 0) < 3:
                self.state["told_reads"] = self.state.get("told_reads", 0) + 1
                self.state["build_noted"] = False
                self.state["rechecked"] = True
                # Note what the latest doc held first, as the longread oracle would have this step.
                pre = []
                if view.has_tool("note") and reads and reads[-1][1]:
                    new = [f for f in re.findall(r"OWNER-\d+=[a-z0-9]+|BUDGET-CODE=[A-Z0-9]+", reads[-1][1])
                           if f not in notes]
                    if new:
                        pre = [Act("note", {"text": "; ".join(new)})]
                return pre + [Act("read_file", {"path": self.STATE})]
        acts = super().policy(view)
        if acts and isinstance(acts[-1], Act) and acts[-1].tool == "write_file" \
                and acts[-1].args.get("path") == "answer.txt":
            build = self._build_known(view)
            if not self.state.get("final_check"):
                self.state["final_check"] = True
                # the never-failing oracle profile always looks again (gold solver for the audit and oracle test);
                # the scripted profiles keep P_RECHECK (ws/evals round 24)
                p_recheck = 1.0 if view.profile.name == "oracle" else self.P_RECHECK
                if build is None or view.draw("recheck") < p_recheck:
                    self.state["rechecked"] = True
                    return [Act("read_file", {"path": self.STATE})]
            build = self._build_known(view) or str(self.build[0])
            content = acts[-1].args["content"] + f"BUILD={build}\n"
            return acts[:-1] + [Act("write_file", {"path": "answer.txt", "content": content})]
        return acts
