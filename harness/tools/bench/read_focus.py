"""Bench for read_focus (tools round 45): finding the part of a long file a task needs.

    PYTHONPATH=. python3 -m harness.tools.bench.read_focus

Corpus: six of this repo's own long source files (186 to 786 lines), pinned at commit a0419ec so results do
not drift as the code changes (falls back to the working tree when git history is missing). 18 questions,
written in plain words rather than the code's identifiers, each with the definition that answers it.

Arms, all through Agent._execute_call with HarnessConfig.full(), so the core output cap and spill apply:
    plain read      read_file(path), flag off: the first page plus a spill path
    focus read      read_file(path, focus=question)
    word grep       the lines matching any word of the question (4+ letters), the usual next step after a
                    plain read misses; counted, not run as a tool

Reported: how often the answer is in what the model sees, and how many tokens it reads to get there
(approximate: characters / 4).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall

PIN = "a0419ec"
ROOT = Path(__file__).resolve().parents[3]
QUESTIONS = [
    ("harness/tools/mcp.py", "how long cached list results stay fresh before refetching", ["def _ttl_s"]),
    ("harness/tools/mcp.py", "stop a long running server task", ["def _cancel_task"]),
    ("harness/tools/mcp.py", "save task ids so a restarted harness resumes polling", ["mcp-tasks.json"]),
    ("harness/tools/mcp.py", "parse server sent events from the http stream", ["def _read_sse"]),
    ("harness/tools/mcp.py", "check structured output against the declared schema", ["def output_problem"]),
    ("harness/tools/mcp.py", "reconnect the event listener after it drops", ["def _listen_loop"]),
    ("harness/tools/shell.py", "find which ports a background job listens on", ["def listening_ports"]),
    ("harness/tools/shell.py", "wake a sleeping command early when its job exits", ["def _sleep_until_exit"]),
    ("harness/tools/shell.py", "kill scratch background jobs when the run ends", ["def end_run_jobs", "def stop_scratch_jobs"]),
    ("harness/agent.py", "check the work before accepting a finish", ["def verify"]),
    ("harness/agent.py", "save a checkpoint and restore it to resume", ["def _save_checkpoint", "def _load_checkpoint"]),
    ("harness/agent.py", "cap tool output and spill the rest to a file", ["def _postprocess"]),
    ("harness/tools/mcp_skills.py", "parse the yaml front matter of SKILL.md", ["def parse_frontmatter"]),
    ("harness/tools/mcp_skills.py", "check file digests when reading a skill", ["def verify(", "def check_entry"]),
    ("harness/tools/mcp_skills.py", "ask the user to approve loading a skill", ["def _ask"]),
    ("harness/tools/fs.py", "match old text ignoring indentation when editing", ["def _fuzzy_replace"]),
    ("harness/tools/fs.py", "refuse to save a python file with syntax errors", ["def _lint"]),
    ("harness/tools/fs.py", "detect binary files before reading", ["def _binary_note"]),
]
# Written in round 49 after the acronym change, before it was run on them, and never tuned on: a check that
# the change does not only fit the question it was made for.
HELD_OUT = [
    ("harness/tools/redact.py", "replace secrets with placeholders in text", ["def redact("]),
    ("harness/tools/redact.py", "put the real values back when writing a file", ["def _restore"]),
    ("harness/tools/redact.py", "decide whether a string looks like a real secret", ["def _plausible"]),
    ("harness/tools/mcp_config.py", "expand environment variables in server settings", ["def _expand"]),
    ("harness/tools/mcp_config.py", "warn about tool descriptions that are too short", ["def lint_description"]),
    ("harness/tools/mcp_config.py", "hide a tool the server removed", ["def mask_tool"]),
    ("harness/tools/mcp_config.py", "flag descriptions that look like prompt injection", ["def suspicious"]),
    ("harness/tools/shell.py", "strip ANSI colour codes and progress bars from output", ["def clean_output"]),
    ("harness/tools/mcp.py", "check whether a task passed its TTL", ["def _expired"]),
    ("harness/tools/mcp.py", "time to live of a cached tool list", ["def _ttl_s"]),
]


def _corpus(ws: Path) -> str:
    source = f"commit {PIN}"
    for rel in sorted({q[0] for q in QUESTIONS + HELD_OUT}):
        dst = ws / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = subprocess.run(["git", "-C", str(ROOT), "show", f"{PIN}:{rel}"], capture_output=True, text=True,
                                  check=True, timeout=20).stdout
        except (subprocess.SubprocessError, OSError):
            text, source = (ROOT / rel).read_text(), "working tree"
        dst.write_text(text)
    return source


def _defined(out: str, targets: list[str]) -> bool:
    return any(t in out for t in targets)


def held_out(ws: Path) -> None:
    from harness.tools import focus as fo
    print(f"\nheld-out questions ({len(HELD_OUT)}), focus read with and without acronym matching:")
    for on in (False, True):
        fo.ACRONYMS = on
        a = Agent(ScriptedModel([]), ws, HarnessConfig.full())
        hits = 0
        for rel, q, targets in HELD_OUT:
            _, out, _ = a._execute_call(ToolCall("c", "read_file", {"path": rel, "focus": q}))
            hits += _defined(str(out), targets)
        print(f"  acronyms {'on ' if on else 'off'}: answer shown in {hits} of {len(HELD_OUT)}")
    fo.ACRONYMS = True


def main() -> None:
    ws = Path(tempfile.mkdtemp())
    try:
        source = _corpus(ws)
        plain = Agent(ScriptedModel([]), ws, HarnessConfig.full().without("read_focus"))
        focus = Agent(ScriptedModel([]), ws, HarnessConfig.full())
        rows = []
        for rel, q, targets in QUESTIONS:
            _, p_out, _ = plain._execute_call(ToolCall("c", "read_file", {"path": rel}))
            _, f_out, _ = focus._execute_call(ToolCall("c", "read_file", {"path": rel, "focus": q}))
            p_out, f_out = str(p_out), str(f_out)
            words = [w for w in re.findall(r"[a-z]{4,}", q.lower())]
            lines = (ws / rel).read_text().splitlines()
            hits = [ln for ln in lines if any(w in ln.lower() for w in words)]
            rows.append({"q": q, "file": rel, "n": len(lines), "plain_hit": _defined(p_out, targets),
                         "plain_tok": len(p_out) // 4, "focus_hit": _defined(f_out, targets),
                         "focus_tok": len(f_out) // 4, "focus_cut": bool(re.search(r"\[output truncated: \d+ tokens total", f_out)), "grep_lines": len(hits),
                         "grep_hit": any(_defined(h, targets) for h in hits)})
        print(f"corpus: {source}; {len(rows)} questions over {len({r['file'] for r in rows})} files")
        print(f"{'question':54s} {'lines':>5s} {'plain':>11s} {'focus':>11s} {'grep':>12s}")
        for r in rows:
            print(f"{r['q'][:54]:54s} {r['n']:>5d} {('HIT ' if r['plain_hit'] else 'miss ') + str(r['plain_tok']):>11s} "
                  f"{('HIT ' if r['focus_hit'] else 'miss ') + str(r['focus_tok']):>11s} "
                  f"{('def ' if r['grep_hit'] else 'none ') + str(r['grep_lines']) + 'L':>12s}")
        n = len(rows)
        for arm in ("plain", "focus"):
            hit = sum(r[f"{arm}_hit"] for r in rows)
            tok = sum(r[f"{arm}_tok"] for r in rows)
            print(f"{arm} read: answer shown in {hit} of {n}; {tok} tokens read in all, {tok // n} per question")
        print(f"focus reads cut by the core output cap: {sum(r['focus_cut'] for r in rows)}")
        print(f"word grep: definition line among the matches in {sum(r['grep_hit'] for r in rows)} of {n}; "
              f"{sum(r['grep_lines'] for r in rows) // n} matching lines per question on average")
        held_out(ws)
    finally:
        shutil.rmtree(ws, ignore_errors=True)


if __name__ == "__main__":
    main()
