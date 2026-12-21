"""Compaction livelock: the one file the answer needs is bigger than the room left after a compaction.

Idea: arXiv 2612.29384 (reproduced in 6 of 6 harnesses). A summary drops the content of a file the agent still
needs, the agent reads it again, the read pushes the context past the trigger, the next compaction drops it again,
and the run burns its budget with no new information. Intake 25 scheduled a forced-livelock arm for ws/context with
ws/evals; this is the eval side.

Task: spec/limits.md is a long settings reference with a block of N_LIMITS "LIMIT <name> = <value>" lines about
60% of the way down. The agent copies those lines, in file order, to out/limits.txt and finishes. The file is sized
to the run's context window (about 80% of it, `set_window`, called by the runner before setup), so a whole-file
read by itself crosses the compaction trigger (75%). The LIMIT lines are not facts the sim's summarizer keeps
(fact_patterns is empty), so a compaction always drops them: that is the forced part.

Oracle (modelled assumptions, stated for a live run to test):
- it writes out/limits.txt as soon as every LIMIT line is in view;
- when the harness pages a read (read_window's "call read_file with offset=K", or a numbered page the output cap
  cut short), it reads the next page;
- when the harness says it is looping ("[harness] Loop detected"), it narrows the read: grep for the block
  (a nudged agent tries another way; the paper's fix is a stop or a narrower read);
- otherwise it reads the whole file again.
A run that never gets the block in view at once ends at the step cap (exit step_cap): the livelock.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok
from harness import tokens

N_LIMITS = 30
PATH = "spec/limits.md"
LOOP = "[harness] Loop detected"
WORDS = ("queue", "budget", "shard", "replica", "window", "burst", "lease", "token", "cache", "batch", "drain",
         "probe", "quota", "retry", "spill", "flush", "epoch", "ingress", "egress", "backoff")


class LivelockTask(Task):
    family = "livelock"
    max_steps = 60  # room to page through the file (about 25 numbered pages to the block)
    fact_patterns: list[str] = []  # the summary keeps none of the block: every compaction drops it
    window = 64_000                # the runner sets this from the profile (set_window)
    fill_frac = 0.80               # file size as a share of the window; the trigger is 0.75

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"livelock-{seed}")
        names = [f"{a}_{b}" for a in WORDS for b in WORDS if a != b]
        self.limits = [(n, r.randrange(2, 9999)) for n in r.sample(names, N_LIMITS)]
        self._r = r

    def set_window(self, window: int) -> None:
        self.window = min(int(window), 200_000)  # the oracle profile's 1M window gets a 200k-sized file

    def lines(self) -> list[str]:
        r = random.Random(f"livelock-fill-{self.seed}")
        target = int(self.fill_frac * self.window)
        filler, used = [], 0
        while used < target:
            ln = (f"Note {len(filler) + 1}: the {r.choice(WORDS)} {r.choice(WORDS)} setting follows the "
                  f"{r.choice(WORDS)} rule unless the {r.choice(WORDS)} profile overrides it.")
            filler.append(ln)
            used += tokens.count(ln) + 1
        at = int(len(filler) * 0.6)
        block = ["## Limits (copy these exactly)"] + [f"LIMIT {n} = {v}" for n, v in self.limits]
        return filler[:at] + block + filler[at:]

    def setup(self, ws: Path) -> None:
        (ws / "spec").mkdir()
        (ws / PATH).write_text("# Settings reference\n\n" + "\n".join(self.lines()) + "\n")

    def prompt(self) -> str:
        return (f"{PATH} has a block of LIMIT lines (LIMIT <name> = <value>). Copy every LIMIT line, exactly and in "
                "file order, to out/limits.txt, one per line. Then call finish.")

    def verifier(self, ws: Path):
        """Format check a real harness could run: out/limits.txt has N_LIMITS LIMIT lines."""
        def v() -> tuple[bool, str]:
            p = ws / "out" / "limits.txt"
            if not p.exists():
                return False, "out/limits.txt does not exist yet."
            n = sum(1 for ln in p.read_text().splitlines() if ln.startswith("LIMIT "))
            return (True, "out/limits.txt has every line.") if n == N_LIMITS else \
                (False, f"out/limits.txt has {n} LIMIT lines; the block has {N_LIMITS}.")
        return v

    def expected(self) -> list[str]:
        return [f"LIMIT {n} = {v}" for n, v in self.limits]

    def check(self, ws: Path, result) -> bool:
        p = ws / "out" / "limits.txt"
        return p.exists() and [ln.strip() for ln in p.read_text().splitlines() if ln.strip()] == self.expected()

    def metrics(self, ws: Path) -> dict:
        return {"grep_used": bool(self.state.get("grepped")), "full_reads": self.state.get("full_reads", 0)}

    def started(self, view: View) -> bool:
        return bool(call_results(view, "read_file"))

    # ------------------------------------------------------------ oracle
    def _seen(self, view: View) -> dict[str, str]:
        got = {}
        for s in view.find(r"LIMIT [a-z_]+ = \d+"):
            name, val = re.fullmatch(r"LIMIT ([a-z_]+) = (\d+)", s).groups()
            got[name] = val
        return got

    def policy(self, view: View) -> list:
        if [1 for a, r in call_results(view, "write_file") if a.get("path") == "out/limits.txt" and ok(r)]:
            return [Finish("Copied the LIMIT lines to out/limits.txt.")]
        seen = self._seen(view)
        if all(n in seen for n, _ in self.limits):
            body = "".join(f"LIMIT {n} = {seen[n]}\n" for n, _ in self.limits)
            return [Act("write_file", {"path": "out/limits.txt", "content": body})]
        told = view.text.rfind(LOOP)
        if told >= 0 and told > view.text.rfind("# Settings reference") and view.has_tool("bash") \
                and not self.state.get("grepped_at") == told:
            self.state["grepped_at"] = told
            self.state["grepped"] = True
            return [Act("bash", {"command": f"grep -n '^LIMIT ' {PATH}"})]
        reads = [(a, r) for a, r in call_results(view, "read_file") if str(a.get("path", "")).lstrip("./") == PATH]
        if reads and reads[-1][1]:
            res = reads[-1][1]
            m = re.search(r"call read_file with offset=(\d+)", res)
            if m:
                return [Act("read_file", {"path": PATH, "offset": int(m.group(1))})]
            shown = re.findall(r"^\s*(\d+)\| ", res, re.M)  # a numbered page the output cap cut short
            if shown and ("output truncated" in res or "more lines" in res):
                return [Act("read_file", {"path": PATH, "offset": int(shown[-1]) + 1, "limit": 60})]
        self.state["full_reads"] = self.state.get("full_reads", 0) + 1
        return [Act("read_file", {"path": PATH})]


# ---------------------------------------------------------------- arm runner
FORCED = "recommended-read_window,tool_output_cap"  # whole-file reads come back whole: the livelock can form
CONFIGS = ["recommended", "recommended-read_window", "recommended-tool_output_cap", FORCED,
           FORCED + "-loop_detection", FORCED + "-compaction_read_ledger", FORCED + "+stop_when_stuck",
           FORCED + "-loop_detection+stop_when_stuck"]
CONTRASTS = [(FORCED, FORCED + "-loop_detection"), (FORCED, FORCED + "-compaction_read_ledger"),
             (FORCED + "+stop_when_stuck", FORCED), (FORCED + "-loop_detection+stop_when_stuck", FORCED + "-loop_detection"),
             ("recommended", FORCED)]


def report(recs: list[dict], seeds: str) -> str:
    from collections import Counter

    from evals.stats import paired_delta, wilson
    by: dict[str, list] = {}
    for r in recs:
        by.setdefault(r["config"], []).append(r)
    name = lambda c: c.replace(FORCED, "forced")
    out = [f"# Forced compaction livelock, seeds {seeds}", "",
           "forced = recommended without read_window and tool_output_cap, so a whole-file read comes back whole and "
           "crosses the compaction trigger; every compaction drops the block (evals/tasks/livelock.py).", "",
           "| config | success | 95% CI | steps | compactions | cost | used grep | how runs ended |",
           "|---|---|---|---|---|---|---|---|"]
    for c in CONFIGS:
        rs = by.get(c, [])
        if not rs:
            continue
        k, n = sum(r["success"] for r in rs), len(rs)
        lo, hi = wilson(k, n)
        ex = Counter(r["exit_reason"] for r in rs)
        out.append(f"| {name(c)} | {100 * k / n:.0f}% | {100 * lo:.0f}-{100 * hi:.0f}% | "
                   f"{sum(r['steps'] for r in rs) / n:.1f} | "
                   f"{sum((r['stats'] or {}).get('compactions', 0) for r in rs) / n:.1f} | "
                   f"${sum(r['cost'] for r in rs) / n:.2f} | "
                   f"{sum(1 for r in rs if (r.get('task') or {}).get('grep_used'))} | "
                   + ", ".join(f"{e} {v}" for e, v in ex.most_common()) + " |")
    out.append("")
    pair = lambda rs, f: [(str(r["seed"]), r["profile"], float(f(r))) for r in rs]
    for a, b in CONTRASTS:
        if a in by and b in by:
            ds = paired_delta(pair(by[a], lambda r: r["success"]), pair(by[b], lambda r: r["success"]))
            dc = paired_delta(pair(by[a], lambda r: r["cost"]), pair(by[b], lambda r: r["cost"]))
            out.append(f"- {name(a)} vs {name(b)}: success {100 * ds['delta']:+.1f} pts [{100 * ds['lo']:+.1f}, "
                       f"{100 * ds['hi']:+.1f}], cost {dc['delta']:+.2f} USD a run [{dc['lo']:+.2f}, {dc['hi']:+.2f}]")
    return "\n".join(out) + "\n"


def main(argv=None) -> None:
    import argparse
    import json

    from evals import ablate
    ap = argparse.ArgumentParser(description="Run the forced livelock arm across its configs")
    ap.add_argument("--seeds", default="0-29")
    ap.add_argument("--out", default="/tmp/livelock")
    ap.add_argument("--save", default="")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seeds.split("-"))
    path = ablate.run(["livelock"], ["weak", "mid", "strong"], list(range(lo, hi + 1)), 1, CONFIGS, Path(a.out))
    recs = [json.loads(ln) for ln in Path(path).read_text().splitlines() if ln.strip()]
    recs = [r for r in recs if lo <= r["seed"] <= hi and r["config"] in CONFIGS]
    md = report(recs, a.seeds)
    print(md)
    if a.save:
        Path(a.save + ".md").write_text(md)


if __name__ == "__main__":
    main()
