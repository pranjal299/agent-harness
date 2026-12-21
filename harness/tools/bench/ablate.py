"""Small paired ablation runner for tool-layer flags (the full suite lives in evals/).

    python -m harness.tools.bench.ablate bugfix full -strict_schema --seeds 20
Config names: full, minimal, -flag, +flag (on top of minimal), full+flag (on top of full).
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import statistics as st

from harness.config import HarnessConfig


def config(name: str) -> HarnessConfig:
    """full, minimal, full+a,b, full-a,b; append @key=value,... to set parameters (values parsed as JSON)."""
    if "@" in name:
        import json
        base, params = name.split("@", 1)
        cfg = config(base)
        for kv in params.split(","):
            k, v = kv.split("=", 1)
            try:
                cfg.extra[k] = json.loads(v)
            except ValueError:
                cfg.extra[k] = v
        return cfg
    if name.startswith("full+"):
        return HarnessConfig.full().with_(*name[5:].split(","))
    if name.startswith("full-"):
        return HarnessConfig.full().without(*name[5:].split(","))
    from evals.suite import config_by_name
    return config_by_name(name)


def families() -> dict:
    from evals.suite import FAMILIES
    from harness.tools.bench.catalog_task import CatalogTask
    from harness.tools.bench.long_output_task import LongOutputTask
    return {**FAMILIES, "tools_catalog": CatalogTask, "tools_long_output": LongOutputTask}


def _group(job):
    """Run every config of one (family, seed, profile) in the same worker, in the same
    workspace path. evals/runner.py uses a random temp dir, and the path shows up in test
    tracebacks, which changes the simulated model's random draws, so episodes are not
    paired across configs (see docs/proposals/tools-eval-determinism.md)."""
    import os
    import shutil
    import evals.runner as R
    fam, seed, profile, cnames = job
    path = f"/tmp/evd/{fam}-{seed}-{profile}"

    real_mkdtemp = getattr(R.tempfile.mkdtemp, "real", R.tempfile.mkdtemp)

    def fixed_mkdtemp(suffix=None, prefix=None, dir=None):
        # Only the episode workspace (prefix "ev-") gets the fixed path; other temp dirs (autorun's hook
        # pin since tools round 96, sandbox homes) keep the real mkdtemp.
        if not (prefix or "").startswith("ev-") or dir is not None:
            return real_mkdtemp(suffix, prefix, dir)
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(path)
        return path

    fixed_mkdtemp.real = real_mkdtemp
    R.tempfile.mkdtemp = fixed_mkdtemp
    # An edit made in the same second as the file it changes, keeping its size, leaves a stale
    # .pyc that Python still trusts, so tests run the old code. Whether that happens depends on
    # wall-clock timing, which made identical configs disagree (docs/proposals/tools-stale-bytecode.md).
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    out = []
    for cname in cnames:
        r = R.run_episode(families()[fam], seed, config(cname), profile)
        out.append((fam, cname, profile, seed, r["success"], r["cost"], r["steps"], r["input_tokens"],
                    r["cache_ratio"], r["error"] or "", r["stats"].get("tool_errors", 0)))
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def run(fams, configs, seeds, profiles, procs=4):
    jobs = [(f, s, p, list(configs)) for f in fams for p in profiles for s in range(seeds)]
    with mp.Pool(procs) as pool:
        rows = [r for grp in pool.map(_group, jobs) for r in grp]
    return rows


def summarize(rows) -> str:
    out = ["| family | profile | config | success | 95% CI | mean cost $ | mean steps | mean input tok | cache read | tool errors |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    keys = sorted({(r[0], r[2], r[1]) for r in rows}, key=lambda k: (k[0], ["weak", "mid", "strong"].index(k[1]), k[2]))
    for fam, prof, cname in keys:
        rs = [r for r in rows if r[0] == fam and r[2] == prof and r[1] == cname]
        k = sum(r[4] for r in rs)
        lo, hi = wilson(k, len(rs))
        out.append(f"| {fam} | {prof} | {cname} | {k}/{len(rs)} | {lo:.2f}-{hi:.2f} | {st.mean(r[5] for r in rs):.4f} | "
                   f"{st.mean(r[6] for r in rs):.1f} | {st.mean(r[7] for r in rs):,.0f} | {st.mean(r[8] for r in rs):.2f} | "
                   f"{st.mean(r[10] for r in rs):.1f} |")
    # paired comparison against the first config
    cfgs = list(dict.fromkeys(r[1] for r in rows))
    if len(cfgs) > 1:
        out.append("")
        base = cfgs[0]
        by = {(r[0], r[2], r[3], r[1]): r for r in rows}
        for c in cfgs[1:]:
            for prof in sorted({r[2] for r in rows}, key=["weak", "mid", "strong"].index):
                win = lose = 0
                for (f, p, sd, cn), r in by.items():
                    if cn != c or p != prof:
                        continue
                    b = by[(f, p, sd, base)]
                    win += r[4] and not b[4]
                    lose += b[4] and not r[4]
                out.append(f"paired {c} vs {base} ({prof}): {c} wins {win}, loses {lose}")
    bugs = [r for r in rows if r[9].startswith("HARNESS BUG")]
    if bugs:
        out.append(f"\n{len(bugs)} HARNESS BUG rows, first: {bugs[0][9][:600]}")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("family")
    ap.add_argument("configs", nargs="+")
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--profiles", default="weak,mid,strong")
    a = ap.parse_args()
    print(summarize(run(a.family.split(","), a.configs, a.seeds, a.profiles.split(","))))
