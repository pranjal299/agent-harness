"""Bench for read_line_numbers (tools round 77): what each line-number density costs and what it breaks.

Two measurements, neither of which needs a model's judgement:

1. size: every 100-line read_file window over this repo's own harness/ Python files, rendered with each
   density. Reported as characters, the harness's own token estimate (chars / 4), and a rough BPE proxy that
   counts each run of up to 3 digits, each word, each punctuation mark and each whitespace run as one token
   (real tokenizers differ, so treat the proxy as a range check, not a figure to quote).

2. copy-edit: an edit whose old_string is a block of 2 to 8 lines copied straight from the read output, the
   way models paste what they were shown, prefixes and all, with new_string written clean. For each density
   and each leniency setting, the share of edits that land with no prefix left in the file. Blocks are chosen so that their real text occurs once in the file.

    PYTHONPATH=. python3 -m harness.tools.bench.line_numbers
"""
from __future__ import annotations

import random
import re
import shutil
import sys
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tokens import count
from harness.tools.linenums import format_lines
from harness.types import ToolCall

ROOT = Path(__file__).resolve().parents[3]
_TOK = re.compile(r"\d{1,3}|[A-Za-z_]+|\s+|[^\w\s]")


def bpe_proxy(text: str) -> int:
    return len(_TOK.findall(text))


def windows(files: list[Path], size: int = 100):
    for f in files:
        lines = f.read_text().splitlines()
        for start in range(0, len(lines), size):
            yield f, start + 1, lines[start:start + size]


def size_table(files: list[Path]) -> list[tuple[str, int, int, int]]:
    rows = []
    for mode in ("every", "tenth", "none"):
        chars = est = proxy = 0
        for _, off, chunk in windows(files):
            body, _ = format_lines(chunk, off, mode)
            chars += len(body)
            est += count(body)
            proxy += bpe_proxy(body)
        rows.append((mode, chars, est, proxy))
    return rows


def copy_edits(files: list[Path], n: int, seed: int = 7) -> dict[tuple[str, str], tuple[int, int]]:
    rng = random.Random(seed)
    picks = []
    while len(picks) < n:
        f = rng.choice(files)
        lines = f.read_text().splitlines()
        if len(lines) < 12:
            continue
        k = rng.randint(2, 8)
        s = rng.randint(1, len(lines) - k)
        block = "\n".join(lines[s - 1:s - 1 + k])
        if not block.strip() or f.read_text().count(block) != 1:
            continue
        picks.append((f, s, k))
    arms = [("every", "full"), ("every", "-edit_strip_line_numbers"),
            ("tenth", "full"), ("tenth", "-read_line_numbers leniency"), ("none", "full")]
    results = {}
    for mode, arm in arms:
        ok = 0
        for f, s, k in picks:
            ws = Path(tempfile.mkdtemp(prefix="lnb-"))
            try:
                dst = ws / f.name
                shutil.copy(f, dst)
                cfg = HarnessConfig.full()
                if arm == "-edit_strip_line_numbers":
                    cfg = cfg.without("edit_strip_line_numbers")
                cfg.extra = dict(cfg.extra, read_line_numbers=mode)
                a = Agent(ScriptedModel([]), ws, cfg, clock=SimClock())
                if arm == "-read_line_numbers leniency":
                    # keep the density but take the sparse-prefix strip out
                    a.middleware = [m for m in a.middleware if type(m).__name__ != "SparsePrefixStrip"]
                lines = dst.read_text().splitlines()
                off = max(1, s - 3)
                a._execute_call(ToolCall("r", "read_file", {"path": f.name, "offset": off, "limit": 100}))
                shown, _ = format_lines(lines[off - 1:off - 1 + 100], off, mode)
                copied = "\n".join(shown.split("\n")[s - off:s - off + k])
                clean = "\n".join(lines[s - 1:s - 1 + k])  # new_string written fresh, without prefixes
                _, out, err = a._execute_call(ToolCall("e", "edit_file", {
                    "path": f.name, "old_string": copied, "new_string": clean + "\n# EDITED"}))
                text = dst.read_text()
                if not err and "# EDITED" in text and not re.search(r"^\s*\d+\| ", text, re.M):
                    ok += 1
            finally:
                shutil.rmtree(ws, True)
        results[(mode, arm)] = (ok, len(picks))
    return results


def main(argv: list[str] | None = None) -> None:
    files = sorted(p for p in (ROOT / "harness").rglob("*.py") if "bench" not in p.parts)
    print(f"{len(files)} files, {sum(len(p.read_text().splitlines()) for p in files)} lines\n")
    rows = size_table(files)
    base = rows[0]
    print("| density | chars | chars/4 estimate | BPE proxy | vs every (estimate) | vs every (proxy) |")
    print("|---|---|---|---|---|---|")
    for mode, c, e, p in rows:
        print(f"| {mode} | {c:,} | {e:,} | {p:,} | {100 * (e - base[2]) / base[2]:+.1f}% | "
              f"{100 * (p - base[3]) / base[3]:+.1f}% |")
    n = int(argv[0]) if argv else 300
    res = copy_edits(files, n)
    print(f"\ncopy-edits ({n} blocks of 2 to 8 lines pasted with whatever prefixes were shown)\n")
    print("| density | leniency | edits that land |")
    print("|---|---|---|")
    for (mode, arm), (ok, tot) in res.items():
        print(f"| {mode} | {arm} | {ok}/{tot} |")


if __name__ == "__main__":
    main(sys.argv[1:])
