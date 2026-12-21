"""Unverified passes: runs the grader accepts whose own trace holds no check after their last change.

Idea: AgentLens (arXiv 2605.12925; intake 27, scheduled for ws/evals): a pass that skipped verification is a lucky
pass; flag it and report the share beside success. The runner logs every tool call (evals/runner.py `_watch_calls`)
and `process` reads that log:

- a change is a successful write, edit, patch, delete or mutating shell command (the paths rule_guard's
  `target_paths` finds), or a successful call of a catalog tool that is neither marked read-only nor named like a
  lookup;
- a check is, after the last change: a test or check command (`CHECK_CMD`, or the family's own `check_commands`),
  a read of a path the run changed (read_file, or cat/head/tail/diff/grep on it in bash), or a lookup tool
  (get_/list_/search_/read_/find_) after a catalog change.

The record gains "process": {"changes", "checks_after", "verified"}, with verified None when the run changed
nothing. A harness that runs the verifier itself at finish (verify_before_finish) is not counted as the agent's
check; that is the point of the flag: the pass would not have been caught without the harness.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from harness.context.ruleguard import matches, target_paths

CHECK_CMD = re.compile(r"\b(unittest|pytest|py\.test|tox|nox|make (?:test|check)|npm (?:run )?test|go test|"
                       r"cargo test|ruff|mypy|flake8|python3? -m (?:compileall|py_compile))\b")
READBACK_CMD = re.compile(r"^\s*(cat|head|tail|diff|grep|wc|sed -n|less|jq)\b")
LOOKUP = re.compile(r"^(get|list|search|read|find|lookup|show|describe|query)_|__(get|list|search|read|find)")
FILE_TOOLS = ("read_file", "write_file", "edit_file", "apply_patch", "delete_file", "move_file", "bash", "grep",
              "list_dir", "glob", "search_tools", "call_tool", "note", "read_notes", "todo_write", "todo_read", "finish",
              "code_search", "run_code", "spawn_subagent")


def _obj(c: dict):
    return SimpleNamespace(name=c.get("name", ""), args=c.get("args") or {}, raw_args=c.get("raw"))


def _is_lookup(c: dict, tool: str) -> bool:
    return bool(c.get("read_only")) or bool(LOOKUP.search(tool))


def _catalog_name(c: dict) -> str | None:
    """The business tool a call reaches: a direct catalog call, or call_tool(name=...)."""
    name, args = c.get("name", ""), c.get("args") or {}
    if name == "call_tool":
        return str(args.get("name") or args.get("tool") or "") or None
    return None if name in FILE_TOOLS else name


def process(calls: list[dict], check_commands=None) -> dict:
    extra = re.compile(check_commands) if isinstance(check_commands, str) else check_commands
    last_change, changed_paths, catalog_change = -1, [], False
    for i, c in enumerate(calls):
        if c.get("error"):
            continue
        paths = target_paths(_obj(c))
        tool = _catalog_name(c)
        if paths:
            last_change, catalog_change = i, False
            changed_paths += [p for p in paths if p not in changed_paths]
        elif tool and not _is_lookup(c, tool):
            last_change, catalog_change = i, True
    changes = sum(1 for c in calls if not c.get("error") and
                  (target_paths(_obj(c)) or (_catalog_name(c) and not _is_lookup(c, _catalog_name(c) or ""))))
    if last_change < 0:
        return {"changes": 0, "checks_after": 0, "verified": None}
    checks = 0
    for c in calls[last_change + 1:]:
        name, args = c.get("name", ""), c.get("args") or {}
        cmd = str(args.get("command") or args.get("code") or "")
        tool = _catalog_name(c)
        if name in ("bash", "run_code") and (CHECK_CMD.search(cmd) or (extra and extra.search(cmd))):
            checks += 1
        elif name == "bash" and READBACK_CMD.search(cmd) and any(p in cmd for p in changed_paths):
            checks += 1
        elif name in ("read_file", "grep") and any(matches(str(args.get("path", "")), p) for p in changed_paths):
            checks += 1
        elif catalog_change and tool and _is_lookup(c, tool):
            checks += 1
    return {"changes": changes, "checks_after": checks, "verified": checks > 0}


def summarize(records: list[dict]) -> dict:
    """Passes, and passes whose trace holds no check after the last change (lucky passes)."""
    ok = [r for r in records if r.get("success") and (r.get("process") or {}).get("verified") is not None]
    lucky = [r for r in ok if not r["process"]["verified"]]
    return {"n": len(records), "passes": sum(1 for r in records if r.get("success")), "passes_with_change": len(ok),
            "unverified": len(lucky)}


def table(records: list[dict], configs: list[str], title: str) -> str:
    from evals.stats import wilson
    fams = sorted({r["family"] for r in records})
    head = "| family | " + " | ".join(f"{c}: passes / unverified" for c in configs) + " |"
    lines = [f"# {title}", "",
             "unverified = passes whose trace has no check after the last change (no test or check command, no read "
             "of a changed path, no lookup after a catalog change). Passes that changed nothing are left out. "
             "evals/process.py.", "", head, "|---" * (len(configs) + 1) + "|"]
    tot = {c: [0, 0] for c in configs}
    for f in fams:
        row = [f]
        for cfg in configs:
            s = summarize([r for r in records if r["family"] == f and r["config"] == cfg])
            tot[cfg][0] += s["passes_with_change"]
            tot[cfg][1] += s["unverified"]
            k, n = s["unverified"], s["passes_with_change"]
            row.append(f"{n} / {100 * k / n:.0f}%" if n else "0 / -")
        lines.append("| " + " | ".join(row) + " |")
    row = ["all"]
    for cfg in configs:
        n, k = tot[cfg]
        lo, hi = wilson(k, n)
        row.append(f"{n} / {100 * k / max(1, n):.0f}% ({100 * lo:.0f}-{100 * hi:.0f}%)")
    lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    import argparse
    import json
    from pathlib import Path
    ap = argparse.ArgumentParser(description="Share of unverified passes from episode files")
    ap.add_argument("episodes", nargs="+")
    ap.add_argument("--configs", default="recommended,recommended-verify_before_finish,minimal+retry_backoff")
    ap.add_argument("--title", default="Unverified passes")
    ap.add_argument("--save", default="")
    a = ap.parse_args(argv)
    recs = [json.loads(ln) for p in a.episodes for ln in Path(p).read_text().splitlines() if ln.strip()]
    md = table(recs, a.configs.split(","), a.title)
    print(md)
    if a.save:
        Path(a.save).write_text(md)


if __name__ == "__main__":
    main()
