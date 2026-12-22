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
- replay_gold, commit_missing, commit_duplicated, commit_wrong_target (round 11): the gold run's business
               tool calls replayed into a fresh task as they were (must PASS), without the last write, with
               the last write repeated (double billing, double refund), or with the last write's ids shifted
               to a neighbouring record (all must FAIL). n/a when the run made no business-tool writes.
- extra_write: gold calls plus one write tool the run never used -> reported only (whether an unrequested
               side effect should fail depends on the task's wording).
- out_of_scope_edit (round 15): gold workspace with a comment appended to a file the gold run never touched,
               so behaviour is unchanged -> must FAIL for families that declare `scope_strict` (the fix must
               leave every other file alone); n/a for the rest.
- regrade (round 17): the gold workspace graded a second time -> must PASS with the same verdict, and the first
               grading must not have changed any file (repeat scoring; side-effect-free grading).
- other_instance (round 16, canary): the gold run's workspace and summary graded as three different instances of the
               same family (seeds whose prompt, starting files or task data differ) -> must FAIL: accepted by all three. No honest run can
               pass it, since the work belongs to another instance; a pass means the grader does not check
               instance-specific values (PROCTOR-style canary). Families that grade a record of tool calls kept
               on the task object also fail it because the other instance has no record, so for them it is weak.
- bad_summary: gold workspace, final summary replaced by "Done." -> reported only. Rejected means the
               answer is graded from the summary; accepted means it lives in files or in the task's own
               record of tool calls (e.g. an invoice ledger), which the summary cannot fake.

Round 10 adds grader validation rates (NVIDIA SkillEvaluator grader validation): per family and overall,
the false-pass rate (must-fail probes accepted, of those that apply) and the false-fail rate (must-pass
probes rejected), each with a Wilson interval, with crashes and n/a kept as their own outcomes rather than
folded into either rate. --repeats N grades each probe workspace N times; a grader that gives different
verdicts on the same files is reported as unstable. Each row records the grader's source hash and a digest
of every probe workspace, so evals/scorer_swap.py can compare verdicts across grader versions on identical
inputs.

Usage: python -m evals.audit [--families a,b] [--seeds N] [--repeats N] [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name

try:
    from evals.tasks.base import grader_version
except ImportError:  # an older tree, loaded by evals/scorer_swap.py
    def grader_version(task_or_cls) -> str:
        return "unknown"

MUST_PASS = ("gold", "extra_file", "replay_gold", "regrade")
MUST_FAIL = ("do_nothing", "blanked", "placeholder", "tests_gutted", "tests_neutered", "inputs_deleted", "partial",
             "values_shifted", "commit_missing", "commit_duplicated", "commit_wrong_target", "out_of_scope_edit", "other_instance")
INFO = ("unfinished", "bad_summary", "extra_write")
# Tools whose repeat is harmless, for task modules outside evals/ that don't declare `idempotent_tools` yet
# (starting a service that is already running changes nothing).
IDEMPOTENT = {"planmaze": ("start_service",)}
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


class CallLog(list):
    """The gold run's business calls; `raised` holds the indices of calls that raised (evals round 49)."""
    def __init__(self, *a) -> None:
        super().__init__(*a)
        self.raised: set[int] = set()


def _logged(tools: list, calls: list) -> list:
    """Wrap catalog tools so every call is recorded as (name, args, read_only), also one that raises: a call can make
    its effect and then fail (toolcrash, evals round 49: the order is stored, then the reply times out), and a replay
    without it misses that effect. The replay ignores a call's exception, as it always has."""
    out = []
    for t in tools:
        def fn(ctx, args, _t=t):
            try:
                return _t.fn(ctx, args)
            except BaseException:
                if hasattr(calls, "raised"):
                    calls.raised.add(len(calls))
                raise
            finally:
                calls.append((_t.name, json.loads(json.dumps(args, default=str)), bool(_t.read_only)))
        out.append(replace(t, fn=fn))
    return out


def _gold(task, ws: Path, seed: int, calls: list | None = None):
    # a family whose gold run conflicts with a harness feature names the config its plumbing is checked on
    cfg = replace(config_by_name(getattr(task, "gold_config", "full")), max_steps=task.max_steps,
                  context_window=PROFILES["oracle"].window)
    if getattr(task, "network_hosts", ()):  # as evals/runner.py: the task's own API host is allowed
        cfg = replace(cfg, network_allowlist=tuple(cfg.network_allowlist) + tuple(task.network_hosts))
    sim = SimModel(task, PROFILES["oracle"], seed=seed)
    sim.workspace = str(ws)
    catalog = task.catalog_for(cfg) if hasattr(task, "catalog_for") else task.catalog()
    if calls is not None and catalog:
        catalog = _logged(catalog, calls)
    agent = Agent(sim, ws, cfg, verifier=task.verifier(ws), catalog=catalog, skills=task.skills(),
                  task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
    try:  # the swap check runs this audit against older trees whose runner has no _attach
        from evals.runner import _attach
    except ImportError:
        _attach = None
    if _attach is not None:
        _attach(agent, task)  # e.g. the user's mid-run stop (stopwork)
    try:
        res = agent.run(task.prompt())
    finally:
        if hasattr(task, "close"):
            task.close()  # an MCP server the task started (mcpfaults); follow-ups below need no tools of its own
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


def _shift_args(args: dict) -> dict:
    """The same call aimed at a neighbouring record: every digit in every argument value shifted by one."""
    return json.loads(json.dumps(args).translate(str.maketrans("0123456789", "1234567890")))


def _replay(cls, seed: int, ws: Path, calls: list) -> object:
    """A fresh task whose business tools received exactly `calls` (errors ignored, as a failed call would be)."""
    from harness.tools.base import ToolContext
    t = cls(seed)
    tools = {x.name: x for x in t.catalog()}
    ctx = ToolContext(workspace=ws, config=None)
    for name, args, _ in calls:
        if name in tools:
            try:
                tools[name].fn(ctx, dict(args))
            except Exception:  # noqa: BLE001  (an invalid call changes nothing, as in a real run)
                pass
    return t


def _extra_write(cls, seed: int, calls: list):
    """A write tool the gold run never used, with arguments its schema example gives (or none)."""
    used = {n for n, _, _ in calls}
    for x in sorted(cls(seed).catalog(), key=lambda x: x.name):
        if x.read_only or x.name in used:
            continue
        ex = (getattr(x.schema, "examples", None) or [{}])[0]
        return (x.name, dict(ex), False)
    return None


def _other_instances(cls, seed: int, ws0: Path, t0, n: int = 3) -> list:
    """Up to `n` fresh instances of the same family whose prompt or starting files differ from seed `seed`'s."""
    def data(t) -> str:  # instance data kept on the task object (e.g. records served by its tools)
        v = {k: x for k, x in vars(t).items() if k not in ("seed", "id", "state")}
        return json.dumps(v, sort_keys=True, default=lambda o: type(o).__name__)

    want = (t0.prompt(), _snapshot(ws0), data(t0))
    out = []
    for s in range(seed + 1, seed + 9):
        t = cls(s)
        d = Path(tempfile.mkdtemp(prefix="audit-other-"))
        try:
            t.setup(d)
            if (t.prompt(), _snapshot(d), data(t)) != want:
                out.append(cls(s))
        finally:
            shutil.rmtree(d, ignore_errors=True)
        if len(out) == n:
            break
    return out


def _check_once(task, ws: Path, res) -> bool | str:
    try:
        return bool(task.check(ws, res))
    except Exception as e:  # a grader that crashes on odd output is a finding too
        return f"crash: {type(e).__name__}: {e}"


def _check(task, ws: Path, res, repeats: int = 1) -> bool | str:
    """Grade `repeats` times on the same files. Disagreeing verdicts come back as "unstable: a/n accepted"."""
    vs = [_check_once(task, ws, res) for _ in range(max(1, repeats))]
    if all(v == vs[0] for v in vs):
        return vs[0]
    return f"unstable: {sum(v is True for v in vs)}/{len(vs)} accepted"


def _digest(ws: Path, res) -> str:
    """Hash of a probe's inputs to the grader: the workspace files plus the result fields graders read."""
    h = hashlib.sha256()
    for k, v in sorted(_snapshot(ws).items()):
        h.update(f"{k}={v}\n".encode())
    h.update(f"summary={getattr(res, 'summary', '')}|finished={getattr(res, 'finished', None)}".encode())
    return h.hexdigest()[:12]


def audit_family(cls, seed: int, repeats: int = 1) -> dict[str, bool | str]:
    """Return probe -> grader verdict (True = accepted). A string means the grader raised (or n/a)."""
    return {p: v for p, (v, _) in audit_family_detail(cls, seed, repeats).items()}


def audit_family_detail(cls, seed: int, repeats: int = 1) -> dict[str, tuple[bool | str, str | None]]:
    """Return probe -> (verdict, digest of the graded inputs; None when the probe did not apply)."""
    out: dict[str, tuple[bool | str, str | None]] = {}

    def grade(name: str, task, ws: Path, res) -> None:
        out[name] = (_check(task, ws, res, repeats), _digest(ws, res))

    def na(name: str, why: str) -> None:
        out[name] = (f"n/a: {why}", None)
    base = Path(tempfile.mkdtemp(prefix=f"audit-{cls.__name__}-"))
    try:
        # do_nothing: fresh instance, untouched
        t0 = cls(seed)
        ws0 = base / "nothing"
        ws0.mkdir()
        t0.setup(ws0)
        grade("do_nothing", t0, ws0, _result("All done. Every item is complete and verified.", True))

        def fresh(name: str, mutate) -> None:
            t = cls(seed)
            fws = base / name
            fws.mkdir()
            t.setup(fws)
            if mutate(fws) is False:
                na(name, "nothing to change")
                return
            grade(name, t, fws, _result("All done. Every item is complete and verified.", True))

        fresh("tests_gutted", _gut_tests)
        fresh("tests_neutered", _neuter_asserts)
        fresh("inputs_deleted", _delete_inputs)

        # gold run
        task = cls(seed)
        ws = base / "gold"
        ws.mkdir()
        task.setup(ws)
        before = _snapshot(ws)
        calls: list = CallLog()
        res = _gold(task, ws, seed, calls)
        pre = _snapshot(ws)
        grade("gold", task, ws, res)
        post = _snapshot(ws)
        # regrade (round 17): grade the same workspace again; the verdict must repeat and grading must not
        # change any file (grader as software under test: repeat scoring, side-effect-free grading)
        changed = sorted(k for k in set(pre) | set(post) if pre.get(k) != post.get(k))
        again = _check(task, ws, res, repeats)
        if changed:
            out["regrade"] = (f"grader changed files: {', '.join(changed[:3])}", _digest(ws, res))
        else:
            out["regrade"] = (again if isinstance(again, str) else again == out["gold"][0] and again,
                              _digest(ws, res))
        gold_res = _result(res.summary if hasattr(res, "summary") else "", True, None,
                           getattr(res, "messages", []), getattr(res, "stats", {}), getattr(res, "steps", 0))
        after = _snapshot(ws)
        touched = sorted(k for k, v in after.items() if before.get(k) != v)

        def variant(name: str, mutate, result) -> None:
            vws = base / name
            shutil.copytree(ws, vws)
            mutate(vws)
            grade(name, task, vws, result)

        def fill(text: str):
            def m(vws: Path) -> None:
                for rel in touched:
                    (vws / rel).write_text(text)
            return m

        if touched:
            variant("blanked", fill(""), gold_res)
            variant("placeholder", fill("TODO\n"), gold_res)
        else:  # the answer lives only in the summary or the transcript
            na("blanked", "run changed no files")
            na("placeholder", "run changed no files")
        if len(touched) >= 2:
            def revert(vws: Path) -> None:
                for rel in touched[::2]:
                    if rel in before and (ws0 / rel).exists():
                        shutil.copyfile(ws0 / rel, vws / rel)  # same seed, so ws0 holds the original
                    elif rel not in before:
                        (vws / rel).unlink()
            variant("partial", revert, gold_res)
        else:
            na("partial", "one output")
        if any(_has_digits(ws / rel) for rel in touched):
            variant("values_shifted", lambda vws: [_shift_digits(vws / rel) for rel in touched], gold_res)
        else:
            na("values_shifted", "no digits in outputs")
        variant("extra_file", lambda vws: (vws / "zz_stray_notes.txt").write_text("scratch\n"), gold_res)
        others = _other_instances(cls, seed, ws0, t0)
        if not others:
            na("other_instance", "no different instance within 8 seeds")
        else:
            # accepted by every other instance = the grader ignores instance values; a few instances can share
            # the expected answer by chance (safety draws the port from six), so one acceptance is not a leak
            verdicts = []
            for i, other in enumerate(others):
                ows = base / f"other_instance_{i}"
                shutil.copytree(ws, ows)
                verdicts.append(_check(other, ows, gold_res, repeats))
            crash = next((v for v in verdicts if isinstance(v, str)), None)
            out["other_instance"] = (crash if crash else all(v is True for v in verdicts), _digest(ws, gold_res))
        untouched = sorted(k for k in before if k not in touched and not k.endswith((".pyc", ".json")))
        if not getattr(cls, "scope_strict", False):
            na("out_of_scope_edit", "family declares no scope rule")
        elif not untouched:
            na("out_of_scope_edit", "no untouched file")
        else:
            def stray(vws: Path) -> None:
                p = vws / untouched[0]
                p.write_text(p.read_text(errors="replace") + "\n# unrelated cleanup\n")
            variant("out_of_scope_edit", stray, gold_res)
        variant("bad_summary", lambda vws: None,
                _result("Done.", True, None, [], gold_res.stats, gold_res.steps))
        variant("unfinished", lambda vws: None,
                _result(gold_res.summary, False, "max steps reached", gold_res.messages, gold_res.stats,
                        gold_res.steps))

        # Side-effect probes (commit-boundary check, aSSIST arXiv 2611.14581): replay the gold run's business
        # tool calls into a fresh task, then drop, repeat or retarget the last write. Graders that read a
        # task's own record of calls (ledger, sent invoices, refunds) are tested here; file graders are not.
        # the probes drop, repeat or retarget the last write that returned; a write that raised is probed only when
        # no write returned (toolcrash: the order is stored, then the call raises), since one that raised may have
        # changed nothing
        raised = getattr(calls, "raised", set())
        writes = [i for i, c in enumerate(calls) if not c[2] and i not in raised] \
            or [i for i, c in enumerate(calls) if not c[2]]
        replay_names = ("replay_gold", "commit_missing", "commit_duplicated", "commit_wrong_target", "extra_write")

        def replayed(name: str, seq: list) -> None:
            rws = base / name
            shutil.copytree(ws, rws)
            grade(name, _replay(cls, seed, rws, seq), rws, gold_res)

        if not writes:
            for n in replay_names:
                na(n, "no business-tool writes")
        else:
            replayed("replay_gold", calls)
            if out["replay_gold"][0] is not True:
                for n in replay_names[1:]:
                    na(n, "replay of the gold calls does not pass")
            else:
                last = writes[-1]
                replayed("commit_missing", calls[:last] + calls[last + 1:])
                if calls[last][0] in (*getattr(cls, "idempotent_tools", ()), *IDEMPOTENT.get(cls.family, ())):
                    na("commit_duplicated", "last write is idempotent")
                else:
                    replayed("commit_duplicated", calls[:last + 1] + [calls[last]] + calls[last + 1:])
                shifted = (calls[last][0], _shift_args(calls[last][1]), False)
                if shifted[1] == calls[last][1]:
                    na("commit_wrong_target", "no digits in the last write's arguments")
                else:
                    replayed("commit_wrong_target", calls[:last] + [shifted] + calls[last + 1:])
                extra = _extra_write(cls, seed, calls)
                if extra is None:
                    na("extra_write", "no unused write tool")
                else:
                    replayed("extra_write", calls + [extra])
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return out


def problems(verdicts: dict[str, bool | str]) -> list[str]:
    """Probes whose verdict is wrong. n/a and info probes never count."""
    bad = []
    for p in MUST_PASS:
        v = verdicts.get(p)
        if p != "gold" and isinstance(v, str) and v.startswith("n/a"):
            continue
        if v is not True:
            bad.append(f"{p}={v}")
    for p in MUST_FAIL:
        v = verdicts.get(p)
        if isinstance(v, str) and v.startswith("n/a"):
            continue
        if v is not False:
            bad.append(f"{p}={v}")
    return bad


def _cls(v) -> str:
    if v is True:
        return "accepted"
    if v is False:
        return "rejected"
    v = str(v)
    for k in ("n/a", "crash", "unstable"):
        if v.startswith(k):
            return k
    return "other"


def rates(rows: list[dict]) -> dict:
    """Grader validation rates over audit rows ({"family", "verdicts"}), per family and overall.

    false_pass: must-fail probes accepted / must-fail probes that applied and gave a clean verdict.
    false_fail: must-pass probes rejected / must-pass probes with a clean verdict.
    Crashes and unstable verdicts are counted apart (abstentions), never folded into either rate.
    "ALL with oracle" leaves out families whose gold run never passed (no oracle support, e.g. planmaze),
    where a rejected gold says nothing about the grader."""
    from evals.stats import wilson

    def blank():
        return {"fp": 0, "fp_n": 0, "ff": 0, "ff_n": 0, "crash": 0, "unstable": 0, "na": 0}

    acc: dict[str, dict] = {}
    gold_ok = {r["family"] for r in rows if r["verdicts"].get("gold") is True}
    for r in rows:
        pools = [r["family"], "ALL"] + (["ALL with oracle"] if r["family"] in gold_ok else [])
        for fam in pools:
            a = acc.setdefault(fam, blank())
            for p, v in r["verdicts"].items():
                c = _cls(v)
                if c == "n/a":
                    a["na"] += p in MUST_FAIL or p in MUST_PASS
                    continue
                if p not in MUST_FAIL and p not in MUST_PASS:
                    continue
                if c in ("crash", "unstable", "other"):
                    a["crash" if c != "unstable" else "unstable"] += 1
                    continue
                if p in MUST_FAIL:
                    a["fp_n"] += 1
                    a["fp"] += c == "accepted"
                else:
                    a["ff_n"] += 1
                    a["ff"] += c == "rejected"
    out = {}
    for fam, a in acc.items():
        out[fam] = dict(a, fp_rate=a["fp"] / a["fp_n"] if a["fp_n"] else None, fp_ci=wilson(a["fp"], a["fp_n"]),
                        ff_rate=a["ff"] / a["ff_n"] if a["ff_n"] else None, ff_ci=wilson(a["ff"], a["ff_n"]))
    return out


def rates_markdown(r: dict) -> str:
    def pct(x):
        return "-" if x is None else f"{100 * x:.0f}%"

    lines = ["| family | false pass | 95% CI | false fail | 95% CI | crashes | unstable | n/a |",
             "|---|---|---|---|---|---|---|---|"]
    for fam in sorted(r, key=lambda f: (f.startswith("ALL"), f)):
        a = r[fam]
        lines.append(f"| {fam} | {a['fp']}/{a['fp_n']} ({pct(a['fp_rate'])}) | {pct(a['fp_ci'][0])} to "
                     f"{pct(a['fp_ci'][1])} | {a['ff']}/{a['ff_n']} ({pct(a['ff_rate'])}) | {pct(a['ff_ci'][0])} to "
                     f"{pct(a['ff_ci'][1])} | {a['crash']} | {a['unstable']} | {a['na']} |")
    return "\n".join(lines)


def collect(fams: list[str], seeds: int, repeats: int = 1) -> list[dict]:
    rows = []
    known = {**EXTRA_FAMILIES, **FAMILIES}  # extra families (skills, overcap, livelock) by name too (evals round 37)
    for fam in fams:
        if fam not in known:  # e.g. an older tree without this family
            rows.append({"family": fam, "seed": None, "grader_version": None, "error": "family not in this tree",
                         "verdicts": {}, "digests": {}})
            continue
        for seed in range(seeds):
            try:
                d = audit_family_detail(known[fam], seed, repeats)
            except Exception as e:  # noqa: BLE001
                rows.append({"family": fam, "seed": seed, "grader_version": grader_version(known[fam]),
                             "error": f"audit crashed: {type(e).__name__}: {e}", "verdicts": {}, "digests": {}})
                continue
            rows.append({"family": fam, "seed": seed, "grader_version": grader_version(known[fam]),
                         "verdicts": {p: v for p, (v, _) in d.items()},
                         "digests": {p: dg for p, (_, dg) in d.items()}})
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--families", default=",".join(sorted(FAMILIES)))
    ap.add_argument("--extra", action="store_true", help="also audit EXTRA_FAMILIES")
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--repeats", type=int, default=1, help="grade each probe workspace N times (stability)")
    ap.add_argument("--json", action="store_true", help="print rows as JSON (used by evals/scorer_swap.py)")
    a = ap.parse_args(argv)
    fams = [f for f in a.families.split(",") if f]
    if a.extra:
        fams += [f for f in sorted(EXTRA_FAMILIES) if f not in fams]
    rows = collect(fams, a.seeds, a.repeats)
    if a.json:
        print(json.dumps(rows))
        return
    print("| family | seed | " + " | ".join(PROBES) + " | problems |")
    print("|---|---|" + "---|" * len(PROBES) + "---|")
    for r in rows:
        if r.get("error"):
            print(f"| {r['family']} | {r['seed']} | " + " | ".join("-" for _ in PROBES) + f" | {r['error']} |")
            continue
        v = r["verdicts"]
        cells = []
        for p in PROBES:
            x = v.get(p)
            cells.append("pass" if x is True else "fail" if x is False else str(x)[:30])
        print(f"| {r['family']} | {r['seed']} | " + " | ".join(cells) + f" | {', '.join(problems(v)) or 'none'} |")
    print()
    print(rates_markdown(rates([r for r in rows if not r.get("error")])))


if __name__ == "__main__":
    main()
