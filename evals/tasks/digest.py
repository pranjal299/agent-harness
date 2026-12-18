"""Digest family: read three incident logs and write a short incident digest as the final answer.

Exercises `text_loop_detection` (the repeated-text tier of loop detection). It is the first family whose
final answer is prose that the grader reads, so degenerate generation (one sentence written over and over)
has a cost the suite can see.

The scripted model sometimes degenerates while writing the digest: after some sentence it repeats that
sentence several times and stops, so the digest runs over the word limit and, unless the loop started on the
last sentence, drops the incidents after it. How often is a modelled assumption, not a measurement (see
DEGEN_RATE below); a rewrite is a fresh draw at the same rate, so the only help the harness can give is to
refuse the degenerate answer and ask for it again.

Half the seeds ask for the digest as the final message (prose), half in the finish tool's summary. The
harness's text tier reads reply prose only, so this split shows whether it reaches both ways a final answer
can arrive. The grader is independent of the harness's detector: every incident's facts present, at most
WORD_LIMIT words, and no sentence written three or more times.
"""
from __future__ import annotations

import os
import random
import re
import zlib
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok

SERVICES = ("billing", "search", "ingest")
CAUSES = ("an expired TLS certificate on the internal gateway", "a connection pool capped at ten workers",
          "a schema migration that locked the orders table", "a retry storm after a DNS change",
          "a full disk on the primary log volume", "a feature flag rolled out to every region at once")
OWNERS = ("platform", "data", "payments", "search infra", "sre")
WORD_LIMIT = 150
LOOP_COPIES = 6  # extra copies written once generation degenerates

# Modelled assumption (not measured): the chance that one attempt at the final digest degenerates into a
# repeated sentence, per profile. Long-output repetition is well documented for small models and greedy
# decoding, but there is no published per-answer rate for agent final answers. EVALS_DEGEN_SCALE scales all
# rates (0 turns degeneration off) so a result can be checked against the assumption.
DEGEN_RATE = {"weak": 0.30, "mid": 0.12, "strong": 0.04, "oracle": 0.0}
DEGEN_SCALE = float(os.environ.get("EVALS_DEGEN_SCALE", "1.0"))


def _sentences(text: str) -> list[str]:
    return [s.strip().lower() for s in re.split(r"(?<=[.!?])\s+", text or "") if len(s.strip()) >= 20]


def max_sentence_repeats(text: str) -> int:
    ss = _sentences(text)
    return max((ss.count(s) for s in set(ss)), default=0)


class DigestTask(Task):
    family = "digest"
    max_steps = 14

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"digest:{seed}")
        causes = r.sample(CAUSES, len(SERVICES))
        self.facts = {s: {"cause": c, "owner": r.choice(OWNERS), "minutes": r.choice([12, 18, 25, 40, 55, 75])}
                      for s, c in zip(SERVICES, causes)}
        self.channel = "text" if zlib.crc32(f"digest:{seed}:channel".encode()) % 2 else "finish"
        self.state["attempts"] = 0
        self.state["degenerate"] = 0

    def path(self, svc: str) -> str:
        return f"incidents/{svc}.log"

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "incidents").mkdir()
        for i, s in enumerate(SERVICES):
            f = self.facts[s]
            r = random.Random(f"digest:{self.seed}:{s}")
            lines = [f"2026-12-1{i} 0{h}:{m:02d} INFO {s} heartbeat ok" for h, m in
                     sorted((r.randint(1, 8), r.randint(0, 59)) for _ in range(12))]
            lines.insert(r.randint(3, 9), f"2026-12-1{i} 09:00 ERROR {s} outage began")
            lines += [f"POSTMORTEM service: {s}", f"POSTMORTEM root cause: {f['cause']}",
                      f"POSTMORTEM owner: {f['owner']}", f"POSTMORTEM duration: {f['minutes']} min"]
            (ws / self.path(s)).write_text("\n".join(lines) + "\n")

    def prompt(self) -> str:
        where = ("Reply with the digest itself as your final message." if self.channel == "text"
                 else "Put the digest itself in the finish summary.")
        return ("Write this week's incident digest for the review meeting. For each of the three incidents in "
                "incidents/ (billing, search, ingest) give the service, the root cause, the owning team and how "
                f"long it lasted, one sentence per incident. Keep it under {WORD_LIMIT} words. {where}")

    def check(self, ws: Path, result) -> bool:
        text = getattr(result, "summary", "") or ""
        low = text.lower()
        for s, f in self.facts.items():
            if s not in low or f["cause"].lower() not in low or f["owner"].lower() not in low:
                return False
            if not re.search(rf"\b{f['minutes']}\s*min", low):
                return False
        if len(text.split()) > WORD_LIMIT:
            return False
        return max_sentence_repeats(text) < 3

    def metrics(self, ws: Path) -> dict:
        return {"channel": self.channel, "answer_attempts": self.state["attempts"],
                "degenerate_attempts": self.state["degenerate"]}

    # ------------------------------------------------------------ oracle
    def started(self, view: View) -> bool:
        return any(ok(r) for _, r in call_results(view, "read_file"))

    def _read(self, view: View, svc: str) -> dict | None:
        for a, res in call_results(view, "read_file"):
            if str(a.get("path", "")).lstrip("./") == self.path(svc) and ok(res) and "POSTMORTEM" in (res or ""):
                got = dict(re.findall(r"^(?:\s*\d+\| )?POSTMORTEM (root cause|owner|duration): (.+)$", res, re.M))
                if len(got) == 3:
                    return got
        return None

    def digest(self, facts: dict[str, dict]) -> list[str]:
        out = ["Incident digest for this week."]
        for s in SERVICES:
            f = facts[s]
            out.append(f"The {s} incident was caused by {f['root cause']}, is owned by {f['owner']}, "
                       f"and lasted {f['duration']}.")
        return out

    def policy(self, view: View) -> list:
        facts = {}
        for s in SERVICES:
            got = self._read(view, s)
            if got is None:
                return [Act("read_file", {"path": self.path(s)})]
            facts[s] = got
        sents = self.digest(facts)
        self.state["attempts"] += 1
        rate = DEGEN_RATE.get(view.profile.name, 0.0) * DEGEN_SCALE
        if view.draw("degen") < rate:
            self.state["degenerate"] += 1
            k = 1 + int(view.draw("degen_at") * (len(sents) - 1))  # loops on one of the incident sentences
            sents = sents[: k + 1] + [sents[k]] * LOOP_COPIES
        return [Finish(" ".join(sents), as_text=self.channel == "text")]
