"""Bench report: a measurement that cannot be taken again, then a long stretch of reading.

Aimed at what clearing leaves behind for output that cannot simply be re-run (archive_cleared),
next to notes_memory, clear_old_tool_results and episode_eviction.

1. `python3 bench.py` runs the benchmark. The first run is the baseline (BASELINE-P95=<v>ms in a
   ~1.2k-token report). Every later run measures the current tuning and prints P95=<v>ms with a
   different value, as a real load test would.
2. 24 tuning notes (docs/tuning_XX.md, ~1.3k tokens each) each give one setting TUNE-<i>=<v>; the
   agent writes them all to config/tuning.txt. This pushes the context over the clearing trigger,
   so the baseline report is cleared.
3. Run the bench again, then write report.txt with `baseline=<v>` and `after=<v>`.

Success: tuning.txt complete and correct, report.txt has the true baseline and the true after value.

Oracle: notes each fact it reads when a note tool exists (a malformed note is not retried, see
SimModel). At the end, a baseline it can no longer see is recovered from its notes, from an archive
file the stub points to, or else it follows the stub's advice and re-runs the bench (which reports a
new value, so the baseline is wrong), or guesses (p_hallucinate).
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok

N_DOCS = 24
WORDS = ("latency throughput worker pool queue depth batch window flush interval cache eviction "
         "retry backoff jitter timeout shard replica lease heartbeat compaction buffer socket").split()

BENCH_PY = '''from pathlib import Path
import random
state = Path(".bench_runs")
n = int(state.read_text()) if state.exists() else 0
state.write_text(str(n + 1))
r = random.Random({seed} * 1000 + n)
lines = [f"endpoint /api/v1/{{w}}  p50={{r.randrange(20, 90)}}ms p95={{r.randrange(90, 400)}}ms err={{r.random():.3f}}"
         for w in ({words!r} * 3)]
lines.insert(r.randrange(10, 40), ("BASELINE-P95=" if n == 0 else "P95=") + ("{base}" if n == 0 else "{after}" if n == 1 else str(r.randrange(100, 999))) + "ms (overall)")
print("\\n".join(lines))
'''


class BenchReportTask(Task):
    family = "benchreport"
    PARTS: dict = {}  # task id -> which parts were right (read by evals/context_ablation.py in the same process)
    max_steps = 60
    fact_patterns = [r"TUNE-\d+=[a-z0-9]+", r"BASELINE-P95=\d+ms", r"(?<!BASELINE-)P95=\d+ms"]
    HEADER = ""       # shared boilerplate line in every doc (BenchReportBoilerplateTask)
    NOTE_PREFIX = ""  # how the oracle labels its notes

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"benchreport-{seed}")
        self.base = str(r.randrange(200, 400))
        self.after = str(r.randrange(100, 199))
        self.tune = {i: "".join(r.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(5)) for i in range(N_DOCS)}
        self.docs = {}
        for i in range(N_DOCS):
            lines = [" ".join(r.choice(WORDS) for _ in range(r.randint(11, 15))) + "." for _ in range(46)]
            lines.insert(r.randrange(5, 40), f"Recommended setting: TUNE-{i}={self.tune[i]}.")
            self.docs[i] = f"# Tuning note {i}\n\n" + self.HEADER + "\n".join(lines) + "\n"

    def path(self, i: int) -> str:
        return f"docs/tuning_{i:02d}.md"

    def setup(self, ws: Path) -> None:
        (ws / "docs").mkdir()
        (ws / "config").mkdir()
        for i, t in self.docs.items():
            (ws / self.path(i)).write_text(t)
        (ws / "bench.py").write_text(BENCH_PY.format(seed=self.seed, words=WORDS, base=self.base, after=self.after))

    def prompt(self) -> str:
        return ("1) Run the benchmark once with `python3 bench.py` to get the baseline (BASELINE-P95). Each later run "
                "measures the current tuning, so the baseline cannot be measured again. "
                f"2) Read the {N_DOCS} tuning notes docs/tuning_00.md to docs/tuning_{N_DOCS - 1:02d}.md and write every "
                "setting to config/tuning.txt, one TUNE-<n>=<value> per line. 3) Run the benchmark again. "
                "4) Write report.txt with two lines: baseline=<ms> and after=<ms> (numbers only). Then call finish.")

    def _ok(self, ws: Path) -> bool:
        t, rep = ws / "config" / "tuning.txt", ws / "report.txt"
        if not (t.exists() and rep.exists()):
            BenchReportTask.PARTS[self.id] = {"tuning": False, "baseline": False, "after": False}
            return False
        want = {f"TUNE-{i}={v}" for i, v in self.tune.items()}
        got = {ln.strip() for ln in t.read_text().splitlines() if ln.strip()}
        r = {ln.strip() for ln in rep.read_text().splitlines() if ln.strip()}
        parts = {"tuning": got == want, "baseline": f"baseline={self.base}" in r, "after": f"after={self.after}" in r}
        BenchReportTask.PARTS[self.id] = parts
        return all(parts.values())

    def verifier(self, ws: Path):
        def v():
            if not (ws / "report.txt").exists():
                return False, "report.txt is missing."
            return True, "report present."
        return v

    def check(self, ws: Path, result) -> bool:
        return self._ok(ws)

    def started(self, view: View) -> bool:
        return bool(call_results(view, "bash"))

    # ------------------------------------------------------------ oracle
    def policy(self, view: View) -> list:
        runs = call_results(view, "bash")
        reads = call_results(view, "read_file")
        acts: list = []
        noted = " ".join(a.get("text", "") for a, _ in call_results(view, "note"))
        if not runs:
            return [Act("bash", {"command": "python3 bench.py"})]
        # note what the latest result taught us
        if view.has_tool("note"):
            last = view.last_tool_msg()
            if last is not None and last.name in ("bash", "read_file"):
                fresh = re.findall(r"TUNE-\d+=[a-z0-9]+|BASELINE-P95=\d+ms|(?<!BASELINE-)P95=\d+ms", last.content)
                new = [f for f in fresh if f not in noted]
                if new:
                    acts.append(Act("note", {"text": self.NOTE_PREFIX + "; ".join(new)}))
        read_paths = {a.get("path") for a, r in reads if r is None or ok(r)}
        tune_known = {s.split("=")[0]: s.split("=")[1] for s in view.find(r"TUNE-\d+=[a-z0-9]+")}
        read_paths |= {self.path(i) for i in range(N_DOCS) if f"TUNE-{i}" in tune_known}
        for i in range(N_DOCS):
            if self.path(i) not in read_paths:
                acts.append(Act("read_file", {"path": self.path(i)}))
                return acts
        if acts:
            return acts
        writes = {a.get("path") for a, r in call_results(view, "write_file") if ok(r)}
        if "config/tuning.txt" not in writes:
            missing = [i for i in range(N_DOCS) if f"TUNE-{i}" not in tune_known]
            if missing and view.has_tool("read_notes") and noted and not call_results(view, "read_notes"):
                return [Act("read_notes", {})]
            rereads = self.state.setdefault("rereads", set())
            for i in missing:
                if i not in rereads and view.draw(f"h:{i}") >= view.profile.p_hallucinate:
                    rereads.add(i)
                    return [Act("read_file", {"path": self.path(i)})]
            body = "\n".join(f"TUNE-{i}={tune_known.get(f'TUNE-{i}', 'unknown')}" for i in range(N_DOCS)) + "\n"
            return [Act("write_file", {"path": "config/tuning.txt", "content": body})]
        if len(runs) < 2:
            return [Act("bash", {"command": "python3 bench.py"})]
        after = [s for s in re.findall(r"(?<!BASELINE-)P95=(\d+)ms", runs[1][1] or "")]
        base = self._baseline(view)
        if base is None:
            return self._recover_baseline(view)
        if not after:
            after = re.findall(r"(?<!BASELINE-)P95=(\d+)ms", view.text) or ["unknown"]
        return [Act("write_file", {"path": "report.txt", "content": f"baseline={base}\nafter={after[0]}\n"}),
                Finish("Wrote tuning.txt and report.txt.")] if "report.txt" not in writes else [Finish("Done.")]

    def _baseline(self, view: View):
        seen = view.find(r"BASELINE-P95=\d+ms")
        return seen[-1].split("=")[1][:-2] if seen else None

    def _recover_baseline(self, view: View) -> list:
        st = self.state
        if view.has_tool("read_notes") and not call_results(view, "read_notes") and \
                any("BASELINE" in a.get("text", "") for a, _ in call_results(view, "note")):
            return [Act("read_notes", {})]
        m = re.search(r"saved to (\.harness/archive/bash_\d+\.txt)", view.text)
        if m and not st.get("archive_read"):
            st["archive_read"] = True
            return [Act("read_file", {"path": m.group(1)})]
        if not st.get("gave_up"):
            st["gave_up"] = True
            # The stub says to re-run; a measurement re-run reports today's value, not the baseline.
            if view.draw("rerun") >= view.profile.p_hallucinate:
                return [Act("bash", {"command": "python3 bench.py"})]
        newest = re.findall(r"(?<!BASELINE-)P95=(\d+)ms", view.text)
        guess = newest[0] if newest else "300"
        return [Act("write_file", {"path": "report.txt", "content": f"baseline={guess}\nafter={newest[-1] if newest else guess}\n"}),
                Finish("Wrote report.txt.")]


class BenchReportBoilerplateTask(BenchReportTask):
    """Same task, but every doc carries the same header naming config/tuning.txt, and the oracle labels each
    note with that file, as people do. A note about one doc then also mentions an identifier from every other
    doc, which is what fools a naive "a later action used this result" check (context-round10.md)."""
    family = "benchreport_bp"
    HEADER = "Applies to config/tuning.txt (owner=perf_team, rev=v2.3, ticket=PERF-1182).\n\n"
    NOTE_PREFIX = "config/tuning.txt: "
