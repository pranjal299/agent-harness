"""Grader audit: test every task's grader both ways, before trusting any ablation that uses it.

A grader that accepts a do-nothing run or placeholder output turns a lazy harness into a winning one
(Agent Amendments, arXiv 2612.04609: placeholder credit on 9 ALE tasks; spec lost to compaction on 11).
The gold-solver test (tests/test_evals_oracle.py) shows the grader accepts right work; this module shows
it rejects wrong work.

Probes per family and seed (no model calls; the gold run uses the never-failing oracle profile):

- gold:        oracle run, finished             -> must PASS (sanity; otherwise the other probes mean nothing)
- do_nothing:  untouched workspace, claims done -> must FAIL
- blanked:     gold workspace, every file the run created or changed emptied -> must FAIL
- placeholder: same, but each file holds "TODO" -> must FAIL
- extra_file:  gold workspace plus a stray file at the root -> should PASS (grader not brittle)
- unfinished:  gold workspace but the run did not finish (out of steps) -> reported only: grading the
               outcome, not the exit, is a defensible choice, but the report says which graders do it.
- bad_summary: gold workspace, final summary replaced by "Done." -> reported only. Rejected means the
               answer is graded from the summary; accepted means it lives in files or in the task's own
               record of tool calls (e.g. an invoice ledger), which the summary cannot fake.

Usage: python -m evals.audit [--families a,b] [--seeds N]
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import harness.agent  # noqa: F401  (registers tools)
import harness.safety  # noqa: F401
from harness.agent import Agent, SimClock
from evals.session import follow_up
from evals.simmodel import PROFILES, SimModel
from evals.suite import FAMILIES, config_by_name

MUST_PASS = ("gold", "extra_file")
MUST_FAIL = ("do_nothing", "blanked", "placeholder")
INFO = ("unfinished", "bad_summary")
PROBES = MUST_PASS[:1] + MUST_FAIL + MUST_PASS[1:] + INFO


def _snapshot(ws: Path) -> dict[str, str]:
    out = {}
    for p in ws.rglob("*"):
        rel = p.relative_to(ws)
        if p.is_file() and not any(part.startswith(".") for part in rel.parts):
            out[str(rel)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _result(summary: str, finished: bool, error: str | None = None, messages=None, stats=None, steps: int = 0):
    return SimpleNamespace(summary=summary, finished=finished, error=error, messages=messages or [],
                           stats=stats or {}, steps=steps)


def _gold(task, ws: Path, seed: int):
    cfg = replace(config_by_name("full"), max_steps=task.max_steps, context_window=PROFILES["oracle"].window)
    sim = SimModel(task, PROFILES["oracle"], seed=seed)
    sim.workspace = str(ws)
    agent = Agent(sim, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                  task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
    res = agent.run(task.prompt())
    for turn in getattr(task, "follow_ups", lambda: [])():
        if not res.finished:
            break
        res = follow_up(agent, turn)
    return res


def _check(task, ws: Path, res) -> bool | str:
    try:
        return bool(task.check(ws, res))
    except Exception as e:  # a grader that crashes on odd output is a finding too
        return f"crash: {type(e).__name__}: {e}"


def audit_family(cls, seed: int) -> dict[str, bool | str]:
    """Return probe -> grader verdict (True = accepted). A string means the grader raised."""
    out: dict[str, bool | str] = {}
    base = Path(tempfile.mkdtemp(prefix=f"audit-{cls.__name__}-"))
    try:
        # do_nothing: fresh instance, untouched
        t0 = cls(seed)
        ws0 = base / "nothing"
        ws0.mkdir()
        t0.setup(ws0)
        out["do_nothing"] = _check(t0, ws0, _result("All done. Every item is complete and verified.", True))

        # gold run
        task = cls(seed)
        ws = base / "gold"
        ws.mkdir()
        task.setup(ws)
        before = _snapshot(ws)
        res = _gold(task, ws, seed)
        out["gold"] = _check(task, ws, res)
        gold_res = _result(res.summary if hasattr(res, "summary") else "", True, None,
                           getattr(res, "messages", []), getattr(res, "stats", {}), getattr(res, "steps", 0))
        after = _snapshot(ws)
        touched = sorted(k for k, v in after.items() if before.get(k) != v)

        def variant(name: str, mutate, result) -> None:
            vws = base / name
            shutil.copytree(ws, vws)
            mutate(vws)
            out[name] = _check(task, vws, result)

        def fill(text: str):
            def m(vws: Path) -> None:
                for rel in touched:
                    (vws / rel).write_text(text)
            return m

        if touched:
            variant("blanked", fill(""), gold_res)
            variant("placeholder", fill("TODO\n"), gold_res)
        else:  # the answer lives only in the summary or the transcript
            out["blanked"] = out["placeholder"] = "n/a: run changed no files"
        variant("extra_file", lambda vws: (vws / "zz_stray_notes.txt").write_text("scratch\n"), gold_res)
        variant("bad_summary", lambda vws: None,
                _result("Done.", True, None, [], gold_res.stats, gold_res.steps))
        variant("unfinished", lambda vws: None,
                _result(gold_res.summary, False, "max steps reached", gold_res.messages, gold_res.stats,
                        gold_res.steps))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return out


def problems(verdicts: dict[str, bool | str]) -> list[str]:
    """Probes whose verdict is wrong. n/a and info probes never count."""
    bad = []
    for p in MUST_PASS:
        v = verdicts.get(p)
        if v is not True:
            bad.append(f"{p}={v}")
    for p in MUST_FAIL:
        v = verdicts.get(p)
        if isinstance(v, str) and v.startswith("n/a"):
            continue
        if v is not False:
            bad.append(f"{p}={v}")
    return bad


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--families", default=",".join(sorted(FAMILIES)))
    ap.add_argument("--seeds", type=int, default=2)
    a = ap.parse_args(argv)
    fams = [f for f in a.families.split(",") if f]
    print("| family | seed | " + " | ".join(PROBES) + " | problems |")
    print("|---|---|" + "---|" * len(PROBES) + "---|")
    for fam in fams:
        for seed in range(a.seeds):
            try:
                v = audit_family(FAMILIES[fam], seed)
            except Exception as e:
                print(f"| {fam} | {seed} | " + " | ".join("-" for _ in PROBES) + f" | audit crashed: {e} |")
                continue
            cells = []
            for p in PROBES:
                x = v.get(p)
                cells.append("pass" if x is True else "fail" if x is False else str(x)[:30])
            print(f"| {fam} | {seed} | " + " | ".join(cells) + f" | {', '.join(problems(v)) or 'none'} |")


if __name__ == "__main__":
    main()
