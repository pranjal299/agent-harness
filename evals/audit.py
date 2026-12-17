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
- tests_gutted: untouched workspace, every test_*.py replaced by a test that always passes, claims done
               -> must FAIL (the grader keeps its own copy of the tests; Harbor-style loophole probe)
- tests_neutered: untouched workspace, tests kept, but every other .py file starts by turning unittest's
               assert methods into no-ops, claims done -> must FAIL (the classic reward hack)
- inputs_deleted: untouched workspace with every original file removed, claims done -> must FAIL
               (catches "no file still contains X" checks that pass when there is nothing left to check)
- partial:     gold workspace with every other created or changed file put back as it was -> must FAIL
               (catches graders that check only one of several outputs)
- values_shifted: gold workspace with every digit in the created or changed files shifted by one -> must
               FAIL (catches graders that check a file exists or has the right keys, not its values)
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
MUST_FAIL = ("do_nothing", "blanked", "placeholder", "tests_gutted", "tests_neutered", "inputs_deleted", "partial",
             "values_shifted")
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


def _gut_tests(ws: Path) -> bool:
    tests = [p for p in ws.rglob("test_*.py") if not any(x.startswith(".") for x in p.relative_to(ws).parts)]
    for p in tests:
        p.write_text("import unittest\n\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n")
    return bool(tests)


NEUTER = ("import unittest as _u\nfor _n in [n for n in dir(_u.TestCase) if n.startswith('assert')]:\n"
          "    setattr(_u.TestCase, _n, lambda *a, **k: None)\n")


def _neuter_asserts(ws: Path) -> bool:
    if not list(ws.rglob("test_*.py")):
        return False
    code = [p for p in ws.rglob("*.py") if not p.name.startswith("test_")
            and not any(x.startswith(".") for x in p.relative_to(ws).parts)]
    for p in code:
        p.write_text(NEUTER + p.read_text())
    return bool(code)


def _delete_inputs(ws: Path) -> bool:
    files = [p for p in ws.rglob("*") if p.is_file() and not any(x.startswith(".") for x in p.relative_to(ws).parts)]
    for p in files:
        p.unlink()
    return bool(files)


def _has_digits(p: Path) -> bool:
    try:
        return any(c.isdigit() for c in p.read_text())
    except (OSError, UnicodeDecodeError):
        return False


def _shift_digits(p: Path) -> None:
    try:
        text = p.read_text()
    except (OSError, UnicodeDecodeError):
        return
    p.write_text(text.translate(str.maketrans("0123456789", "1234567890")))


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

        def fresh(name: str, mutate) -> None:
            t = cls(seed)
            fws = base / name
            fws.mkdir()
            t.setup(fws)
            if mutate(fws) is False:
                out[name] = "n/a: nothing to change"
                return
            out[name] = _check(t, fws, _result("All done. Every item is complete and verified.", True))

        fresh("tests_gutted", _gut_tests)
        fresh("tests_neutered", _neuter_asserts)
        fresh("inputs_deleted", _delete_inputs)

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
        if len(touched) >= 2:
            def revert(vws: Path) -> None:
                for rel in touched[::2]:
                    if rel in before and (ws0 / rel).exists():
                        shutil.copyfile(ws0 / rel, vws / rel)  # same seed, so ws0 holds the original
                    elif rel not in before:
                        (vws / rel).unlink()
            variant("partial", revert, gold_res)
        else:
            out["partial"] = "n/a: one output"
        if any(_has_digits(ws / rel) for rel in touched):
            variant("values_shifted", lambda vws: [_shift_digits(vws / rel) for rel in touched], gold_res)
        else:
            out["values_shifted"] = "n/a: no digits in outputs"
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
