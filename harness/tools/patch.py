"""apply_patch: unified-diff edits with lenient hunk matching (Aider's idea, tools round 16).

Aider found that models edit better in unified diffs (they think in whole blocks, and are
less "lazy") and that a strict patch apply throws most of those edits away; its lenient apply
cut edit errors about 9x. This tool takes a diff for one file and applies each hunk by finding
its old side in the file, in steps that stop at the first unique match:

    1. exactly
    2. ignoring per-line whitespace, keeping indentation relative to the hunk
       (the round 11 fuzzy matcher)
    3. with one context line dropped from either end (models often get a surrounding line
       slightly wrong); the remaining context still has to match, and the hunk must still
       remove or replace a line, or keep context on both sides of a bare insertion

The @@ line numbers are ignored (models rarely get them right). Lines with no +, - or space
prefix count as context. All hunks are applied or none, then the usual stale-read and lint
checks run.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError
from .fs import _check_stale, _closest, _fuzzy_replace_relative, _write_checked

FLAG = register_flag("apply_patch_tool", "Offer apply_patch: unified-diff edits with lenient hunk matching "
                     "(ignore @@ numbers, whitespace, slightly wrong context)", area="tools", default=False)


def parse_hunks(diff: str) -> tuple[str | None, list[list[tuple[str, str]]]]:
    path, hunks, cur = None, [], None
    for ln in diff.splitlines():
        if ln.startswith("+++ "):
            p = ln[4:].strip().split("\t")[0]
            path = p[2:] if p.startswith(("a/", "b/")) else p
            continue
        if ln.startswith("--- ") or ln.startswith("diff ") or ln.startswith("index ") or ln.startswith("\\ No newline"):
            continue
        if ln.startswith("@@"):
            cur = []
            hunks.append(cur)
            continue
        if cur is None:
            cur = []
            hunks.append(cur)  # a diff with no @@ line: treat it all as one hunk
        if ln[:1] in ("+", "-", " "):
            cur.append((ln[0], ln[1:], ln))
        else:
            cur.append((" ", ln, ln))  # context line that lost its leading space
    return path, [h for h in hunks if any(x[0] != " " for x in h)]


def _sides(h):
    old = [x[1] for x in h if x[0] != "+"]
    new = [x[1] for x in h if x[0] != "-"]
    return "\n".join(old), "\n".join(new)


def apply_hunk(text: str, h: list, strict: bool = False) -> tuple[str | None, str]:
    """Returns (new text or None, how it matched). strict: exact matches only."""
    out, how = _apply_one(text, h, strict)
    if out is None and not strict and any(x[0] == " " and x[2][:1] == " " for x in h):
        # a context line indented with spaces whose diff prefix was dropped reads as prefix + text
        # one space short; retry with every context line taken whole
        out, how = _apply_one(text, [(x[0], x[2], x[2]) if x[0] == " " else x for x in h], strict)
        how = how and how + "+context_prefix"
    return out, how


def _line_replace(text: str, old: str, new: str) -> str | None:
    """Replace old with new where old matches whole lines exactly once. A plain substring match
    lets a blank context line at either end match the tail or head of any line, so a hunk could
    land part-way through a line (or beside the line it meant to replace)."""
    lines = text.split("\n")
    o = old.split("\n")
    hits = [i for i in range(len(lines) - len(o) + 1) if lines[i:i + len(o)] == o]
    if len(hits) != 1:
        return None
    i = hits[0]
    return "\n".join(lines[:i] + new.split("\n") + lines[i + len(o):])


def _apply_one(text: str, h: list, strict: bool) -> tuple[str | None, str]:
    old, new = _sides(h)
    out = _line_replace(text, old, new) if old else None
    if out is not None:
        return out, "exact"
    if strict or not old.strip():
        return None, ""
    fz = _fuzzy_replace_relative(text, old, new, keep_blank_edges=True)
    if fz is not None:
        return fz, "whitespace"
    # trim one context line from either end: enough for one slightly wrong surrounding line,
    # while the other context lines still anchor the hunk (trimming more let a hunk with a
    # missing '-' line land on a lookalike block elsewhere in the file)
    ctx_lines = sum(1 for x in h if x[0] == " ")
    for sub, edge in ((h[1:], h[0]), (h[:-1], h[-1])):
        if not sub or edge[0] != " ":
            continue
        if ctx_lines > 1 and not any(x[0] == " " for x in sub):
            continue
        if not any(x[0] == "-" for x in sub) and not (sub[0][0] == " " and sub[-1][0] == " "):
            # a pure insertion needs context on both sides after the trim, or nothing pins where it
            # goes: with the trimmed side gone it can land beside a lookalike, or where a
            # forgotten '-' line used to be; let the model retry instead
            continue
        o, n = _sides(sub)
        if not o.strip():
            continue
        out = _line_replace(text, o, n)
        if out is not None:
            return out, "trimmed"
        fz = _fuzzy_replace_relative(text, o, n, keep_blank_edges=True)
        if fz is not None:
            return fz, "trimmed"
    return None, ""


def apply_patch(ctx: ToolContext, args: dict[str, Any]) -> str:
    diff_path, hunks = parse_hunks(str(args.get("patch", "")))
    path = args.get("path") or diff_path
    if not path:
        raise ToolError("No file named.", "Give path, or a '+++ b/<file>' header in the patch.")
    if not hunks:
        raise ToolError("The patch has no changes.", "Use lines starting with '-' to remove and '+' to add.")
    p: Path = ctx.resolve(path, for_write=True)
    if not p.exists():
        raise ToolError(f"File not found: {path}", "Use write_file to create a new file.")
    _check_stale(ctx, p)
    orig = text = p.read_text()
    how = []
    for i, h in enumerate(hunks, 1):
        out, m = apply_hunk(text, h, bool(ctx.config.extra.get("apply_patch.strict")))
        if out is None:
            old, _ = _sides(h)
            hint = _closest(text, old) if ctx.config.actionable_errors else ""
            raise ToolError(f"Hunk {i} of {len(hunks)} did not match {ctx.rel(p)}; nothing was changed.",
                            (hint + "\n" if hint else "") + "Re-read the file and copy the '-' and context lines exactly.")
        text = out
        how.append(m)
    _write_checked(ctx, p, text, orig)
    if ctx.agent is not None:
        for m in how:
            k = f"patch_{m}"
            ctx.agent.stats[k] = ctx.agent.stats.get(k, 0) + 1
    return f"Patched {ctx.rel(p)} ({len(hunks)} hunk{'s' if len(hunks) > 1 else ''})."


SCHEMA = ToolSchema(
    "apply_patch",
    "Edit one file with a unified diff: '-' lines to remove, '+' lines to add, a few unchanged context lines "
    "(leading space) around them. @@ line numbers are not needed. Good for changing several places at once.",
    {"type": "object", "properties": {"path": {"type": "string"}, "patch": {"type": "string"}},
     "required": ["patch"]},
    examples=[{"path": "src/app.py", "patch": "@@\n def add(a, b):\n-    return a - b\n+    return a + b\n"}],
)


@register(FLAG)
class ApplyPatchTool(Middleware):
    def tools(self, agent) -> list:
        return [Tool(SCHEMA, apply_patch)]
