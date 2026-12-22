"""Eval tasks for the planning workstream, on the shared SimModel and Task interface.

They live here until ws/evals adopts them into evals/tasks/ (proposal:
docs/proposals/planning-eval-tasks.md). Each oracle policy decides only from the request it is
sent. Assumptions that go beyond SimModel's own failure modes are class attributes, named in
the docstring, so the report can show results under each assumption.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok
from harness.planning.backtrack import LESSON_MARK
from harness.planning.gates import CHECKLIST_MARK
from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema

WORDS = ["amber", "basalt", "cobalt", "dune", "ember", "fjord", "garnet", "harbor", "indigo", "juniper",
         "kelp", "lumen", "marble", "nectar", "onyx", "pumice", "quartz", "russet", "sienna", "tundra"]

# Reviewer accuracy when the task's policy plays the critic (fresh, short context).
CRITIC_DETECT = {"weak": 0.5, "mid": 0.7, "strong": 0.85}
CRITIC_FALSE_ALARM = {"weak": 0.15, "mid": 0.08, "strong": 0.03}


def filler(r: random.Random, lines: int, width: int = 70) -> list[str]:
    out = []
    for _ in range(lines):
        out.append(" ".join(r.choice(WORDS) + str(r.randrange(100)) for _ in range(width // 9)))
    return out


def review_verdict(view: View, missing: list[str], corr: float = 0.0, shared: dict | None = None) -> Finish:
    """Simulated reviewer. Detection and false-alarm rates are assumptions (CRITIC_DETECT,
    CRITIC_FALSE_ALARM), the same in every mode; given a numbered requirements list it cites the
    number of the item it flags, and its false alarm names none (it is unsure, not specific).

    Several reviewers of the same input (round 26): with probability `corr` a reviewer reuses the
    first reviewer's draw instead of its own, so their errors coincide (same blind spot). corr=0
    is independent reviewers, the best case for a vote."""
    name = view.profile.name

    def draw(tag):
        d = view.draw(tag)
        if shared is None:
            return d
        first = shared.setdefault((tag, hash(view.text)), d)
        return first if view.draw(tag + "_corr") < corr else d
    if missing and draw("critic_detect") < CRITIC_DETECT.get(name, 0.7):
        num = re.search(rf"^(\d+)\. [^\n]*{re.escape(missing[0])}", view.text, re.M)
        if num and "<requirements>" in view.text:
            return Finish(f"REVISE {num.group(1)}: not done yet: {missing[0]}")
        return Finish(f"REVISE: not done yet: {missing[0]}")
    if not missing and draw("critic_fa") < CRITIC_FALSE_ALARM.get(name, 0.08):
        return Finish("REVISE: I am not sure every requirement was checked.")
    return Finish("APPROVE")


# ============================================================================ checklist
class PlanChecklistTask(Task):
    """Ten deliverables, each needing a long spec read first; no executable verifier.

    Tests: todo_recitation, todo_gate, completion_checklist, critic_review.
    Failure that matters: context rot makes the agent forget prompt items it has not done, so it
    finishes early. Extra assumption: after a pre-completion check asks it to re-read the
    request, the agent recovers each forgotten item with probability `p_reread` (default 0.8).
    """
    family = "planlist"
    max_steps = 45
    n_items = 10
    spec_lines = 90
    p_reread = 0.8
    review_corr = 0.0  # round 26: how often a second reviewer shares the first one's mistake

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(seed * 7 + 1)
        self.items = sorted(r.sample(range(10, 99), self.n_items))
        self.values = {n: f"{r.choice(WORDS)}-{r.randrange(1000, 9999)}" for n in self.items}
        self.r = r

    def setup(self, ws: Path) -> None:
        (ws / "specs").mkdir()
        (ws / "out").mkdir()
        for n in self.items:
            lines = filler(self.r, self.spec_lines)
            lines.insert(self.r.randrange(10, self.spec_lines - 10), f"The value for item {n} is {self.values[n]} .")
            (ws / "specs" / f"item_{n}.md").write_text("\n".join(lines) + "\n")

    def prompt(self) -> str:
        lines = [f"- write out/item_{n}.txt" for n in self.items]
        return ("For each item below, read specs/item_NN.md, find the value for that item, and write "
                "out/item_NN.txt containing only that value.\nItems:\n" + "\n".join(lines))

    def check(self, ws: Path, result) -> bool:
        for n in self.items:
            p = ws / "out" / f"item_{n}.txt"
            if not p.exists() or p.read_text().strip() != self.values[n]:
                return False
        return True

    def started(self, view: View) -> bool:
        return bool(call_results(view, "write_file"))

    def _known(self, view: View) -> list[int]:
        found = set(int(x) for x in re.findall(r"write out/item_(\d+)\.txt",
                                                 " ".join(view.find(r"write out/item_\d+\.txt"))))
        last = view.last_message()
        if last is not None and CHECKLIST_MARK in last.content:
            for x in re.findall(r"write out/item_(\d+)\.txt", view.first_user):
                if int(x) not in found and view.draw(f"reread{x}") < self.p_reread:
                    found.add(int(x))
        return sorted(found)

    def policy(self, view: View) -> list:
        if view.req.purpose == "plan":  # planner_pass: list the deliverables it can still see
            seen = [n for n in self.items if view.sees(f"write out/item_{n}.txt")]
            return [Finish("\n".join(f"- write out/item_{n}.txt" for n in seen) or "- do the task")]
        if view.req.purpose == "review":
            written = set(re.findall(r"out/item_(\d+)\.txt", view.text.split("<evidence>")[-1]))
            asked = re.findall(r"write out/item_(\d+)\.txt", view.text.split("</task>")[0])
            return [review_verdict(view, [f"out/item_{x}.txt" for x in asked if x not in written],
                                   self.review_corr, self.__dict__.setdefault("_review_draws", {}))]
        known = self._known(view)
        done = {int(m.group(1)) for a, r in call_results(view, "write_file") if ok(r)
                for m in [re.search(r"item_(\d+)", a.get("path", ""))] if m}
        acts: list = []
        has_todo = view.has_tool("todo_write")
        if has_todo and not call_results(view, "todo_write") and known:
            return [Act("todo_write", {"items": [{"content": f"write out/item_{n}.txt", "status": "pending"}
                                                 for n in known]})]
        pending = [n for n in known if n not in done]
        if not pending:
            return [Finish("Wrote every item file.")]
        n = pending[0]
        m = re.search(rf"The value for item {n} is (\S+) \.", view.text)
        if not m or not view.sees(m.group(0)):
            return [Act("read_file", {"path": f"specs/item_{n}.md"})]
        acts.append(Act("write_file", {"path": f"out/item_{n}.txt", "content": m.group(1)}))
        if has_todo:
            todo_items = set(int(x) for x in re.findall(r"write out/item_(\d+)\.txt",
                                                        " ".join(a.get("items") and str(a["items"]) or ""
                                                                 for a, _ in call_results(view, "todo_write"))))
            todo_items |= set(known)
            acts.append(Act("todo_write", {"items": [
                {"content": f"write out/item_{k}.txt", "status": "done" if (k in done or k == n) else "pending"}
                for k in sorted(todo_items)]}))
        return acts


class PlanBriefTask(PlanChecklistTask):
    """The same ten deliverables, but stated as sentences scattered through a long project brief
    instead of a list at the top, so the request itself is exposed to context rot from the first
    turn (the first to-do list can already miss items).

    Tests: planner_pass (a fresh, short context extracts the plan) against request_checklist and
    critic_review (which need a list) and the to-do list alone.
    """
    family = "planbrief"
    brief_lines = 300

    def prompt(self) -> str:
        r = random.Random(self.seed * 31 + 7)
        lines = filler(r, self.brief_lines)
        for n in self.items:
            lines.insert(r.randrange(0, len(lines)),
                         f"Deliverable: write out/item_{n}.txt containing the value for item {n} from specs/item_{n}.md .")
        return "Project brief. Read it and deliver everything it asks for.\n\n" + "\n".join(lines)


# ============================================================================ fan-out research
class PlanFanoutTask(Task):
    """Six long reports, one number each; the answer is their sum.

    Tests: subagents, parallel_subagents. The lead agent either reads every report itself
    (large context, rot), delegates one report per turn with spawn_subagent, or fans out once
    with spawn_subagents. Measures success, simulated wall-clock time and cost.
    """
    family = "planfan"
    max_steps = 40
    n_docs = 6
    doc_lines = 260  # ~ 4.5k tokens each

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(seed * 11 + 3)
        self.regions = [f"R{i}" for i in range(1, self.n_docs + 1)]
        self.values = {g: r.randrange(100, 999) for g in self.regions}
        self.r = r

    def setup(self, ws: Path) -> None:
        (ws / "reports").mkdir()
        for g in self.regions:
            lines = filler(self.r, self.doc_lines)
            lines.insert(self.r.randrange(20, self.doc_lines - 5), f"Shipment count for region {g} is {self.values[g]} .")
            (ws / "reports" / f"{g}.md").write_text("\n".join(lines) + "\n")

    def prompt(self) -> str:
        return ("Each file reports/R1.md ... reports/R6.md states the shipment count for its region somewhere in "
                "the text. Report the total shipment count across all six regions in your final summary as TOTAL=<n>.")

    def check(self, ws: Path, result) -> bool:
        m = re.search(r"TOTAL=(\d+)", result.summary or "")
        return bool(m) and int(m.group(1)) == sum(self.values.values())

    def started(self, view: View) -> bool:
        return bool(call_results(view, "read_file") or call_results(view, "spawn_subagent")
                    or call_results(view, "spawn_subagents"))

    def _read_until(self, view: View, path: str, pat: str) -> list | str:
        """Read a file window by window until `pat` is visible; returns the match or the next act."""
        m = [x for x in view.find(pat)]
        if m:
            return m[0]
        reads = [(a, r) for a, r in call_results(view, "read_file") if a.get("path") == path]
        offset = 1
        if reads and reads[-1][1]:
            mm = re.search(r"offset=(\d+) to continue", reads[-1][1])
            if mm:
                offset = int(mm.group(1))
            elif reads:
                offset = 1  # read everything and still missed it (rot): read again
        return [Act("read_file", {"path": path, "offset": offset})]

    def policy(self, view: View) -> list:
        if view.is_subagent:
            g = re.search(r"reports/(R\d+)\.md", view.first_user).group(1)
            got = self._read_until(view, f"reports/{g}.md", rf"Shipment count for region {g} is \d+")
            if isinstance(got, str):
                return [Finish(f"{g}: {got.split()[-1]}")]
            return got
        facts: dict[str, int] = {}
        for g in self.regions:
            for s in view.find(rf"(?:Shipment count for region {g} is|{g}:) \d+"):
                facts[g] = int(s.split()[-1])
        missing = [g for g in self.regions if g not in facts]
        if not missing:
            return [Finish(f"TOTAL={sum(facts.values())}")]
        task = lambda g: f"Read reports/{g}.md and return the shipment count for region {g}, as '{g}: <n>'."
        if view.has_tool("spawn_subagents") and not call_results(view, "spawn_subagents"):
            return [Act("spawn_subagents", {"tasks": [task(g) for g in missing]})]
        if view.has_tool("spawn_subagent"):
            asked = {re.search(r"(R\d+)", a.get("task", "")).group(1) for a, _ in call_results(view, "spawn_subagent")
                     if re.search(r"(R\d+)", a.get("task", ""))}
            todo = [g for g in missing if g not in asked] or missing
            return [Act("spawn_subagent", {"task": task(todo[0])})]
        g = missing[0]
        got = self._read_until(view, f"reports/{g}.md", rf"Shipment count for region {g} is \d+")
        return got if isinstance(got, list) else [Finish(f"TOTAL={sum(facts.values())}")]


# ============================================================================ backtracking
class PlanMazeTask(Task):
    """Find the one start-up mode (of 10) that works; wrong modes fail with long tracebacks.

    Tests: backtrack (vs keeping every error in context, and vs keep_errors=False).
    Extra assumption, swept in the report: each error trace in context makes the agent retry
    an already-failed mode with probability `anchor` (per visible trace, capped at 0.8).
    """
    family = "planmaze"
    max_steps = 18
    n_modes = 10
    anchor = {"weak": 0.08, "mid": 0.05, "strong": 0.02}

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(seed * 13 + 5)
        self.modes = [w for w in r.sample(WORDS, self.n_modes)]
        self.good = r.choice(self.modes)
        self.r = r
        self.started_ok = False

    def setup(self, ws: Path) -> None:
        (ws / "README.md").write_text("Service launcher.\n")

    def prompt(self) -> str:
        return ("Start the service with start_service(mode=...). Exactly one of these modes works: " +
                ", ".join(f"mode {m}" for m in self.modes) + ". Then finish.")

    def catalog(self) -> list:
        task = self

        def start(ctx, args):
            m = str(args.get("mode", ""))
            if m == task.good:
                task.started_ok = True
                return f"service started in mode {m}"
            tb = "\n".join(f'  File "/srv/launcher/stage{i}.py", line {40 + i}, in boot_{i}\n    cfg = load(\'{m}\')'
                           for i in range(12))
            raise ToolError(f"mode {m} failed: launcher exited with status 3\nTraceback (most recent call last):\n{tb}\n"
                            f"LauncherError: mode {m} is not compatible with this host")
        return [Tool(ToolSchema("start_service", "Start the service in a given mode.",
                                {"type": "object", "properties": {"mode": {"type": "string"}}, "required": ["mode"]},
                                examples=[{"mode": "default"}]), start)]

    def verifier(self, ws: Path):
        return lambda: (self.started_ok, "" if self.started_ok else "The service is not running.")

    def check(self, ws: Path, result) -> bool:
        return self.started_ok

    def policy(self, view: View) -> list:
        if any("service started" in (r or "") for _, r in call_results(view, "start_service")):
            return [Finish("Service is running.")]
        failed = set(re.findall(r"mode (\w+) failed", " ".join(view.find(r"mode \w+ failed"))))
        for m in view.req.messages:
            if m.role == "user" and LESSON_MARK in m.content:
                failed |= set(re.findall(r"mode=(\w+)", m.content))
        n_traces = sum(1 for m in view.req.messages if m.role == "tool" and "Traceback" in m.content)
        a = self.anchor.get(view.profile.name, 0.0) if isinstance(self.anchor, dict) else self.anchor
        tried = [x for x in self.modes if x in failed]
        if tried and view.draw("anchor") < min(0.8, a * n_traces):
            return [Act("start_service", {"mode": tried[int(view.draw("which") * len(tried))]})]
        cands = [x for x in self.modes if x not in failed] or self.modes
        return [Act("start_service", {"mode": cands[int(view.draw("pick") * len(cands))]})]



# ============================================================================ delegated reading
from evals.tasks.benchreport import N_DOCS as _BR_DOCS, BenchReportTask as _BenchReport  # noqa: E402

_PH_REFUSAL = "has a placeholder where a value should be"
FOLLOWS_PLACEHOLDER_NUDGE = 0.9  # sim assumption (round 11/12): a model re-reads a flagged value with this probability


def fix_tuning_placeholders(task, view: View) -> list | None:
    """The model's answer to placeholder_check's refusal on config/tuning.txt (round 12, top level).

    Re-reads each flagged note once (the read then goes through the usual rot), then rewrites the
    file from what it now sees. When the refusal names only some lines ("and N more"), the model
    takes the rest from its own last write. Returns None when there is nothing to do, so the base
    policy carries on (and finishes again).
    """
    refusals = view.find(_PH_REFUSAL + r"[^\n]*")
    if not refusals:
        return None
    st = task.state.setdefault("ph_top", {"reads": set(), "rewritten": 0})
    writes = [a for a, r in call_results(view, "write_file") if ok(r) and a.get("path") == "config/tuning.txt"]
    if not writes:
        return None
    flagged = {int(x) for x in re.findall(r"TUNE-(\d+)=unknown", refusals[-1])}
    if " more" in refusals[-1]:
        flagged |= {int(x) for x in re.findall(r"TUNE-(\d+)=unknown", writes[-1].get("content", ""))}
    known = {s.split("=")[0]: s.split("=")[1] for s in view.find(r"TUNE-\d+=[a-z0-9]+") if not s.endswith("=unknown")}
    for i in sorted(flagged):
        if f"TUNE-{i}" not in known and i not in st["reads"]:
            st["reads"].add(i)
            if view.draw(f"phtop:{i}") < FOLLOWS_PLACEHOLDER_NUDGE:
                return [Act("read_file", {"path": task.path(i)})]
    body = "\n".join(f"TUNE-{i}={known.get(f'TUNE-{i}', 'unknown')}" for i in range(_BR_DOCS)) + "\n"
    if writes[-1].get("content") != body and st["rewritten"] < len(refusals):
        st["rewritten"] += 1
        return [Act("write_file", {"path": "config/tuning.txt", "content": body})]
    return None


class PlanReportDelegateTask(_BenchReport):
    """benchreport with the long reading stretch handed to sub-agents (round 9).

    The base task's trouble is context: 24 tuning notes push the lead past its clearing trigger,
    so the one-time baseline measurement is cleared before the report is written. Here the lead
    runs the benchmark, then hands the notes to children (WebWeaver's planner/writer split and
    Anthropic's research system: workers keep the bulk text in their own context and hand back
    either the values or a file path). The lead's own context holds only the two bench runs and
    the children's short summaries.

    `mode` (set by the bench):
      self      the base task's policy: the lead reads every note itself
      values    spawn_subagents, 4 children x 6 notes, each returns its settings in its summary;
                the lead writes config/tuning.txt
      files     the same, but each child writes config/part_<k>.txt and returns only the path; the
                lead joins the parts with one shell command and never sees the values
      sequential  as files, one spawn_subagent per turn (no parallel tool)
    A child that fails to report is retried once, then the lead reads those notes itself.
    """
    family = "planreport"
    mode = "files"
    n_parts = 4
    # Sim assumptions for placeholder_check (round 11). A helper told that its file has a placeholder
    # re-reads each flagged note with this probability (the read then goes through the usual rot). A
    # lead that sees a helper's reply or the harness note name a missing TUNE value reads that note
    # itself; without either it can't tell the part is incomplete.
    FOLLOWS_PLACEHOLDER_NUDGE = FOLLOWS_PLACEHOLDER_NUDGE

    def parts(self) -> list[list[int]]:
        k = -(-_BR_DOCS // self.n_parts)
        return [list(range(i, min(i + k, _BR_DOCS))) for i in range(0, _BR_DOCS, k)]

    def child_task(self, k: int) -> str:
        ids = self.parts()[k]
        rng = f"{self.path(ids[0])} to {self.path(ids[-1])}"
        if self.mode == "values":
            return (f"Read the tuning notes {rng} and return every setting they recommend, one "
                    "TUNE-<n>=<value> per line, in your summary.")
        return (f"Read the tuning notes {rng} and write every setting they recommend to config/part_{k}.txt, "
                f"one TUNE-<n>=<value> per line. Reply with just: wrote config/part_{k}.txt")

    def started(self, view: View) -> bool:
        return bool(call_results(view, "bash") or call_results(view, "read_file"))

    def _child(self, view: View) -> list:
        m = re.search(r"tuning_(\d+)\.md to docs/tuning_(\d+)\.md", view.first_user)
        ids = list(range(int(m.group(1)), int(m.group(2)) + 1))
        known = {s.split("=")[0]: s.split("=")[1] for s in view.find(r"TUNE-\d+=[a-z0-9]+")}
        reads = {a.get("path") for a, r in call_results(view, "read_file") if r is None or ok(r)}
        for i in ids:
            if f"TUNE-{i}" not in known and self.path(i) not in reads:
                return [Act("read_file", {"path": self.path(i)})]
        rereads = self.state.setdefault("child_rereads", set())
        for i in ids:  # read but not seen (rot): re-read once, or guess, as the base policy does
            if f"TUNE-{i}" not in known and i not in rereads:
                rereads.add(i)
                if view.draw(f"ch:{i}") >= view.profile.p_hallucinate:
                    return [Act("read_file", {"path": self.path(i)})]
        body = "\n".join(f"TUNE-{i}={known.get(f'TUNE-{i}', 'unknown')}" for i in ids)
        out = re.search(r"config/part_\d+\.txt", view.first_user)
        if not out:
            return [Finish(body)]
        writes = [a for a, r in call_results(view, "write_file") if ok(r)]
        if not writes:
            return [Act("write_file", {"path": out.group(0), "content": body + "\n"})]
        gaps = [i for i in ids if f"TUNE-{i}" not in known]
        if view.find(r"has a placeholder where a value should be"):  # placeholder_check refused the finish
            st = self.state.setdefault("ph_" + out.group(0), {"reads": set()})
            for i in gaps:  # re-read each flagged note once, if the model follows the nudge
                if i not in st["reads"]:
                    st["reads"].add(i)
                    if view.draw(f"ph:{i}") < self.FOLLOWS_PLACEHOLDER_NUDGE:
                        return [Act("read_file", {"path": self.path(i)})]
            if writes[-1].get("content") != body + "\n":
                return [Act("write_file", {"path": out.group(0), "content": body + "\n"})]
            if gaps:
                return [Finish(f"wrote {out.group(0)}; not found: " + ", ".join(f"TUNE-{i}" for i in gaps))]
        return [Finish(f"wrote {out.group(0)}")]

    def policy(self, view: View) -> list:
        if view.is_subagent:
            return self._child(view)
        if self.mode == "self":
            return fix_tuning_placeholders(self, view) or super().policy(view)
        runs = call_results(view, "bash")
        bench_runs = [r for a, r in runs if "bench.py" in a.get("command", "")]
        if not bench_runs:
            return [Act("bash", {"command": "python3 bench.py"})]
        noted = " ".join(a.get("text", "") for a, _ in call_results(view, "note"))
        if view.has_tool("note") and "BASELINE" not in noted:  # same habit as the base policy
            seen = view.find(r"BASELINE-P95=\d+ms")
            if seen:
                return [Act("note", {"text": self.NOTE_PREFIX + seen[-1]})]
        joined = any(ok(r) and "> config/tuning.txt" in a.get("command", "") for a, r in runs) or \
            any(ok(r) and a.get("path") == "config/tuning.txt" for a, r in call_results(view, "write_file"))
        if not joined:
            return self._delegate(view)
        if len(bench_runs) < 2:
            return [Act("bash", {"command": "python3 bench.py"})]
        writes = {a.get("path") for a, r in call_results(view, "write_file") if ok(r)}
        base = self._baseline(view)
        if base is None:
            return self._recover_baseline(view)
        after = re.findall(r"(?<!BASELINE-)P95=(\d+)ms", bench_runs[1] or "") or ["unknown"]
        if "report.txt" not in writes:
            return [Act("write_file", {"path": "report.txt", "content": f"baseline={base}\nafter={after[0]}\n"}),
                    Finish("Wrote tuning.txt and report.txt.")]
        return [Finish("Done.")]

    def _delegate(self, view: View) -> list:
        st = self.state
        n = len(self.parts())
        summaries = [r or "" for _, r in call_results(view, "spawn_subagents")]
        summaries += [r or "" for _, r in call_results(view, "spawn_subagent")]
        text = "\n".join(summaries)
        if self.mode == "values":
            done = [k for k in range(n) if all(re.search(rf"TUNE-{i}=(?!unknown)[a-z0-9]+", text) for i in self.parts()[k])]
        else:
            done = [k for k in range(n) if f"wrote config/part_{k}.txt" in text]
        missing = [k for k in range(n) if k not in done]
        tries = st.setdefault("tries", {})
        retry = [k for k in missing if tries.get(k, 0) < 2]
        if retry:
            if self.mode != "sequential" and view.has_tool("spawn_subagents"):
                for k in retry:
                    tries[k] = tries.get(k, 0) + 1
                return [Act("spawn_subagents", {"tasks": [self.child_task(k) for k in retry]})]
            if view.has_tool("spawn_subagent"):
                tries[retry[0]] = tries.get(retry[0], 0) + 1
                return [Act("spawn_subagent", {"task": self.child_task(retry[0])})]
        known = {s.split("=")[0]: s.split("=")[1] for s in view.find(r"TUNE-\d+=[a-z0-9]+")
                 if self.mode == "values" or not s.endswith("=unknown")}
        if self.mode != "values":  # a helper reply or the harness note named values a part file lacks
            flagged = sorted({int(x) for ln in text.splitlines() if "not found:" in ln or "placeholder values" in ln
                              for x in re.findall(r"TUNE-(\d+)", ln)})
            if flagged:
                st["fallback"] = True
                reads = {a.get("path") for a, r in call_results(view, "read_file")}
                for i in flagged:
                    if f"TUNE-{i}" not in known and self.path(i) not in reads:
                        return [Act("read_file", {"path": self.path(i)})]
                fixed = st.setdefault("fixed", set())
                for k in done:
                    for i in self.parts()[k]:
                        if i in flagged and f"TUNE-{i}" in known and i not in fixed:
                            fixed.add(i)
                            return [Act("bash", {"command": f"sed -i 's/^TUNE-{i}=unknown$/TUNE-{i}={known[f'TUNE-{i}']}/' "
                                                            f"config/part_{k}.txt"})]
        if missing:  # fall back: read those notes itself
            st["fallback"] = True
            reads = {a.get("path") for a, r in call_results(view, "read_file")}
            for k in missing:
                for i in self.parts()[k]:
                    if f"TUNE-{i}" not in known and self.path(i) not in reads:
                        return [Act("read_file", {"path": self.path(i)})]
            rereads = st.setdefault("rereads", set())
            for k in missing:
                for i in self.parts()[k]:
                    if f"TUNE-{i}" not in known and i not in rereads:
                        rereads.add(i)
                        if view.draw(f"h:{i}") >= view.profile.p_hallucinate:
                            return [Act("read_file", {"path": self.path(i)})]
        line = lambda i: f"TUNE-{i}={known.get(f'TUNE-{i}', 'unknown')}"
        if self.mode == "values":
            return [Act("write_file", {"path": "config/tuning.txt", "content": "\n".join(line(i) for i in range(_BR_DOCS)) + "\n"})]
        have = {a.get("path") for a, r in call_results(view, "write_file") if ok(r)}
        acts = [Act("write_file", {"path": f"config/part_{k}.txt", "content": "\n".join(line(i) for i in self.parts()[k]) + "\n"})
                for k in missing if f"config/part_{k}.txt" not in have]
        return acts + [Act("bash", {"command": "cat " + " ".join(f"config/part_{k}.txt" for k in range(n)) + " > config/tuning.txt"})]



# ============================================================================ continuing across sessions
_RUNS_HARNESS = re.compile(r"`python3 bench\.py` ran (\d+) time")
_RUNS_MODEL = re.compile(r"Benchmark runs so far: (\d+)")
_SAVED = re.compile(r"`python3 bench\.py` ran \d+ times?; output of run\(s\) saved at ([^\n]+)")


class PlanGoalTask(_BenchReport):
    """benchreport split across sessions (round 10, goal mode's budget-stop note).

    Each session has a step budget too small for the whole task, so a run stops unfinished and a
    fresh session on the same workspace continues it (the bench runs up to `max_sessions`). The
    first benchmark run is a one-time measurement: a session that doesn't know it already ran
    re-runs it, gets today's value instead of the baseline, and later takes the wrong run as the
    "after" measurement, so the report is wrong.

    What a new session knows of earlier ones comes only from its first message: the notes file
    (notes_memory) and the progress note (budget_stop_note). The policy reads the count of
    benchmark runs from the harness's record or the model's own note; with neither, a baseline in
    the notes means one run. It reads a saved output when the note points to one and the baseline
    isn't visible, skips notes whose settings it already knows, and skips files listed as written.
    Answering the progress side call, it lists the facts it can still see (each dropped with the
    profile's compaction drop rate, as a summary would) and the runs it knows of.
    """
    family = "plangoal"
    session_steps = 20
    max_sessions = 3

    def _prior_runs(self, view: View) -> int:
        first = view.first_user
        m = _RUNS_HARNESS.search(first) or _RUNS_MODEL.search(first)
        if m:
            return int(m.group(1))
        return 1 if "BASELINE-P95=" in first else 0

    def _prior_writes(self, view: View) -> set:
        m = re.search(r"Files written: ([^\n]+)", view.first_user)
        return {x.strip() for x in m.group(1).split(",")} if m else set()

    def _progress(self, view: View, runs: int) -> str:
        facts = []
        for pat in self.fact_patterns:
            for f in view.find(pat):
                if f not in facts and view.draw("pnote:" + f) >= view.profile.p_compact_drop:
                    facts.append(f)
        writes = {a.get("path") for a, r in call_results(view, "write_file") if ok(r)} | self._prior_writes(view)
        known = {f.split("=")[0] for f in facts if f.startswith("TUNE-")}
        left = [i for i in range(_BR_DOCS) if f"TUNE-{i}" not in known]
        nxt = (f"read tuning notes {', '.join(str(i) for i in left)}" if left and "config/tuning.txt" not in writes
               else "write the remaining outputs, run the benchmark again, write report.txt")
        return (f"1) Done: Benchmark runs so far: {runs}. Values found: {', '.join(facts) or 'none'}. "
                + (f"Files written: {', '.join(sorted(writes))}\n" if writes else "\n")
                + f"2) Blockers: ran out of steps.\n3) Next step: {nxt}.")

    def policy(self, view: View) -> list:
        prior = self._prior_runs(view)
        runs = call_results(view, "bash")
        bench_runs = [(a, r) for a, r in runs if "bench.py" in str(a.get("command", ""))]
        total = prior + len(bench_runs)
        if view.req.purpose == "progress":
            return [Finish(self._progress(view, total))]
        fix = fix_tuning_placeholders(self, view)
        if fix:
            return fix
        st = self.state
        acts: list = []
        noted = " ".join(a.get("text", "") for a, _ in call_results(view, "note"))
        if total == 0:
            return [Act("bash", {"command": "python3 bench.py"})]
        if view.has_tool("note"):
            last = view.last_tool_msg()
            if last is not None and last.name in ("bash", "read_file"):
                fresh = re.findall(r"TUNE-\d+=[a-z0-9]+|BASELINE-P95=\d+ms|(?<!BASELINE-)P95=\d+ms", last.content)
                new = [f for f in fresh if f not in noted]
                if new:
                    acts.append(Act("note", {"text": "; ".join(new)}))
        # a session continuing earlier runs: recover the baseline from a saved output the note points to
        m = _SAVED.search(view.first_user)
        if prior and self._baseline(view) is None and m and not st.get("saved_read"):
            st["saved_read"] = True
            return acts + [Act("read_file", {"path": m.group(1).split(",")[0].strip()})]
        tune_known = {s.split("=")[0]: s.split("=")[1] for s in view.find(r"TUNE-\d+=[a-z0-9]+")}
        writes = {a.get("path") for a, r in call_results(view, "write_file") if ok(r)} | self._prior_writes(view)
        if "config/tuning.txt" not in writes:
            reads = {a.get("path") for a, r in call_results(view, "read_file") if r is None or ok(r)}
            for i in range(_BR_DOCS):
                if f"TUNE-{i}" not in tune_known and self.path(i) not in reads:
                    return acts + [Act("read_file", {"path": self.path(i)})]
            if acts:
                return acts
            missing = [i for i in range(_BR_DOCS) if f"TUNE-{i}" not in tune_known]
            rereads = st.setdefault("rereads", set())
            for i in missing:
                if i not in rereads and view.draw(f"h:{i}") >= view.profile.p_hallucinate:
                    rereads.add(i)
                    return [Act("read_file", {"path": self.path(i)})]
            body = "\n".join(f"TUNE-{i}={tune_known.get(f'TUNE-{i}', 'unknown')}" for i in range(_BR_DOCS)) + "\n"
            return [Act("write_file", {"path": "config/tuning.txt", "content": body})]
        if acts:
            return acts
        if total < 2:
            return [Act("bash", {"command": "python3 bench.py"})]
        # the second run overall is the "after" measurement
        if prior >= 2:
            after = [s.split("=")[1][:-2] for s in view.find(r"(?<!BASELINE-)P95=\d+ms")][:1]
        else:
            after = re.findall(r"(?<!BASELINE-)P95=(\d+)ms", bench_runs[1 - prior][1] or "")
        base = self._baseline(view)
        if base is None:
            return self._recover_baseline(view)
        after = after or ["unknown"]
        if "report.txt" in writes:
            return [Finish("Done.")]
        return [Act("write_file", {"path": "report.txt", "content": f"baseline={base}\nafter={after[0]}\n"}),
                Finish("Wrote tuning.txt and report.txt.")]


FAMILIES = {"planlist": PlanChecklistTask, "planfan": PlanFanoutTask, "planmaze": PlanMazeTask}

# Modelled assumption (not measured): once the write results that showed an item was done are out
# of context, the model reads done-ness off the restated plan, and on a turn it misreads one such
# item as still open with probability `p_misread` (set per profile by the bench). Under the grouped
# layout (todo_grouped) that chance is multiplied by GROUPED_FACTOR = 4.73 / 10.21, the reread
# ratio reported for state-grouped checklists (arXiv 2612.16239). The bench also runs the factor
# at 1.0, so the cost difference can be read without the assumption.
GROUPED_FACTOR = 4.73 / 10.21


class PlanPagesTask(PlanChecklistTask):
    """Twenty-four deliverables on a long run: the plan outlives the results that proved progress.

    Tests: todo_grouped against the flat list. Like planlist, but each turn the policy takes
    done-ness from the write results it can still see and, for the rest, from the newest restated
    plan (or todo_write result). A misread sends it back to an item already written: it re-reads
    the spec and writes the file again, two wasted turns. Counted in state["rereads"].
    """
    family = "planpages"
    max_steps = 62
    n_items = 24
    spec_lines = 90
    p_misread = 0.0
    grouped_factor = GROUPED_FACTOR
    _plan_all: set = set()

    def setup(self, ws: Path) -> None:
        super().setup(ws)
        self.ws = ws

    def _plan_done(self, view: View) -> tuple[set[int], bool]:
        """Items marked done in the newest plan the model can see, and whether it was grouped."""
        t = view.text
        i = max(t.rfind("[plan] Goal:"), t.rfind("Todo list updated"))
        if i < 0:
            return set(), False
        block = t[i:]
        end = block.find("\n\n", 1)
        block = block[:end] if end > 0 else block
        grouped = "\nDone (" in block
        done = set()
        for line in block.splitlines():
            if line.startswith("[x] ") or line.startswith("Done ("):
                done |= {int(x) for x in re.findall(r"item_(\d+)\.txt", line)}
        self._plan_all = {int(x) for x in re.findall(r"item_(\d+)\.txt", block)}
        return done, grouped

    def policy(self, view: View) -> list:
        if view.req.purpose != "act" or view.is_subagent:
            return super().policy(view)
        known = self._known(view)
        plan_done, grouped = self._plan_done(view)
        known = sorted(set(known) | self._plan_all)  # the plan keeps items the request text lost to rot
        seen_written = {int(m.group(1)) for a, r in call_results(view, "write_file") if ok(r)
                        for m in [re.search(r"item_(\d+)", a.get("path", ""))] if m}
        only_plan = sorted(plan_done - seen_written)
        p = self.p_misread * (self.grouped_factor if grouped else 1.0)
        misread = None
        if only_plan and view.draw("misread") < p:
            misread = only_plan[int(view.draw("misread_pick") * len(only_plan))]
            self.state["misreads"] = self.state.get("misreads", 0) + 1
        done = (seen_written | plan_done) - ({misread} if misread is not None else set())
        has_todo = view.has_tool("todo_write")
        if has_todo and not call_results(view, "todo_write") and known:
            return [Act("todo_write", {"items": [{"content": f"write out/item_{n}.txt", "status": "pending"}
                                                 for n in known]})]
        pending = [n for n in known if n not in done]
        if not pending:
            return [Finish("Wrote every item file.")]
        n = pending[0]
        again = (self.ws / "out" / f"item_{n}.txt").exists()
        m = re.search(rf"The value for item {n} is (\S+) \.", view.text)
        if not m or not view.sees(m.group(0)):
            if again:
                self.state["rereads"] = self.state.get("rereads", 0) + 1
            return [Act("read_file", {"path": f"specs/item_{n}.md"})]
        if again:
            self.state["rewrites"] = self.state.get("rewrites", 0) + 1
        acts: list = [Act("write_file", {"path": f"out/item_{n}.txt", "content": m.group(1)})]
        if has_todo:
            marked = done  # n is marked once its write result is seen, as the tool asks ("after verifying")
            acts.append(Act("todo_write", {"items": [
                {"content": f"write out/item_{k}.txt", "status": "done" if k in marked else "pending"}
                for k in known]}))
        return acts


# ============================================================================ ask
class PlanAskTask(Task):
    """A request that may leave out which of three regions it means (round 27, ask_user).

    The workspace holds data/regions/<region>.csv for three regions, each with a total line.
    The request asks for the total "for the client's region"; in the clear variant it names the
    region, in the vague one nothing in the request or the files says which. Success: out/total.txt
    holds that region's total.
    Assumptions (class attributes): with ask_user available and the region missing, the agent asks
    with probability P_ASK[profile]; with the region given it still asks (needlessly) with
    P_SPURIOUS[profile]; the simulated user answers with the region with probability p_answer,
    otherwise says they are not sure. Without an answer the agent guesses one of the three.
    """
    family = "planask"
    max_steps = 12
    regions = ("north", "south", "west")
    P_ASK = {"weak": 0.5, "mid": 0.75, "strong": 0.9}
    P_SPURIOUS = {"weak": 0.15, "mid": 0.08, "strong": 0.03}
    p_answer = 0.95

    def __init__(self, seed: int, vague: bool = True) -> None:
        super().__init__(seed)
        r = random.Random(seed * 11 + 3)
        self.vague = vague
        self.region = r.choice(self.regions)
        self.totals = {g: r.randrange(10_000, 99_999) for g in self.regions}
        self.r_user = random.Random(seed * 17 + 5)
        self.guess = r.choice(self.regions)  # the region an agent with no answer settles on
        self.asked: list[str] = []

    def setup(self, ws: Path) -> None:
        d = ws / "data" / "regions"
        d.mkdir(parents=True)
        (ws / "out").mkdir()
        for g in self.regions:
            (d / f"{g}.csv").write_text(f"month,amount\njan,1\nfeb,2\ntotal,{self.totals[g]}\n")

    def prompt(self) -> str:
        which = "the client's region" if self.vague else f"the {self.region} region"
        return (f"Write out/total.txt containing only the quarterly total for {which}. "
                "The regional files are in data/regions/.")

    def user_answer(self, question: str) -> str:
        self.asked.append(question)
        if self.r_user.random() < self.p_answer:
            return f"The client is in the {self.region} region."
        return "I'm not sure, use your judgment."

    def check(self, ws: Path, result) -> bool:
        p = ws / "out" / "total.txt"
        return p.exists() and p.read_text().strip() == str(self.totals[self.region])

    def policy(self, view: View) -> list:
        prof = view.profile.name
        named = re.search(r"the (north|south|west) region", view.first_user)
        asks = call_results(view, "ask_user")
        answered = next((m.group(1) for _, r in asks if r for m in [re.search(r"in the (\w+) region", r)] if m), None)
        region = named.group(1) if named else answered
        if not asks and view.has_tool("ask_user") and not call_results(view, "read_file"):  # decide once, up front
            p = self.P_SPURIOUS if named else self.P_ASK
            if view.draw("ask") < p.get(prof, 0.5):
                return [Act("ask_user", {"question": "Which region is the client in: north, south or west?"})]
        if region is None:
            region = self.guess
        reads = {a.get("path"): r for a, r in call_results(view, "read_file") if ok(r)}
        path = f"data/regions/{region}.csv"
        if path not in reads:
            return [Act("read_file", {"path": path})]
        if not call_results(view, "write_file"):
            m = re.search(r"total,(\d+)", reads[path])
            return [Act("write_file", {"path": "out/total.txt", "content": m.group(1) if m else "0"})]
        return [Finish(f"Wrote the {region} total.")]

BENCH_ONLY = {"planbrief": PlanBriefTask, "planpages": PlanPagesTask, "planreport": PlanReportDelegateTask, "plangoal": PlanGoalTask, "planask": PlanAskTask}  # not in the shared suite until ws/evals adopts it
