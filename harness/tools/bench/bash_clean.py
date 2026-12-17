"""Terminal noise in bash output (tools round 27).

Real commands through the bash tool, each printing what build and test tools print:
- progress: a download bar redrawn 100 times with carriage returns, then "Done: 42 files"
- colours: 30 green PASSED lines and one red FAILED line with its assertion, in ANSI colour codes
- warnings: the same deprecation warning 200 times, then "result=7"
- plain: ordinary output (must come back identical)
Measured: tokens the model receives, and whether the line that matters is visible and intact.

    python -m harness.tools.bench.bash_clean
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall

SCRIPTS = {
    "progress": ("import sys\nfor i in range(101):\n"
                 "    sys.stdout.write('\\rDownloading model.bin: %3d%%|%-50s|' % (i, '#' * (i // 2)))\n"
                 "sys.stdout.write('\\nDone: 42 files\\n')\n", "Done: 42 files"),
    "colours": ("G, R, Z = '\\x1b[32m', '\\x1b[31;1m', '\\x1b[0m'\n"
                "for i in range(30): print(f'tests/test_api.py::test_case_{i} {G}PASSED{Z}')\n"
                "print(f'tests/test_api.py::test_refund {R}FAILED{Z} - AssertionError: 12 != 10')\n",
                "tests/test_api.py::test_refund FAILED - AssertionError: 12 != 10"),
    "warnings": ("import sys\nfor _ in range(200): print('lib/core.py:88: DeprecationWarning: parse() is deprecated', "
                 "file=sys.stderr)\nprint('result=7')\n", "result=7"),
    "plain": ("for i in range(5): print('row', i)\n", "row 4"),
}


def run(cfg: HarnessConfig) -> dict[str, dict]:
    ws = Path(tempfile.mkdtemp(prefix="bash-clean-"))
    try:
        a = Agent(ScriptedModel([]), ws, cfg)
        out = {}
        for i, (name, (code, needle)) in enumerate(SCRIPTS.items()):
            (ws / f"{name}.py").write_text(code)
            _, text, _ = a._execute_call(ToolCall(f"b{i}", "bash", {"command": f"{sys.executable} {name}.py"}))
            out[name] = {"tokens": tokens.count(text), "visible": needle in text, "text": text}
        return out
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    off, on = run(HarnessConfig.full().without("bash_output_clean")), run(HarnessConfig.full())
    yn = {True: "yes", False: "no"}
    lines = ["| output | tokens (off / on) | key line intact (off / on) |", "|---|---|---|"]
    for name in SCRIPTS:
        lines.append(f"| {name} | {off[name]['tokens']} / {on[name]['tokens']} | "
                     f"{yn[off[name]['visible']]} / {yn[on[name]['visible']]} |")
    lines.append(f"\nplain output identical: {yn[off['plain']['text'] == on['plain']['text']]}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
