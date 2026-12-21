"""Fixed prefix audit: what the harness sends before any work, on a trivial task.

Runs one model call per preset and profile with a probe model that records the first request and finishes at
once, and splits its input tokens into the system prompt, the tool schemas (as the model sees them, examples
included when on) and the first user message (task prompt plus the workspace snapshot). This harness loads no
instruction files, so there is no fourth part.

The fixed prefix is paid on every call of every run, so growth here raises the cost of everything. With
--save the numbers become the tracked baseline (evals/data/prefix_baseline.json); tests/test_evals_prefix.py
fails when a part grows more than GROWTH over it. To accept a growth, rerun with --save and say why in the
commit (TestDino's fixed-prefix audit across 11 harnesses).

Usage: python -m evals.prefix [--save]
"""
from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

import harness.agent  # noqa: F401  (registers flags and tools)
from harness import tokens
from harness.agent import Agent, SimClock
from harness.types import ModelResponse, ToolCall, Usage

BASELINE_PATH = Path(__file__).parent / "data" / "prefix_baseline.json"
CONFIGS = ("recommended", "minimal", "full")
PROFILES = ("weak", "mid", "strong")
GROWTH = 0.10
PROMPT = "Say hello, then finish."


class _Probe:
    name = "probe"

    def __init__(self) -> None:
        self.first = None

    def complete(self, req):
        if self.first is None:
            self.first = req
        return ModelResponse("", [ToolCall("toolu_00001", "finish", {"summary": "hello"}, raw_args='{"summary": "hello"}')],
                             Usage(output_tokens=10))


def measure(cfg_name: str, profile: str) -> dict:
    from evals.simmodel import PROFILES as SIM
    from evals.suite import config_by_name

    ws = Path(tempfile.mkdtemp(prefix="prefix-"))
    try:
        (ws / "README.md").write_text("Empty project.\n")
        cfg = replace(config_by_name(cfg_name), max_steps=2, context_window=SIM[profile].window)
        probe = _Probe()
        Agent(probe, ws, cfg, clock=SimClock(), seed=0).run(PROMPT)
        req = probe.first
        system = tokens.count(req.system)
        tools = sum(tokens.count(json.dumps(t.render(req.tool_examples))) for t in req.tools)
        first = tokens.count(req.messages[0].text()) if req.messages else 0
        return {"system": system, "tools": tools, "n_tools": len(req.tools), "first_message": first,
                "total": system + tools + first}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def measure_all() -> dict:
    return {f"{c}/{p}": measure(c, p) for c in CONFIGS for p in PROFILES}


def growth(now: dict, base: dict, limit: float = GROWTH) -> list[str]:
    """Parts that grew more than `limit` over the baseline (or keys missing from it)."""
    out = []
    for key, v in now.items():
        b = base.get(key)
        if b is None:
            out.append(f"{key}: not in the baseline")
            continue
        for part in ("system", "tools", "first_message", "total"):
            if v[part] > b[part] * (1 + limit) and v[part] - b[part] > 20:
                out.append(f"{key} {part}: {b[part]} -> {v[part]} tokens (+{v[part] / max(1, b[part]) - 1:.0%})")
    return out


def markdown(m: dict) -> str:
    lines = ["| preset/profile | system | tool schemas (count) | first message | total |", "|---|---|---|---|---|"]
    for k, v in m.items():
        lines.append(f"| {k} | {v['system']} | {v['tools']} ({v['n_tools']}) | {v['first_message']} | {v['total']} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save", action="store_true", help="write the tracked baseline")
    a = ap.parse_args(argv)
    m = measure_all()
    print(markdown(m))
    if BASELINE_PATH.exists() and not a.save:
        g = growth(m, json.loads(BASELINE_PATH.read_text()))
        print("growth over baseline: " + ("; ".join(g) if g else "none"))
    if a.save:
        BASELINE_PATH.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
