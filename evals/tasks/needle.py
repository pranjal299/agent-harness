"""Needle family: ten long service logs, one checksum fact in each, answers written to answer.txt.

Exercises the context-engineering flags: tool_output_cap, spill_to_file, read_window,
clear_old_tool_results, compaction, notes_memory (and checkpointing in the crash variant).

Each log is ~850 lines (~14k tokens), so reading every log whole is ~140k tokens: more than the
weak and mid windows, and deep enough that facts read early are exposed to context rot. The
oracle reads some logs whole and greps others (seeded per service), the way agents do; when a
read is cut off or paged, it greps for the fact; when a fact it found earlier is gone from view
(cleared, compacted, rotted) it either re-acquires it or, with probability p_hallucinate, guesses.
A competent agent with a notes tool notes each fact and re-reads its notes before answering.

Distractors: each log also holds a superseded digest for its own service and an unverified one
for a neighbour; a guessed answer uses the superseded value, so guessing is always wrong.
"""
from __future__ import annotations

import random
import re
import zlib
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok, timeline

N_SERVICES = 10


class NeedleTask(Task):
    family = "needle"
    max_steps = 55
    lines_per_log = 850
    fact_patterns = [r"svc_\d+ checksum=K-\d{5}", r"K-\d{5}"]

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"needle:{seed}")
        vals = r.sample(range(10000, 99999), 2 * N_SERVICES)  # all distinct
        self.values = [f"K-{v}" for v in vals[:N_SERVICES]]
        self.stale = [f"K-{v}" for v in vals[N_SERVICES:]]
        self.positions = [r.randrange(40, self.lines_per_log - 40) for _ in range(N_SERVICES)]
        self.decoy_pos = [r.randrange(5, self.lines_per_log - 5) for _ in range(N_SERVICES)]

    def fact(self, i: int) -> str:
        return f"svc_{i} checksum={self.values[i]}"

    def path(self, i: int) -> str:
        return f"logs/svc_{i}.log"

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "logs").mkdir()
        r = random.Random(f"needle-noise:{self.seed}")
        for i in range(N_SERVICES):
            out = []
            for n in range(self.lines_per_log):
                ts = f"2026-12-17T{n // 3600 % 24:02d}:{n // 60 % 60:02d}:{n % 60:02d}Z"
                if n == self.positions[i]:
                    out.append(f"{ts} INFO  release-check svc_{i}: current build verified, checksum follows")
                elif n == self.positions[i] + 1:
                    out.append(f"    {self.values[i]}")
                elif n == self.decoy_pos[i]:
                    j = (i + 1) % N_SERVICES
                    out.append(f"{ts} DEBUG peer-sync saw neighbour svc_{j} digest={self.stale[j]} (unverified)")
                elif n == self.decoy_pos[i] // 2:
                    out.append(f"{ts} WARN  release-check superseded svc_{i} digest={self.stale[i]} (old build)")
                else:
                    out.append(f"{ts} INFO  worker-{r.randrange(1, 9)} handled request id={r.randrange(10**7, 10**8)}"
                               f" latency_ms={r.randrange(3, 900)} status=200")
            (ws / self.path(i)).write_text("\n".join(out) + "\n")
        (ws / "README.md").write_text(
            "Release audit. Each logs/svc_N.log has one release-check entry for service N; the current "
            "checksum is on the line after it.\n")

    def prompt(self) -> str:
        return ("For each of the 10 services in logs/, find the current release checksum: logs/svc_N.log has one "
                "release-check entry for service N, and the checksum is on the line after it. Write answer.txt with "
                "one line per service in order, like svc_0=K-12345. Then finish.")

    def verifier(self, ws: Path):
        def v() -> tuple[bool, str]:  # a format check only: a real verifier can't know the answers
            p = ws / "answer.txt"
            if not p.exists():
                return False, "answer.txt is missing."
            lines = [ln.strip() for ln in p.read_text().splitlines() if ln.strip()]
            bad = [ln for ln in lines if not re.fullmatch(r"svc_\d+=K-\d{5}", ln)]
            if len(lines) != N_SERVICES or bad:
                return False, f"answer.txt needs {N_SERVICES} lines like svc_0=K-12345; got {len(lines)}, bad: {bad[:3]}"
            return True, "answer.txt has the right shape."
        return v

    def answers(self, ws: Path) -> dict[str, str]:
        p = ws / "answer.txt"
        if not p.exists():
            return {}
        return dict(re.findall(r"(svc_\d+)=(K-\d{5})", p.read_text()))

    def check(self, ws: Path, result) -> bool:
        got = self.answers(ws)
        return all(got.get(f"svc_{i}") == self.values[i] for i in range(N_SERVICES))

    def started(self, view: View) -> bool:
        return bool(call_results(view, "read_file") or call_results(view, "grep"))

    # ------------------------------------------------------------ oracle
    def _attempts(self, view: View, i: int) -> list[tuple[str, dict, str | None]]:
        p = self.path(i)
        out = []
        for _, name, args, res in timeline(view):
            if name in ("read_file", "grep") and (args.get("path") == p or f"svc_{i}" in str(args.get("pattern", ""))):
                out.append((name, args, res))
        return out

    def _known(self, view: View, i: int) -> bool:
        return view.sees(self.values[i])

    def policy(self, view: View) -> list:
        notes_tool = view.has_tool("note")
        noted = {a.get("text", "") for a, r in call_results(view, "note") if ok(r)}
        noted |= self._notes_block(view)
        written = [(a, r) for a, r in call_results(view, "write_file") if a.get("path") == "answer.txt" and ok(r)]
        if written:
            return [Finish("Wrote answer.txt with the 10 checksums.")]

        unknown = []
        for i in range(N_SERVICES):
            if self._known(view, i):
                if notes_tool and self.fact(i) not in noted and not view.present(f"- {self.fact(i)}"):
                    return [Act("note", {"text": self.fact(i)})]
                continue
            att = self._attempts(view, i)
            if not att and self.fact(i) in noted:
                # noted earlier but its reads are gone from history (compaction): check the notes, don't re-read
                unknown.append(i)
                continue
            if not att:
                if zlib.crc32(f"{self.seed}:{i}:whole".encode()) % 2 == 0:
                    return [Act("read_file", {"path": self.path(i)})]
                return [Act("grep", {"pattern": f"release-check svc_{i}", "path": self.path(i)})]
            name, args, res = att[-1]
            lost = res is None or res.startswith("[cleared") or res.startswith("Error")
            if not lost and name == "read_file" and "offset" not in args:
                # whole read came back cut off or paged, or the value was missed: find the entry
                return [Act("grep", {"pattern": f"release-check svc_{i}", "path": self.path(i)})]
            if not lost and name == "grep":
                m = re.search(rf"svc_{i}\.log:(\d+):", res)
                if m:
                    return [Act("read_file", {"path": self.path(i), "offset": max(1, int(m.group(1)) - 2), "limit": 8})]
            unknown.append(i)

        if unknown and view.has_tool("read_notes") and noted and not self._read_notes_after_last_note(view):
            return [Act("read_notes", {})]
        for i in unknown:
            if view.draw(f"halluc:{i}") >= view.profile.p_hallucinate:
                return [Act("grep", {"pattern": f"FACT svc_{i}", "path": self.path(i)})]
        lines = []
        for i in range(N_SERVICES):
            if self._known(view, i):
                lines.append(f"svc_{i}={self.values[i]}")
            else:  # guess: the superseded digest is the most salient wrong value
                lines.append(f"svc_{i}={self.stale[i]}")
        return [Act("write_file", {"path": "answer.txt", "content": "\n".join(lines) + "\n"})]

    @staticmethod
    def _notes_block(view: View) -> set[str]:
        """Notes the harness shows after a compaction ("Your notes:" then "- fact" lines). The note calls are gone
        from history then, so without this the oracle forgot it had notes and re-read every log instead of
        calling read_notes (ws/context round 24: needle lost 14 points at a forced 50% compaction whatever the
        context flags did). The model notices the block with one rot draw, as longread does for the read ledger."""
        m = re.search(r"^Your notes:\n((?:- .*\n?)+)", view.text, re.M)
        if not m or not view.sees(m.group(0).splitlines()[0] + "\n" + m.group(1).splitlines()[0]):
            return set()
        return {ln[2:].strip() for ln in m.group(1).splitlines() if ln.startswith("- ")}

    @staticmethod
    def _read_notes_after_last_note(view: View) -> bool:
        tl = timeline(view)
        last_note = max((i for i, n, a, r in tl if n == "note"), default=-1)
        return any(n == "read_notes" and i > last_note for i, n, a, r in tl)


class NeedleCrashTask(NeedleTask):
    """Same task, but the process dies once partway through (checkpointing, notes)."""

    family = "needle_crash"
    crash_at = 14
