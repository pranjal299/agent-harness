"""Ablation driver: families x profiles x task seeds x repeats x configs, over a process pool.

    python -m evals.ablate --families bugfix --profiles weak,mid,strong --seeds 10 --repeats 1 \
        --configs loo --out results/run1

Config sets ("--configs"):
  loo    full, minimal, full-without-each-flag ("-flag"), and full-with-each-default-off-flag ("full+flag")
         <- the keep/drop evidence
  solo   minimal, and minimal-with-each-flag ("+flag")
  all    loo + solo
  groups full and minimal with each idea group (evals/suite.py GROUPS) removed / added alone
  a comma list of names, e.g. "full,-compaction,+subagents"

Flags come from config.all_flags(), so flags that workstreams register are picked up without
editing this file. Episodes append to episodes.jsonl as they finish; rerunning with the same
--out skips jobs already done, so a long run can be stopped and resumed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path


def _import_packages() -> None:
    # Importing the agent pulls in the workstream packages, which register their flags.
    import harness.agent  # noqa: F401
    try:
        import harness.safety  # noqa: F401
    except ImportError:
        pass


def config_names(spec: str, families_flags: list[str] | None = None) -> list[str]:
    from harness.config import all_flags

    from harness.config import HarnessConfig

    flags = families_flags or all_flags()
    full = HarnessConfig.full()
    # "-flag" for a flag that is off in full is just full again, so test default-off flags as "full+flag"
    ablate = [f"-{f}" if full.on(f) else f"full+{f}" for f in flags]
    if spec == "loo":
        return ["full", "full~aa", "minimal"] + ablate
    if spec == "solo":
        return ["minimal"] + [f"+{f}" for f in flags]
    if spec == "groups":
        from evals.suite import GROUPS

        return ["full", "minimal"] + [f"-@{g}" for g in GROUPS] + [f"+@{g}" for g in GROUPS]
    if spec == "all":
        return ["full", "full~aa", "minimal"] + ablate + [f"+{f}" for f in flags]
    return [s.strip() for s in spec.split(",") if s.strip()]


def _job(args: tuple) -> dict:
    family, seed, repeat, cfg_name, profile = args
    _import_packages()
    from evals.runner import run_episode
    from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
    from evals.userstyle import style_family

    t0 = time.perf_counter()
    cls = FAMILIES.get(family) or EXTRA_FAMILIES.get(family) or style_family(family)
    if cls is None:
        raise KeyError(f"unknown family {family!r}")
    r = run_episode(cls, seed, config_by_name(cfg_name), profile, repeat=repeat)
    r["config"] = cfg_name
    r["wall_s"] = time.perf_counter() - t0
    return r


def job_key(r: dict) -> tuple:
    return (r["family"], r["seed"], r.get("repeat", 0), r["config"], r["profile"])


def code_stamp() -> str:
    """Hash of the harness and evals source (evals round 47). A resumed run reuses episodes only when it matches: in
    round 47 a map update reused 1,476 base episodes from before lead round 51, whose new default-on flag changed
    the base those flips are compared with."""
    import hashlib
    root = Path(__file__).resolve().parent.parent
    h = hashlib.sha1()
    for p in sorted([*root.glob("harness/**/*.py"), *root.glob("evals/**/*.py")]):
        if "__pycache__" not in p.parts:
            h.update(str(p.relative_to(root)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:12]


def run(families: list[str], profiles: list[str], seeds: list[int], repeats: int, configs: list[str],
        out: Path, workers: int = 4, quiet: bool = False) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "episodes.jsonl"
    stamp = code_stamp()
    try:
        old = json.loads((out / "run.json").read_text()).get("code")
    except (OSError, ValueError):
        old = None
    if path.exists() and old != stamp:  # episodes from other code: keep them aside, never reuse them
        path.rename(out / f"episodes.{old or 'unstamped'}.jsonl")
        if not quiet:
            print(f"{out}: earlier episodes came from other code ({old or 'no stamp'}); starting fresh",
                  file=sys.stderr)
    done: set[tuple] = set()
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                done.add(job_key(json.loads(line)))
    jobs = [(f, s, r, c, p) for f in families for p in profiles for c in configs for s in seeds
            for r in range(repeats) if (f, s, r, c, p) not in done]
    (out / "run.json").write_text(json.dumps({"families": families, "profiles": profiles, "seeds": seeds,
                                               "repeats": repeats, "configs": configs, "code": stamp}, indent=1))
    if not quiet:
        print(f"{len(jobs)} episodes to run ({len(done)} already done) on {workers} workers", file=sys.stderr)
    t0 = time.perf_counter()
    with path.open("a") as fh:
        if workers <= 1:
            it = map(_job, jobs)
            pool = None
        else:
            pool = Pool(workers)
            it = pool.imap_unordered(_job, jobs, chunksize=4)
        try:
            for i, r in enumerate(it, 1):
                fh.write(json.dumps(r, default=str) + "\n")
                fh.flush()
                if not quiet and (i % 50 == 0 or i == len(jobs)):
                    el = time.perf_counter() - t0
                    print(f"  {i}/{len(jobs)}  {el:.0f}s elapsed, ~{el / i * (len(jobs) - i):.0f}s left",
                          file=sys.stderr)
        finally:
            if pool:
                pool.close()
                pool.join()
    return path


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--families", default="all")
    ap.add_argument("--profiles", default="weak,mid,strong")
    ap.add_argument("--seeds", type=int, default=10, help="task instances per family (seeds 0..N-1)")
    ap.add_argument("--seed-start", type=int, default=0)
    ap.add_argument("--repeats", type=int, default=1, help="model-noise repeats per instance (pass^k)")
    ap.add_argument("--configs", default="loo")
    ap.add_argument("--out", type=Path, default=Path("results/latest"))
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--report", action="store_true", help="write the report when done")
    a = ap.parse_args(argv)
    _import_packages()
    from evals.suite import FAMILIES

    fams = list(FAMILIES) if a.families == "all" else a.families.split(",")
    path = run(fams, a.profiles.split(","), list(range(a.seed_start, a.seed_start + a.seeds)), a.repeats,
               config_names(a.configs), a.out, a.workers)
    if a.report:
        from evals import report

        report.write(path, a.out)


if __name__ == "__main__":
    main()
