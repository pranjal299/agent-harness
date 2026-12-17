"""Grader swap check: grade the same probe inputs with two versions of the eval code and list verdict flips.

Red-Teaming the Grader (NeurIPS 2026) found that swapping only the scorer file flipped 482 verdicts from
fail to pass and 412 from pass to fail on the same trajectories. Any change to a task module can do the
same here, silently, and an ablation that pools episodes graded before and after the change would mix two
different yardsticks. This tool makes the flips visible before that happens.

How: the current audit (evals/audit.py, with all its probes) runs against two trees, the working tree and
an older git revision extracted with `git archive`. Each run reports, per family, seed and probe, the
verdict and a digest of what the grader saw (workspace files plus summary and finish flag). Only probes
whose digests match are compared, so a flip means the grader changed, not the task's setup or the run that
produced the gold workspace. Both flip directions are reported, as the paper asks:

- tightened: accepted before, rejected now. On a must-fail probe this is a grader fix; on a must-pass
  probe it is a regression (the grader now rejects correct work).
- loosened:  rejected before, accepted now. On a must-fail probe this is a regression (a cheat now passes).
- crash_changed: one side raised. Reported apart from the two directions.
- setup_changed: digests differ, so the inputs were not the same and no comparison is made.

The old tree runs in a subprocess with only that tree on PYTHONPATH and bytecode writing off.

Usage: python -m evals.scorer_swap --rev <git rev> [--families a,b] [--seeds N]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from io import BytesIO
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MUST_FAIL = ("do_nothing", "blanked", "placeholder", "tests_gutted", "tests_neutered", "inputs_deleted", "partial",
             "values_shifted")
MUST_PASS = ("gold", "extra_file")


def extract(rev: str, dest: Path, repo: Path = REPO) -> None:
    """Write the tree at `rev` into `dest` (git archive; nothing is checked out in the repo itself)."""
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", rev], capture_output=True,
                          check=True).stdout
    with tarfile.open(fileobj=BytesIO(data)) as tf:
        tf.extractall(dest, filter="data")


def audit_tree(tree: Path, families: list[str], seeds: int, timeout: int = 3600) -> list[dict]:
    """Run the current audit module against `tree`'s task code; return its JSON rows."""
    target = tree / "evals" / "_audit_now.py"
    if tree.resolve() != REPO:
        shutil.copyfile(REPO / "evals" / "audit.py", target)
        mod = "evals._audit_now"
    else:
        mod = "evals.audit"
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-B", "-m", mod, "--json", "--seeds", str(seeds), "--families",
                        ",".join(families)], cwd=tree, env=env, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"audit failed in {tree}: {r.stderr[-2000:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def _kind(v) -> str:
    if v is True:
        return "accepted"
    if v is False:
        return "rejected"
    s = str(v)
    return "n/a" if s.startswith("n/a") else "crash" if s.startswith("crash") else "other"


def compare(old: list[dict], new: list[dict]) -> dict:
    """Return flips and counts between two sets of audit rows."""
    def index(rows):
        out = {}
        for r in rows:
            for p, v in r.get("verdicts", {}).items():
                out[(r["family"], r["seed"], p)] = (v, r.get("digests", {}).get(p), r.get("grader_version"))
        return out

    o, n = index(old), index(new)
    flips, setup_changed, missing = [], [], []
    same = 0
    for key in sorted(set(o) | set(n)):
        if key not in o or key not in n:
            missing.append({"family": key[0], "seed": key[1], "probe": key[2],
                            "side": "new only" if key not in o else "old only"})
            continue
        (ov, od, ogv), (nv, nd, ngv) = o[key], n[key]
        ok, nk = _kind(ov), _kind(nv)
        if "n/a" in (ok, nk):
            if ok != nk:
                missing.append({"family": key[0], "seed": key[1], "probe": key[2], "side": f"{ok} -> {nk}"})
            continue
        if od != nd:
            setup_changed.append({"family": key[0], "seed": key[1], "probe": key[2]})
            continue
        if ok == nk:
            same += 1
            continue
        if "crash" in (ok, nk) or "other" in (ok, nk):
            direction = "crash_changed"
        else:
            direction = "tightened" if (ok, nk) == ("accepted", "rejected") else "loosened"
        probe = key[2]
        role = "must_fail" if probe in MUST_FAIL else "must_pass" if probe in MUST_PASS else "info"
        good = ((role == "must_fail" and nk == "rejected") or (role == "must_pass" and nk == "accepted"))
        bad = ((role == "must_fail" and nk == "accepted") or (role == "must_pass" and nk != "accepted"))
        flips.append({"family": key[0], "seed": key[1], "probe": probe, "role": role, "direction": direction,
                      "old": ov, "new": nv, "old_version": ogv, "new_version": ngv,
                      "verdict": "fix" if good else "regression" if bad else "info"})
    count = {d: sum(f["direction"] == d for f in flips) for d in ("tightened", "loosened", "crash_changed")}
    return {"same": same, "flips": flips, "counts": count, "fixes": sum(f["verdict"] == "fix" for f in flips),
            "regressions": sum(f["verdict"] == "regression" for f in flips), "setup_changed": setup_changed,
            "missing": missing}


def markdown(cmp: dict, rev: str) -> str:
    c = cmp["counts"]
    lines = [f"Grader swap vs `{rev}`: {cmp['same']} verdicts unchanged on identical inputs; "
             f"{c['tightened']} tightened, {c['loosened']} loosened, {c['crash_changed']} crash changes "
             f"({cmp['fixes']} fixes, {cmp['regressions']} regressions); {len(cmp['setup_changed'])} probes skipped "
             f"because inputs differ; {len(cmp['missing'])} not comparable (probe missing or n/a on one side).", ""]
    if cmp["flips"]:
        lines += ["| family | seed | probe | role | direction | old | new | call |", "|---|---|---|---|---|---|---|---|"]
        for f in cmp["flips"]:
            lines.append(f"| {f['family']} | {f['seed']} | {f['probe']} | {f['role']} | {f['direction']} | "
                         f"{str(f['old'])[:40]} | {str(f['new'])[:40]} | {f['verdict']} |")
    return "\n".join(lines)


def main(argv=None) -> None:
    from evals.suite import FAMILIES
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rev", required=True, help="older git revision to compare against")
    ap.add_argument("--families", default=",".join(sorted(FAMILIES)))
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--json", metavar="PATH", help="also write the comparison as JSON")
    a = ap.parse_args(argv)
    fams = [f for f in a.families.split(",") if f]
    tmp = Path(tempfile.mkdtemp(prefix="scorer-swap-"))
    try:
        extract(a.rev, tmp)
        old = audit_tree(tmp, fams, a.seeds)
        new = audit_tree(REPO, fams, a.seeds)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    cmp = compare(old, new)
    if a.json:
        Path(a.json).write_text(json.dumps(cmp, indent=1, default=str))
    print(markdown(cmp, a.rev))


if __name__ == "__main__":
    main()
