"""Does harness-owned retry rescue tool outages that models give up on, without repeating writes?

No real model. Each episode is a small task against a real stdio MCP server (tests/fixtures/fake_mcp_flaky.py,
loaded through mcp_config like any server): two or three read-only price lookups and, in half the tasks, one
post to a log. Each call has a 35% chance of an outage (fails 1, 2 or 3 times before working; weights
60/30/10); a failed post has a 50% chance its line was written anyway (the reply was lost, not the effect).

Model policies, after a failed call:
  quit      stops and reports failure (65.9% of outages in arXiv 2612.08648)
  retry1    sends the same call once more, then stops
  p224      sends it again with probability 0.224 each time (the paper's pooled retry rate), else stops
Harness arms: off; on (reads resent, writes never); unsafe (resend every call, the obvious naive design);
verify (round 66, tool_verify_retry: a failed post is checked with the read-only shop__log tool, reported as done
if its line is there, else sent once more); settle (round 70: the same, but a check that does not show the line
waits and looks again after 1 s and 2 s before calling it absent).

--lag W0,W1,... makes the log eventually consistent (round 70): each written line stays out of shop__log for k
reads, k drawn with these weights (e.g. 50,30,20: half the lines show at once, 30% after one read, 20% after two).

A task succeeds when every price came back and every post landed exactly once. Also counted: duplicate posts,
lost posts, model turns and simulated seconds (backoff waits run on the eval clock).

    python -m harness.tools.bench.transient_retry [--episodes 120] [--seed 0] [--post-rate 0.5]
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.tools import mcp_config
from harness.types import ModelResponse, ToolCall, Usage

FLAKY = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_flaky.py"
POLICIES = ("quit", "retry1", "p224")
VERIFY_CHECKS = [{"tool": "shop__post", "check": "shop__log", "expect": "{line}", "resend": True}]
ARMS = {"off": {}, "on": {}, "unsafe": {"tool_transient_retry.unsafe_too": True},
        "verify": {"tool_verify_retry.checks": VERIFY_CHECKS},
        "settle": {"tool_verify_retry.checks": [{**VERIFY_CHECKS[0], "settle_s": [1, 2]}]}}


def make_task(rng: random.Random, i: int, post_rate: float = 0.5) -> tuple[list[tuple[str, dict]], dict]:
    calls = [("shop__price", {"sku": f"S{i}-{k}"}) for k in range(rng.choice((2, 3)))]
    if rng.random() < post_rate:
        calls.insert(rng.randrange(len(calls) + 1), ("shop__post", {"line": f"note-{i}"}))
    plan = {}
    for name, args in calls:
        if rng.random() < 0.35:
            fails = rng.choices((1, 2, 3), (60, 30, 10))[0]
            plan[f"{name.split('__')[1]}:{next(iter(args.values()))}"] = [fails, rng.random() < 0.5]
    return calls, plan


class PolicyModel:
    """Works through the task's calls; after an error it follows its retry policy."""
    name = "policy"

    def __init__(self, calls, policy: str, rng: random.Random):
        self.calls, self.policy, self.rng = calls, policy, rng
        self.i, self.retried, self.n = 0, 0, 0

    def _call(self) -> ModelResponse:
        name, args = self.calls[self.i]
        self.n += 1
        return ModelResponse("", [ToolCall(f"c{self.n}", name, dict(args), raw_args=json.dumps(args))],
                             Usage(input_tokens=200, output_tokens=30))

    def _finish(self, ok: bool) -> ModelResponse:
        self.n += 1
        return ModelResponse("", [ToolCall(f"c{self.n}", "finish", {"summary": "done" if ok else "a tool failed"})],
                             Usage(input_tokens=200, output_tokens=20))

    def complete(self, req):
        if req.purpose == "compact":
            return ModelResponse("summary")
        last = req.messages[-1] if req.messages else None
        if last is not None and last.role == "tool" and self.i < len(self.calls) and last.name == self.calls[self.i][0]:
            if last.content.startswith("Error"):
                again = (self.policy == "retry1" and self.retried == 0) or \
                        (self.policy == "p224" and self.rng.random() < 0.224)
                if not again:
                    return self._finish(False)
                self.retried += 1
                return self._call()
            self.i, self.retried = self.i + 1, 0
        if self.i >= len(self.calls):
            return self._finish(True)
        return self._call()


def episode(calls, plan, policy, arm, seed, tmp: Path, lag: str = "") -> dict:
    log = tmp / "post.log"
    log.write_text("")
    conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [str(FLAKY)], "trusted": True,
                                    "env": {"FLAKY_LOG": str(log), "FLAKY_PLAN": json.dumps(plan),
                                            "FLAKY_LAG": json.dumps([float(w) for w in lag.split(",")]) if lag else "",
                                            "FLAKY_SEED": str(seed)}}}}
    cfg = HarnessConfig.full()
    if arm == "off":
        cfg = cfg.without("tool_transient_retry", "tool_verify_retry")
    elif arm not in ("verify", "settle"):
        cfg = cfg.without("tool_verify_retry")
    cfg = replace(cfg, extra={**cfg.extra, **ARMS[arm]})
    with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
        model = PolicyModel(calls, policy, random.Random(seed))
        agent = Agent(model, tmp, cfg, catalog=loaded.tools, clock=SimClock())
        res = agent.run("Look up the prices and post the note.")
    outs = [m for m in res.messages if m.role == "tool"]
    prices = {c[1]["sku"] for c in calls if c[0] == "shop__price"}
    got = {s for s in prices if any(f"{s}: $19.99" in m.content for m in outs)}
    lines = log.read_text().splitlines()
    want = [c[1]["line"] for c in calls if c[0] == "shop__post"]
    dup = sum(max(lines.count(w) - 1, 0) for w in want)
    lost = sum(1 for w in want if w not in lines)
    return {"ok": got == prices and dup == 0 and lost == 0, "dup": dup, "lost": lost, "reads_missing": len(prices - got),
            "turns": model.n, "secs": agent.clock.now(), "outage": bool(plan)}


def run(episodes: int, seed: int, post_rate: float = 0.5, lag: str = "", arms=None) -> dict:
    rng = random.Random(seed)
    tasks = [make_task(rng, i, post_rate) for i in range(episodes)]
    out = {}
    tmp = Path(tempfile.mkdtemp())
    try:
        for policy in POLICIES:
            for arm in arms or ARMS:
                rows = [episode(c, p, policy, arm, seed * 1000 + i, tmp, lag) for i, (c, p) in enumerate(tasks)]
                hit = [r for r in rows if r["outage"]]
                out[(policy, arm)] = {
                    "ok": sum(r["ok"] for r in rows), "n": len(rows),
                    "ok_outage": sum(r["ok"] for r in hit), "n_outage": len(hit),
                    "dup": sum(r["dup"] for r in rows), "lost": sum(r["lost"] for r in rows),
                    "turns": sum(r["turns"] for r in rows) / len(rows), "secs": sum(r["secs"] for r in rows) / len(rows)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=120)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--post-rate", type=float, default=0.5, help="share of tasks with a post (round 66 uses 1.0 too)")
    ap.add_argument("--lag", default="", help="weights for 0, 1, 2... reads a written line stays out of the log")
    ap.add_argument("--arms", default="", help="comma list, default all")
    a = ap.parse_args()
    r = run(a.episodes, a.seed, a.post_rate, a.lag, [x for x in a.arms.split(",") if x] or None)
    print(f"{'policy':<8}{'arm':<8}{'tasks ok':>10}{'ok, outage tasks':>18}{'dup posts':>11}{'lost posts':>12}"
          f"{'turns':>7}{'sim s':>7}")
    for (policy, arm), v in r.items():
        print(f"{policy:<8}{arm:<8}{v['ok']:>6}/{v['n']:<3}{v['ok_outage']:>12}/{v['n_outage']:<5}{v['dup']:>11}"
              f"{v['lost']:>12}{v['turns']:>7.2f}{v['secs']:>7.2f}")


if __name__ == "__main__":
    main()
