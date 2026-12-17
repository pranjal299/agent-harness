"""Bench for bash_timeout_tiers (tools round 60): does a longer default for tests and builds save runs?

Two parts.

1. Sorting: a labeled corpus of 62 realistic agent commands (20 test runs, 18 installs or builds, 24 other
   commands including watch, serve and dev modes), written after the rules and never tuned on. Measured: how
   often each command lands in its tier.

2. Episodes, run through the real bash tool with time scaled down 30 times (1 real second stands for 30 s), so
   the fixed default of 60 s is 2 s and the tiers are 2 / 6 / 10 s. A fake `pytest`, `go`, `pip`, `make` and
   `npm` sleep for a set time and print a result. The scripted agent leaves `timeout` out, as models usually do,
   and reacts to what it sees, the same way in every arm: told a command timed out, it runs it again once with
   the largest timeout (10 s, standing for 300 s); told it moved to the background, it waits with `sleep 2` until
   a note says the job exited (at most 5 waits) and then kills it. Arms: fixed 60 s or tiered, crossed with
   bash_timeout_background off (kill) or on (move to the background). Measured per arm, summed over the
   scenarios: command runs started (a rerun throws the first run's work away), bash calls, wall time (scaled
   back to model seconds), whether the agent learned the result, and time spent waiting on commands that never
   end (the cost of a longer tier).

    python -m harness.tools.bench.timeout_tiers [--parts sort,episodes]
"""
from __future__ import annotations

import argparse
import re
import shutil
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import shell
from harness.tools.timeouts import classify
from harness.types import ToolCall

SCALE = 30  # model seconds per real second

HELD_OUT = """\
test	cd backend && python -m pytest tests/unit -x -q
test	PYTHONPATH=src python3 -m unittest discover -s tests
test	pytest -k "not slow" 2>&1 | tail -30
test	npm test -- --runInBand
test	yarn test --coverage
test	go test ./... -race
test	cargo test --workspace
test	make test
test	./gradlew test --info
test	python manage.py test accounts
test	npx vitest run
test	uv run pytest -q
test	poetry run python -m pytest
test	bundle exec rspec spec/models
test	tox -e py311
test	dotnet test MyApp.Tests
test	pnpm run test:unit
test	./run_tests.sh --fast
test	mvn -q verify
test	for f in tests/test_*.py; do python -m pytest $f -q; done
build	pip install -r requirements.txt
build	python -m pip install -e .
build	npm ci
build	yarn install --frozen-lockfile
build	cargo build --release
build	go build ./cmd/server
build	make -j8
build	docker build -t app .
build	uv sync
build	poetry install --no-root
build	npm run build
build	cmake --build build -j
build	git clone https://example.com/repo.git
build	apt-get update && apt-get install -y libpq-dev
build	tsc -p tsconfig.json
build	bundle install
build	go mod download
build	pip3 install pytest && pytest
default	ls -la src
default	cat README.md | head -50
default	grep -rn "def main" .
default	git status
default	git diff HEAD~1 --stat
default	python script.py --input data.csv
default	python -c "import sys; print(sys.version)"
default	npm start
default	npm run dev
default	jest --watch
default	tsc -w
default	python manage.py runserver
default	python -m http.server 8000 &
default	docker compose up
default	sed -n 1,80p app/models.py
default	find . -name "*.py" | wc -l
default	echo done
default	node index.js
default	wc -l src/*.ts
default	curl -s localhost:8000/health
default	tail -f logs/app.log
default	webpack --watch
default	git log --oneline -20
default	rg TODO
"""

# name -> (command as the model writes it, model seconds it takes or None for never, exit code)
SCENARIOS = {
    "quick test": ("pytest -q", 20, 0),
    "slow test, passes": ("pytest -q", 100, 0),
    "slow test, fails": ("go test ./...", 150, 1),
    "very slow test": ("pytest -q", 240, 0),
    "install": ("pip install -r requirements.txt", 120, 0),
    "build": ("make -j4", 200, 0),
    "hung test": ("pytest -q tests/test_net.py", None, 0),
    "dev server in front": ("npm run dev", None, 0),
    "quick command": ("ls", 1, 0),
}

FAKE = """#!/bin/bash
echo run >> "$HOME/runs.log"
echo "starting $0 $*"
if [ "$DUR" = "never" ]; then sleep 100000; fi
sleep "$DUR"
if [ "$CODE" = "0" ]; then echo "RESULT pass"; else echo "RESULT fail"; fi
exit "$CODE"
"""


def sort_part() -> str:
    rows = [line.split("\t", 1) for line in HELD_OUT.strip().splitlines()]
    by = {}
    misses = []
    for label, cmd in rows:
        got = classify(cmd)
        ok, n = by.get(label, (0, 0))
        by[label] = (ok + (got == label), n + 1)
        if got != label:
            misses.append(f"- `{cmd}`: expected {label}, got {got}")
    lines = ["| tier | right | of |", "|---|---|---|"]
    for label in ("test", "build", "default"):
        ok, n = by[label]
        lines.append(f"| {label} | {ok} | {n} |")
    total = sum(v[0] for v in by.values())
    lines.append(f"| all | {total} | {len(rows)} |")
    return "\n".join(lines + misses)


def _last_tool_text(req) -> str:
    for m in reversed(req.messages):
        if getattr(m, "role", "") == "tool":
            return str(m.content)
    return ""


def episode(name: str, tiered: bool, background: bool) -> dict:
    cmd, secs, code = SCENARIOS[name]
    ws = Path(tempfile.mkdtemp(prefix="ttier-"))
    (ws / "bin").mkdir()
    for prog in ("pytest", "go", "pip", "make", "npm", "ls"):
        p = ws / "bin" / prog
        p.write_text(FAKE)
        p.chmod(0o755)
    dur = "never" if secs is None else f"{secs / SCALE:.2f}"
    full = f"DUR={dur} CODE={code} PATH=$HOME/bin:$PATH {cmd}"
    state = {"reran": False, "waits": 0, "pgid": None, "calls": 0, "seen": "", "hang_wait": 0.0}

    def step(req):
        text = _last_tool_text(req)
        state["seen"] += "\n" + text
        state["calls"] += 1
        m = re.search(r"process group (\d+)\)", text)
        if m and "moved to the background" in text:
            state["pgid"] = m.group(1)
        if "timed out" in text and not state["reran"]:
            state["reran"] = True
            return [ToolCall(f"r{state['calls']}", "bash", {"command": full, "timeout": 10})]
        if state["pgid"] and "has exited" not in state["seen"]:
            if state["waits"] < 5:
                state["waits"] += 1
                return [ToolCall(f"w{state['calls']}", "bash", {"command": "sleep 2"})]
            pg, state["pgid"] = state["pgid"], None
            return [ToolCall(f"k{state['calls']}", "bash", {"command": f"kill -- -{pg}"})]
        return [ToolCall("f", "finish", {"summary": "done"})]

    cfg = HarnessConfig.full()
    if not background:
        cfg = cfg.without("bash_timeout_background")
    tiers = {"test": 6, "build": 10, "default": 2} if tiered else {"test": 2, "build": 2, "default": 2}
    cfg = replace(cfg, extra={**cfg.extra, **{f"bash_timeout_tiers.{k}": v for k, v in tiers.items()}})
    script = [[ToolCall("c0", "bash", {"command": full})]] + [step] * 12
    try:
        t0 = time.monotonic()
        Agent(ScriptedModel(script), ws, cfg).run("run it")
        took = time.monotonic() - t0
        seen = state["seen"]
        want = "RESULT pass" if code == 0 else "RESULT fail"
        learned = want in seen
        left = shell.stop_background()
        runs = len((ws / "runs.log").read_text().splitlines()) if (ws / "runs.log").exists() else 0
        return {"runs": runs, "s": took * SCALE, "calls": state["calls"] + 1, "learned": learned,
                "hang": took * SCALE if secs is None else 0.0, "left": left}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def episodes_part() -> str:
    detail = ["| scenario | default timeout | when it runs long | runs started | bash calls | model time | "
              "learned result |", "|---|---|---|---|---|---|---|"]
    totals = {}
    for name, (_, secs, _) in SCENARIOS.items():
        for background in (False, True):
            for tiered in (False, True):
                r = episode(name, tiered, background)
                key = (tiered, background)
                t = totals.setdefault(key, {"runs": 0, "calls": 0, "s": 0.0, "learned": 0, "of": 0, "hang": 0.0,
                                            "reruns": 0})
                t["runs"] += r["runs"]
                t["reruns"] += max(0, r["runs"] - 1)
                t["calls"] += r["calls"]
                t["s"] += r["s"]
                t["hang"] += r["hang"]
                if secs is not None:
                    t["of"] += 1
                    t["learned"] += r["learned"]
                detail.append(f"| {name} | {'tiered' if tiered else 'fixed 60 s'} | "
                              f"{'background' if background else 'kill'} | {r['runs']} | {r['calls']} | "
                              f"{r['s']:.0f}s | {'-' if secs is None else ('yes' if r['learned'] else 'no')} |")
    summary = ["| default timeout | when it runs long | runs thrown away | bash calls | model time | "
               "learned result | time on never-ending commands |", "|---|---|---|---|---|---|---|"]
    for background in (False, True):
        for tiered in (False, True):
            t = totals[(tiered, background)]
            summary.append(f"| {'tiered' if tiered else 'fixed 60 s'} | {'background' if background else 'kill'} | "
                           f"{t['reruns']} | {t['calls']} | {t['s']:.0f}s | {t['learned']}/{t['of']} | "
                           f"{t['hang']:.0f}s |")
    return "\n".join(summary) + "\n\n" + "\n".join(detail)


def main(parts: list[str]) -> str:
    out = []
    if "sort" in parts:
        out.append("Sorting (held-out corpus)\n\n" + sort_part())
    if "episodes" in parts:
        out.append("Episodes (time scaled 30x; model seconds shown)\n\n" + episodes_part())
    return "\n\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="sort,episodes")
    print(main(ap.parse_args().parts.split(",")))
