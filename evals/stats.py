"""Statistics for agent evals.

Repeats of the same task are correlated, so intervals use a *cluster* bootstrap
that resamples tasks (each with all its repeats), and comparisons between
configs are *paired* on (task, repeat seed): both configs saw the same task with
the same seed, which removes most task-difficulty noise from the delta.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from statistics import mean
from typing import Callable, Iterable


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased P(at least one of k samples passes) given c passes in n (Chen et al. 2021)."""
    if k > n:
        k = n
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float:
    """P(all k samples pass), the reliability metric from tau-bench (pass^k)."""
    if k > n:
        k = n
    if c < k:
        return 0.0
    return math.comb(c, k) / math.comb(n, k)


def cluster_bootstrap(
    clusters: dict[str, list[float]], stat: Callable[[list[list[float]]], float] | None = None,
    b: int = 2000, seed: int = 0, alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Point estimate and percentile CI of `stat` by resampling clusters (tasks)."""
    keys = sorted(clusters)
    if not keys:
        return (0.0, 0.0, 0.0)
    stat = stat or (lambda groups: mean(v for g in groups for v in g))
    point = stat([clusters[k] for k in keys])
    rng = random.Random(seed)
    draws = sorted(stat([clusters[rng.choice(keys)] for _ in keys]) for _ in range(b))
    lo = draws[int(alpha / 2 * b)]
    hi = draws[min(b - 1, int((1 - alpha / 2) * b))]
    return (point, lo, hi)


def paired_delta(
    a: Iterable[tuple[str, int, float]], base: Iterable[tuple[str, int, float]], b: int = 2000, seed: int = 0,
    alpha: float = 0.05,
) -> dict:
    """Mean of (a - base) over pairs matched on (task, repeat), with a cluster-bootstrap CI.

    Inputs are (task_id, repeat, value). Unmatched pairs are dropped.
    """
    bmap = {(t, r): v for t, r, v in base}
    diffs: dict[str, list[float]] = defaultdict(list)
    for t, r, v in a:
        if (t, r) in bmap:
            diffs[t].append(v - bmap[(t, r)])
    point, lo, hi = cluster_bootstrap(diffs, b=b, seed=seed, alpha=alpha)
    n = sum(len(v) for v in diffs.values())
    return {"delta": point, "lo": lo, "hi": hi, "pairs": n, "tasks": len(diffs),
            "significant": n > 0 and (lo > 0 or hi < 0)}


def percentile(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    i = (len(s) - 1) * q
    f, c = math.floor(i), math.ceil(i)
    return s[f] if f == c else s[f] + (s[c] - s[f]) * (i - f)
