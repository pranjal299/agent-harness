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

Round 74 (flag apply_patch_v4a, on by default, inert unless apply_patch is offered): the tool also takes the
Codex V4A format that GPT models are trained on ("*** Begin Patch / *** Update File: path / @@ anchor / ...
/ *** End Patch", plus "*** Add File:" and "*** End of File"), and it uses @@ anchors in both formats: the text
after "@@" in V4A ("@@ def g(y):", nested anchors on consecutive @@ lines) and the section heading git writes
after the second @@ in a unified diff ("@@ -7,2 +7,2 @@ def g(y):"). An anchor is used only when the hunk
does not match exactly once in the whole file: the hunk is then matched inside the anchor's block (from the
anchor line to the next line indented no deeper), and "*** End of File" restricts it to the end of the file.
A patch that changes several files (V4A sections or several "+++" headers) is refused with the list of files,
instead of applying every hunk to the last file named (the old behavior). Delete and Move are refused with a
note: deleting goes through the shell, where the permission and undo layers see it.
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
V4A = register_flag("apply_patch_v4a", "apply_patch also takes the Codex V4A format (*** Begin Patch, *** Update/Add "
                    "File, @@ anchors, *** End of File), uses @@ anchors (and git's @@ section headings) to place a "
                    "hunk that matches more than once, and refuses a patch for several files instead of applying it "
                    "to the last one", area="tools")


class Hunk(list):
    """A hunk: [(kind, text, raw line)], with the @@ anchors and the End of File mark it came with."""

    def __init__(self, items=(), anchors=None, eof=False, heading=False):
        super().__init__(items)
        self.anchors: list[str] = list(anchors or [])
        self.eof = eof
        self.heading = heading  # the anchor is git's section heading: the hunk starts after it, not inside it


class FilePatch:
    __slots__ = ("op", "path", "hunks", "move_to")

    def __init__(self, op: str, path: str | None, move_to: str | None = None) -> None:
        self.op, self.path, self.hunks, self.move_to = op, path, [], move_to


_UNI_HEAD = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@ ?(.*)$")
_V4A = re.compile(r"^\*\*\* (Begin Patch|Update File:|Add File:|Delete File:)")


def is_v4a(diff: str) -> bool:
    return any(_V4A.match(ln.strip()) for ln in diff.splitlines()[:50])


def _content(cur: Hunk, ln: str) -> None:
    if ln[:1] in ("+", "-", " "):
        cur.append((ln[0], ln[1:], ln))
    else:
        cur.append((" ", ln, ln))  # context line that lost its leading space


def _parse_unified(diff: str, anchors: bool) -> list[FilePatch]:
    files: list[FilePatch] = []
    cur = None
    for ln in diff.splitlines():
        if ln.startswith("+++ "):
            p = ln[4:].strip().split("\t")[0]
            p = p[2:] if p.startswith(("a/", "b/")) else p
            if files and files[-1].path is None:
                files[-1].path = p  # hunks before the first header belong to it
            else:
                files.append(FilePatch("update", p))
            cur = None
            continue
        if ln.startswith("--- ") or ln.startswith("diff ") or ln.startswith("index ") or ln.startswith("\\ No newline"):
            continue
        if not files:
            files.append(FilePatch("update", None))
        if ln.startswith("@@"):
            m = _UNI_HEAD.match(ln) if anchors else None
            head = (m.group(1).strip() if m else "") if anchors else ""
            cur = Hunk(anchors=[head] if head else [], heading=bool(head))
            files[-1].hunks.append(cur)
            continue
        if cur is None:
            cur = Hunk()
            files[-1].hunks.append(cur)  # a diff with no @@ line: treat it all as one hunk
        _content(cur, ln)
    for f in files:
        f.hunks = [h for h in f.hunks if any(x[0] != " " for x in h)]
    return files


def _parse_v4a(diff: str) -> list[FilePatch]:
    files: list[FilePatch] = []
    cur: Hunk | None = None
    for ln in diff.splitlines():
        st = ln.strip()
        if st in ("*** Begin Patch", "*** End Patch") or (not files and not st):
            continue
        m = re.match(r"^\*\*\* (Update|Add|Delete) File: (.+)$", st)
        if m:
            files.append(FilePatch(m.group(1).lower(), m.group(2).strip()))
            cur = None
            continue
        if not files:
            continue  # text before the first file section
        f = files[-1]
        if st.startswith("*** Move to:"):
            f.move_to = st.split(":", 1)[1].strip()
            continue
        if st == "*** End of File":
            if cur is not None:
                cur.eof = True
            continue
        if f.op == "add":
            if not f.hunks:
                f.hunks.append(Hunk())
            f.hunks[0].append(("+", ln[1:] if ln.startswith("+") else ln, ln))
            continue
        if ln.startswith("@@"):
            anchor = ln[2:].strip()
            if cur is not None and not any(True for _ in cur):  # consecutive @@ lines nest
                if anchor:
                    cur.anchors.append(anchor)
                continue
            cur = Hunk(anchors=[anchor] if anchor else [])
            f.hunks.append(cur)
            continue
        if cur is None:
            cur = Hunk()
            f.hunks.append(cur)
        _content(cur, ln)
    for f in files:
        if f.op == "update":
            f.hunks = [h for h in f.hunks if any(x[0] != " " for x in h)]
    return files


def parse_patch(diff: str, v4a: bool = True) -> list[FilePatch]:
    """Every file the patch touches, in order. v4a=False reads everything as a unified diff, without anchors
    (the behavior before round 74)."""
    if v4a and is_v4a(diff):
        return _parse_v4a(diff)
    return _parse_unified(diff, anchors=v4a)


def parse_hunks(diff: str, v4a: bool = True) -> tuple[str | None, list]:
    """(path, hunks) of the patch's first file: what the per-file middlewares (undo, receipts) need."""
    files = parse_patch(diff, v4a)
    if not files:
        return None, []
    return files[0].path, files[0].hunks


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


def _indent_cols(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def _block(lines: list[str], hit: int, hi: int) -> tuple[int, int]:
    d = _indent_cols(lines[hit])
    end, depth = hit, 0
    while end < hi:  # a header that spans lines ("class A(\n    Base,\n):") ends where its brackets close
        code = lines[end].split("#", 1)[0]
        depth += sum(code.count(c) for c in "([{") - sum(code.count(c) for c in ")]}")
        end += 1
        if depth <= 0 or end - hit > 50:
            break
    while end < hi and (not lines[end].strip() or _indent_cols(lines[end]) > d):
        end += 1
    if end < hi and lines[end].strip()[:1] in ("}", ")", "]") and _indent_cols(lines[end]) == d:
        end += 1  # a brace language's closing line belongs to the block
    if end == hit + 1:  # not a block opener: the hunk comes after it
        end = hi
    return hit, end


def _anchor_regions(lines: list[str], anchors: list[str], lo: int = 0, hi: int | None = None) -> list[tuple[int, int]]:
    """Every [start, end) block the anchors can name, nested: each anchor is looked for inside the block of the
    one before it. A line starting with the anchor's text counts; failing any, a line containing it."""
    hi = len(lines) if hi is None else hi
    if not anchors:
        return [(lo, hi)]
    want = anchors[0].strip()
    hits = [i for i in range(lo, hi) if lines[i].strip().startswith(want)] or \
        [i for i in range(lo, hi) if want in lines[i]]
    out = []
    for h in hits:
        b_lo, b_hi = _block(lines, h, hi)
        out += _anchor_regions(lines, anchors[1:], b_lo, b_hi)
    return out


_DEFLINE = re.compile(r"^[ \t]*((class|(async[ \t]+)?def|function|func|fn)[ \t])")
_TOPLINE = re.compile(r"^[A-Za-z_$]")


def _heading_regions(lines: list[str], heading: str, n_old: int) -> list[tuple[int, int]]:
    """Where a hunk under git's section heading can start: after a line that begins with the heading, and before
    the next line git would have used as a heading instead (a def or class line at any depth, git's python
    driver; or a line at column 0, git's default), whichever comes later. The region runs n_old - 1 lines past
    that, so the hunk's own lines fit, but no second copy can start there."""
    want, out = heading.strip(), []
    for a in [i for i, ln in enumerate(lines) if ln.strip().startswith(want)] or \
            [i for i, ln in enumerate(lines) if want in ln]:
        nxt_def = next((j for j in range(a + 1, len(lines)) if _DEFLINE.match(lines[j])), len(lines))
        nxt_top = next((j for j in range(a + 1, len(lines)) if _TOPLINE.match(lines[j])), len(lines))
        if not _TOPLINE.match(lines[a]):  # indented: only the python driver writes it
            end = nxt_def
        elif not _DEFLINE.match(lines[a]):  # a column-0 line that is not a def: only the default driver
            end = nxt_top
        else:
            end = max(nxt_def, nxt_top)
        out.append((a + 1, min(len(lines), end + max(0, n_old - 1))))
    return out


def _apply_in(text: str, h, lo: int, hi: int, strict: bool) -> tuple[str | None, str]:
    lines = text.split("\n")
    out, how = apply_hunk("\n".join(lines[lo:hi]), h, strict)
    if out is None:
        return None, ""
    return "\n".join(lines[:lo] + out.split("\n") + lines[hi:]), how


def apply_hunk_located(text: str, h, strict: bool = False) -> tuple[str | None, str, str]:
    """apply_hunk, then, if the hunk did not match exactly once, its @@ anchors or End of File mark.
    Returns (new text or None, how it matched, a note on an anchor that was not found)."""
    out, how = apply_hunk(text, h, strict)
    if out is not None:
        return out, how, ""
    anchors, eof = getattr(h, "anchors", None), getattr(h, "eof", False)
    lines = text.split("\n")
    if anchors:
        n_old = sum(1 for x in h if x[0] != "+")
        regs = _heading_regions(lines, anchors[0], n_old) if getattr(h, "heading", False) \
            else _anchor_regions(lines, anchors)
        if not regs:
            return None, "", f"The @@ anchor {' / '.join(anchors)!r} is not a line in the file."
        # every place in the file where the hunk's old lines stand (exactly, or ignoring spacing): a region
        # that holds two of them is as ambiguous as two regions holding one each
        old_l = [x[1] for x in h if x[0] != "+"]
        strip = [ln.strip() for ln in lines]
        want = [ln.strip() for ln in old_l]
        spots = [i for i in range(len(lines) - n_old + 1) if strip[i:i + n_old] == want] if n_old else []
        covered = {i for i in spots for lo, hi in regs if lo <= i and i + n_old <= hi}
        if len(covered) > 1:
            return None, "", (f"The @@ anchor {' / '.join(anchors)!r} still leaves {len(covered)} places where the "
                              "hunk fits; add more context lines" + ("." if getattr(h, "heading", False) else
                                                                     ", or the enclosing class as another @@ line before it."))
        if len(covered) == 1:
            i = covered.pop()
            out, how = _apply_in(text, h, i, i + n_old, strict)
            if out is not None:
                return out, how + "+anchor", ""
        fits = [r for r in dict.fromkeys(regs) if _apply_in(text, h, r[0], r[1], strict)[0] is not None]
        if len(fits) == 1:
            out, how = _apply_in(text, h, fits[0][0], fits[0][1], strict)
            return out, how + "+anchor", ""
        if len(fits) > 1:
            return None, "", (f"The @@ anchor {' / '.join(anchors)!r} names {len(fits)} places where the hunk "
                              "fits; add more context lines" + ("." if getattr(h, "heading", False) else
                                                                ", or the enclosing class as another @@ line before it."))
    if eof:
        n_old = sum(1 for x in h if x[0] != "+")
        tail = len(lines)
        while tail > 0 and not lines[tail - 1].strip():
            tail -= 1
        out, how = _apply_in(text, h, max(0, tail - n_old), len(lines), strict)
        if out is not None:
            return out, how + "+eof", ""
    return None, "", ""


def _patch_files(ctx: ToolContext, diff: str, path_arg, v4a: bool) -> list[FilePatch]:
    files = parse_patch(diff, v4a)
    if not v4a:  # before round 74: every hunk went to the last file named
        hunks = [h for f in files for h in f.hunks]
        last = next((f.path for f in reversed(files) if f.path), None)
        files = [FilePatch("update", last)]
        files[0].hunks = hunks
    named = [f.path for f in files if f.path]
    if len(files) > 1:
        raise ToolError(f"This patch changes {len(files)} files ({', '.join(named)}); apply_patch takes one file "
                        "per call, and nothing was changed.", "Send one apply_patch call for each file.")
    if not files:
        raise ToolError("The patch has no changes.", "Use lines starting with '-' to remove and '+' to add.")
    f = files[0]
    if f.op == "delete":
        raise ToolError(f"apply_patch does not delete files; {f.path} was not changed.",
                        "Delete it with the shell (rm), or leave it.")
    if f.move_to:
        raise ToolError(f"apply_patch does not move files; {f.path} was not changed.",
                        "Move it with the shell (mv), then patch it under its new name.")
    if path_arg and f.path and f.op == "add":
        f.path = str(path_arg)
    return files


def apply_patch(ctx: ToolContext, args: dict[str, Any]) -> str:
    v4a = ctx.config.on(V4A)
    diff = str(args.get("patch", ""))
    f = _patch_files(ctx, diff, args.get("path"), v4a)[0]
    path = args.get("path") or f.path
    hunks = f.hunks
    if not path:
        raise ToolError("No file named.", "Give path, or a '+++ b/<file>' header in the patch.")
    if not hunks or (f.op == "add" and not hunks[0]):
        raise ToolError("The patch has no changes.", "Use lines starting with '-' to remove and '+' to add.")
    p: Path = ctx.resolve(path, for_write=True)
    if f.op == "add":
        if p.exists():
            raise ToolError(f"{path} already exists, so '*** Add File' would overwrite it; nothing was changed.",
                            "Use '*** Update File' with the lines to change, or read it first and use write_file.")
        text = "\n".join(t for _, t, _ in hunks[0]) + "\n"
        _write_checked(ctx, p, text, None)
        if ctx.agent is not None:
            ctx.agent.stats["patch_add"] = ctx.agent.stats.get("patch_add", 0) + 1
        return f"Created {ctx.rel(p)} ({len(hunks[0])} lines)."
    if not p.exists():
        raise ToolError(f"File not found: {path}", "Use write_file to create a new file.")
    _check_stale(ctx, p)
    orig = text = p.read_text()
    how = []
    strict = bool(ctx.config.extra.get("apply_patch.strict"))
    for i, h in enumerate(hunks, 1):
        if v4a:
            out, m, note = apply_hunk_located(text, h, strict)
        else:
            (out, m), note = apply_hunk(text, h, strict), ""
        if out is None:
            old, _ = _sides(h)
            hint = _closest(text, old) if ctx.config.actionable_errors else ""
            raise ToolError(f"Hunk {i} of {len(hunks)} did not match {ctx.rel(p)}; nothing was changed."
                            + (" " + note if note else ""),
                            (hint + "\n" if hint else "") + "Re-read the file and copy the '-' and context lines exactly"
                            + (", or name the enclosing def or class after @@." if v4a else "."))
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


SCHEMA_V4A = ToolSchema(
    SCHEMA.name,
    SCHEMA.description + " The '*** Begin Patch' / '*** Update File:' format also works; to place a hunk whose "
    "lines appear more than once, name the enclosing def or class after @@ (e.g. '@@ def g(y):').",
    SCHEMA.parameters, examples=SCHEMA.examples)


@register(FLAG)
class ApplyPatchTool(Middleware):
    def tools(self, agent) -> list:
        return [Tool(SCHEMA_V4A if agent.config.on(V4A) else SCHEMA, apply_patch)]
