"""apply_patch mistake benchmark (tools round 16): the edit_fuzz spans, sent as unified diffs.

Each diff changes the span (first non-blank line gets "  # edited") with up to 2 context lines
above and below, and wrong @@ numbers throughout (the tool ignores them). Mistakes:
exact, context lines without their leading space, everything indented 4 more, one context
line slightly wrong, a dropped '-' line (must not apply), the only '-' line dropped so the hunk
becomes a bare insertion (must not apply), a hunk from another file (must not apply), and pure
insertions, exact and with one wrong context line. Run strict (exact match only) against lenient.

    python -m harness.tools.bench.patch_fuzz
"""
from __future__ import annotations

import shutil
import tempfile
from collections import Counter
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.bench.edit_fuzz import samples
from harness.types import ToolCall

MUST_REJECT = ("dropped_line", "dropped_only_line", "other_file")


def make_diff(before, old, new, after, ctx_mut=None, sp=" "):
    lines = ["--- a/f", "+++ b/f", "@@ -999,9 +999,9 @@"]
    lines += [sp + c for c in before]
    lines += ["-" + o for o in old]
    lines += ["+" + n for n in new]
    lines += [sp + c for c in after]
    return "\n".join(lines) + "\n"


def variants(s):
    text_lines = s["text"].split("\n")
    i, k = s["start"] - 1, s["k"]
    before, after = text_lines[max(0, i - 2):i], text_lines[i + k:i + k + 2]
    old, new = s["span"].split("\n"), s["new"].split("\n")
    yield "exact", make_diff(before, old, new, after)
    yield "no_space", make_diff(before, old, new, after, sp="")
    ind = lambda xs: ["    " + x if x.strip() else x for x in xs]  # noqa: E731
    yield "indent_off", make_diff(ind(before), ind(old), ind(new), ind(after))
    if before and before[0].strip():
        yield "wrong_context", make_diff([before[0] + " x"] + before[1:], old, new, after)
    elif after and after[-1].strip():
        yield "wrong_context", make_diff(before, old, new, after[:-1] + [after[-1] + " x"])
    if k >= 3:
        yield "dropped_line", make_diff(before, old[:1] + old[2:], new, after)
    if k == 1 and before and after:
        # the span's one '-' line was forgotten: a bare insertion between lines that are not adjacent
        yield "dropped_only_line", make_diff(before, [], new, after)
    if s["foreign"]:
        f = s["foreign"].split("\n")
        yield "other_file", make_diff([], f, [f[0] + "  # edited"] + f[1:], [])


def insert_variants(s):
    """Pure insertions: a new line above the span, with the span itself as trailing context."""
    text_lines = s["text"].split("\n")
    i, k = s["start"] - 1, s["k"]
    before, span = text_lines[max(0, i - 2):i], s["span"].split("\n")
    first = next(x for x in span if x.strip())
    ins = first[:len(first) - len(first.lstrip())] + "pass  # inserted"
    expected = "\n".join(text_lines[:i] + [ins] + text_lines[i:])
    yield "insert", make_diff(before, [], [ins], span), expected
    if before and before[0].strip():
        yield "insert_wrong_context", make_diff([before[0] + " x"] + before[1:], [], [ins], span), expected


def run(cfg, n=200):
    res = {}
    ws = Path(tempfile.mkdtemp(prefix="patch-fuzz-"))
    try:
        for s in samples(n):
            expected = s["text"].replace(s["span"], s["new"], 1)
            cases = [(kd, df, expected) for kd, df in variants(s)] + list(insert_variants(s))
            for kind, diff, want in cases:
                f = ws / s["name"]
                f.write_text(s["text"])
                a = Agent(ScriptedModel([]), ws, cfg)
                a._execute_call(ToolCall("r", "read_file", {"path": s["name"]}))
                a._execute_call(ToolCall("p", "apply_patch", {"path": s["name"], "patch": diff}))
                after = f.read_text()
                out = "rejected" if after == s["text"] else "correct" if after == want else "wrong"
                res.setdefault(kind, Counter())[out] += 1
    finally:
        shutil.rmtree(ws, ignore_errors=True)
    return res


def main(n=200):
    strict = HarnessConfig.full().with_("apply_patch_tool")
    strict.extra["apply_patch.strict"] = True
    configs = {"strict apply": strict, "lenient apply": HarnessConfig.full().with_("apply_patch_tool")}
    results = {k: run(c, n) for k, c in configs.items()}
    lines = ["| mistake | " + " | ".join(configs) + " |", "|---" * (len(configs) + 1) + "|"]
    for kind in next(iter(results.values())):
        cells = []
        for k in configs:
            c = results[k][kind]
            cells.append(f"{c['correct']}/{sum(c.values())} ok, {c['wrong']} wrong")
        lines.append(f"| {kind}{' (must not apply)' if kind in MUST_REJECT else ''} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
