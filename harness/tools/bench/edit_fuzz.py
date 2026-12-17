"""edit_file mistake benchmark (real edit tool, no model).

Takes unique spans of real Python files (this repo's harness/ sources), builds an edit for
each, then sends it to edit_file through the agent with the mistakes models make when copying
old_string, and records what happens:

    correct   the file ends up exactly as the intended edit would leave it
    wrong     the file changed, but not as intended (the dangerous outcome)
    rejected  the edit was refused and the file is unchanged

Mistakes: exact (control), trailing whitespace, indentation off by 4, tabs for spaces,
read_file line-number prefixes on old and new, prefixes on old only, a dropped middle line
(must be rejected), and text from another file (must be rejected).

    python -m harness.tools.bench.edit_fuzz
"""
from __future__ import annotations

import random
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall

ROOT = Path(__file__).resolve().parents[2]  # harness/
MUST_REJECT = ("dropped_line", "other_file")


def corpus() -> list[tuple[str, str]]:
    files = sorted(p for p in ROOT.rglob("*.py") if "bench" not in p.parts and p.stat().st_size > 2000)
    return [(p.name, p.read_text()) for p in files]


def numbered(span: str, start: int, width: int = 4) -> str:
    return "\n".join(f"{str(i).rjust(width)}| {ln}" for i, ln in enumerate(span.split("\n"), start=start))


def samples(n: int = 200, seed: int = 0):
    r = random.Random(seed)
    files = corpus()
    out = []
    while len(out) < n:
        name, text = r.choice(files)
        lines = text.split("\n")
        k = r.randint(1, 6)
        i = r.randrange(0, max(1, len(lines) - k))
        span_lines = lines[i:i + k]
        if not any(ln.strip() for ln in span_lines) or any("\t" in ln for ln in span_lines):
            continue
        span = "\n".join(span_lines)
        if text.count(span) != 1 or not span.strip():
            continue
        j = next(x for x, ln in enumerate(span_lines) if ln.strip())
        new_lines = list(span_lines)
        new_lines[j] = new_lines[j] + "  # edited"
        new = "\n".join(new_lines)
        other_name, other = r.choice(files)
        o_lines = other.split("\n")
        oi = r.randrange(0, max(1, len(o_lines) - 3))
        foreign = "\n".join(o_lines[oi:oi + 3])
        out.append(dict(name=name, text=text, span=span, new=new, start=i + 1, k=k,
                        foreign=foreign if foreign.strip() and foreign not in text else None))
    return out


def variants(s):
    span, new = s["span"], s["new"]
    def lines(t, f):
        return "\n".join(f(ln) for ln in t.split("\n"))
    yield "exact", span, new
    yield "trailing_ws", lines(span, lambda ln: ln + "  " if ln.strip() else ln), new
    yield "indent_off", lines(span, lambda ln: "    " + ln if ln.strip() else ln), lines(new, lambda ln: "    " + ln if ln.strip() else ln)
    yield "tabs", lines(span, lambda ln: ln.replace("    ", "\t")), lines(new, lambda ln: ln.replace("    ", "\t"))
    yield "numbers_both", numbered(span, s["start"]), numbered(new, s["start"])
    yield "numbers_old", numbered(span, s["start"]), new
    if s["k"] >= 3:
        sl = span.split("\n")
        yield "dropped_line", "\n".join(sl[:1] + sl[2:]), new
    if s["foreign"]:
        yield "other_file", s["foreign"], s["foreign"] + "  # edited"


def run(cfg: HarnessConfig, n: int = 200) -> dict[str, Counter]:
    res: dict[str, Counter] = {}
    ws = Path(tempfile.mkdtemp(prefix="edit-fuzz-"))
    try:
        for s in samples(n):
            expected = s["text"].replace(s["span"], s["new"], 1)
            for kind, old, new in variants(s):
                f = ws / s["name"]
                f.write_text(s["text"])
                a = Agent(ScriptedModel([]), ws, cfg)
                a._execute_call(ToolCall("r", "read_file", {"path": s["name"]}))
                a._execute_call(ToolCall("e", "edit_file", {"path": s["name"], "old_string": old, "new_string": new}))
                after = f.read_text()
                if after == s["text"]:
                    out = "rejected"
                elif after == expected:
                    out = "correct"
                else:
                    out = "wrong"
                res.setdefault(kind, Counter())[out] += 1
    finally:
        shutil.rmtree(ws, ignore_errors=True)
    return res


def main(n: int = 200) -> str:
    configs = {
        "strict": HarnessConfig.full(fuzzy_edit=False).without("edit_strip_line_numbers", "edit_anchor_blank_edge"),
        "strict + blank-edge anchor": HarnessConfig.full(fuzzy_edit=False).without("edit_strip_line_numbers"),
        "fuzzy (main)": HarnessConfig.full().without("edit_strip_line_numbers", "fuzzy_edit_relative_indent",
                                                     "edit_anchor_blank_edge"),
        "relative indent + strip numbers": HarnessConfig.full().without("edit_anchor_blank_edge"),
        "all (+ blank-edge anchor)": HarnessConfig.full(),
    }
    lines = ["| mistake | " + " | ".join(configs) + " |", "|---" * (len(configs) + 1) + "|"]
    results = {name: run(cfg, n) for name, cfg in configs.items()}
    kinds = list(next(iter(results.values())))
    for kind in kinds:
        cells = []
        for name in configs:
            c = results[name][kind]
            tot = sum(c.values())
            cells.append(f"{c['correct']}/{tot} ok, {c['wrong']} wrong")
        tag = " (must reject)" if kind in MUST_REJECT else ""
        lines.append(f"| {kind}{tag} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
