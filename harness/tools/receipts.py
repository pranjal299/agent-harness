"""Write receipts and the lazy-edit guard (tools round 61).

edit_receipts: write_file, edit_file and apply_patch used to answer "Edited x." whatever happened. A
receipt says what changed on disk, read back after the write:

    Edited app.py.
    [changed lines 41-44 of 120 (+3 -1)]

and says so when nothing changed ("[no change: the file's content is the same as before]"), or when
write_file replaced a whole existing file ("[replaced the whole file: 312 lines before, 40 now; 290
removed, 18 added]"). A practitioner report (log: change receipts from write tools) found agents claim
changes their write tools never made; the receipt is the tool's own record to check the claim against.

lazy_edit_guard: models sometimes write `# ... rest of the code unchanged ...` in place of code they
did not want to retype, and the write deletes that code (Aider measured this "lazy coding" and built its
edit format around it). Before write_file, edit_file or apply_patch runs, the guard looks for a comment
line in the new text that stands for omitted code and was not in the file before. When the same call
also removes at least lazy_edit_guard.min_removed lines (default 5), it refuses the call and says which
line and how many lines would go. The same call sent again unchanged goes through, so a deliberate
placeholder is one retry away.
"""
from __future__ import annotations

import difflib
import hashlib
import re

from ..config import register_flag
from ..middleware import Middleware, register

RECEIPTS = register_flag("edit_receipts", "After write_file, edit_file or apply_patch, add a receipt read back from "
                         "disk: which lines changed (+added -removed), 'no change' when the file is the same as "
                         "before, and how many lines a whole-file overwrite removed (practitioner report: agents "
                         "claim changes their write tools never made)", area="tools")
GUARD = register_flag("lazy_edit_guard", "Refuse a write_file, edit_file or apply_patch whose new text adds a comment "
                      "standing for omitted code (`# ... rest unchanged ...`) while removing at least "
                      "lazy_edit_guard.min_removed (default 5) lines; the same call sent again goes through (Aider: "
                      "lazy elision comments delete code)", area="tools")

WRITE_TOOLS = ("write_file", "edit_file", "apply_patch")

_COMMENT = re.compile(r"^\s*(?:#+|//+|/\*+|\*+|<!--|--|;+|%+|\{/\*)\s*(.*?)\s*(?:\*+/|-->|\*/\})?\s*$")
_ELLIPSIS = re.compile(r"\.\.\.|…|\. \. \.")
_STRONG = [
    re.compile(r"\brest of (?:the |this |your )?(?:file|code|function|class|module|implementation|method|body|"
               r"tests?|logic|component|script|program|config|file's content)\b", re.I),
    re.compile(r"\b(?:code|content|implementation|logic|body|everything|methods?|functions?|tests?|imports?)"
               r"(?: below| above| here| that follows)? (?:remains?|stays?|is|are|left|kept) (?:the )?"
               r"(?:same|unchanged|as[- ]is|as before|untouched)\b", re.I),
    re.compile(r"\b(?:omitted|elided|truncated|abbreviated|shortened|skipped|removed) for (?:brevity|space|clarity)\b",
               re.I),
    re.compile(r"\bsame as (?:before|above|original|previous|the original)\b", re.I),
    re.compile(r"\b(?:existing|original|previous|unchanged|other|remaining) (?:code|methods|functions|implementation|"
               r"imports|tests|logic|content|fields|cases|lines|handlers|routes) (?:goes |go |stays |remains? )?"
               r"(?:here|unchanged|as[- ]is|as before)\b", re.I),
    re.compile(r"\b(?:keep|leave) (?:the )?(?:existing|rest|original|remaining|other)\b.*\b(?:as[- ]is|unchanged|"
               r"same)\b", re.I),
]
_WEAK = re.compile(r"\b(?:existing|rest|remaining|remainder|same|unchanged|previous|original|omitted|other|others|"
                   r"helpers?|snip|snipped|etc|and so on|more|as before|as[- ]is|lines|unmodified|untouched|kept)\b",
                   re.I)
# a short comment that names omitted code (subject) and says it is left as it was (state), in either order
_SUBJECT = re.compile(r"\b(?:rest|remainder|remaining|others?|everything else|previous|existing|original|"
                      r"unchanged code|code (?:below|above))\b", re.I)
_STATE = re.compile(r"\b(?:unchanged|remains?|stays?|as it was|as they were|as[- ]is|as before|the same|omitted|"
                    r"untouched|unmodified|not shown|elided|snipped)\b", re.I)
_WRAPPED = re.compile(r"^[<\[(].*[>\])]$")


def is_placeholder(line: str) -> bool:
    """A comment line that stands for code left out."""
    m = _COMMENT.match(line)
    if not m:
        return False
    body = m.group(1).strip()
    if not body:
        return False
    if re.fullmatch(r"(?:\.\.\.|…|\. \. \.)+", body) or re.fullmatch(r"\[?(?:\.\.\.|…)\]?", body):
        return True
    if any(p.search(body) for p in _STRONG):
        return True
    if _ELLIPSIS.search(body) and _WEAK.search(body):
        return True
    if len(body) <= 80 and _SUBJECT.search(body) and (_STATE.search(body) or _WRAPPED.match(body)):
        return True
    return False


def new_placeholders(new: str, before: str) -> list[tuple[int, str]]:
    """Placeholder comment lines in `new` whose text does not already appear in `before`."""
    seen = {ln.strip() for ln in before.splitlines()}
    return [(i, ln.strip()) for i, ln in enumerate(new.splitlines(), 1)
            if ln.strip() not in seen and is_placeholder(ln)]


def removed_count(old: str, new: str) -> int:
    """Lines of `old` that are not kept in `new` (by a line diff)."""
    a, b = old.splitlines(), new.splitlines()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    kept = sum(blk.size for blk in sm.get_matching_blocks())
    return len(a) - kept


def _diff_regions(old: str, new: str) -> tuple[list[tuple[int, int]], int, int]:
    """Changed regions as 1-based line ranges in the new text, plus lines added and removed."""
    a, b = old.splitlines(), new.splitlines()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    regions, added, removed = [], 0, 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        added += j2 - j1
        removed += i2 - i1
        start = j1 + 1
        end = max(j2, j1 + 1)  # a pure deletion is shown at the line where it happened
        if regions and start <= regions[-1][1] + 1:
            regions[-1] = (regions[-1][0], max(regions[-1][1], end))
        else:
            regions.append((start, end))
    return regions, added, removed


def receipt(tool: str, old: str | None, new: str) -> str:
    if old is None:
        return ""  # a new file: "Wrote x (n lines)" already says it
    if old == new:
        return "[no change: the file's content is the same as before]"
    regions, added, removed = _diff_regions(old, new)
    total = len(new.splitlines())
    if tool == "write_file":
        before = len(old.splitlines())
        return (f"[replaced the whole file: {before} lines before, {total} now; {removed} removed, {added} added]"
                if removed > 0 or added > 0 else "[changed only whitespace at line ends]")
    if not regions:
        return "[changed only line endings or a final newline]"
    shown = [f"{s}" if s == e else f"{s}-{e}" for s, e in regions[:5]]
    more = f" and {len(regions) - 5} more" if len(regions) > 5 else ""
    where = (f"lines {shown[0]}" if len(regions) == 1 else f"{len(regions)} places: lines {', '.join(shown)}{more}")
    return f"[changed {where} of {total} (+{added} -{removed})]"


def _target(agent, call):
    args = call.args if isinstance(call.args, dict) else {}
    path = args.get("path")
    if call.name == "apply_patch" and not path:
        from .patch import parse_hunks
        path, _ = parse_hunks(str(args.get("patch", "")))
    if not path:
        return None
    try:
        return agent.ctx.resolve(str(path))
    except Exception:  # noqa: BLE001  the tool reports a bad path itself
        return None


def _read(p) -> str | None:
    try:
        return p.read_text() if p is not None and p.is_file() else None
    except (OSError, UnicodeDecodeError):
        return None


def _sides(call, before: str | None) -> tuple[str, str, str] | None:
    """(old text, new text, text the placeholder must be new to) for the guard, or None."""
    args = call.args if isinstance(call.args, dict) else {}
    if call.name == "write_file":
        if before is None:
            return None
        return before, str(args.get("content", "")), before
    if call.name == "edit_file":
        return str(args.get("old_string", "")), str(args.get("new_string", "")), before or ""
    if call.name == "apply_patch":
        from .patch import parse_hunks
        _, hunks = parse_hunks(str(args.get("patch", "")))
        old = "\n".join(t for h in hunks for k, t, _ in h if k in (" ", "-"))
        new = "\n".join(t for h in hunks for k, t, _ in h if k in (" ", "+"))
        return old, new, before or ""
    return None


@register(GUARD)
class LazyEditGuard(Middleware):
    def before_tool(self, agent, call):
        if call.name not in WRITE_TOOLS or not isinstance(call.args, dict):
            return None
        p = _target(agent, call)
        before = _read(p)
        sides = _sides(call, before)
        if sides is None:
            return None
        old, new, base = sides
        found = new_placeholders(new, base)
        if not found:
            return None
        gone = removed_count(old, new)
        try:
            floor = int(agent.config.extra.get("lazy_edit_guard.min_removed", 5))
        except (TypeError, ValueError):
            floor = 5
        if gone < floor:
            return None
        key = hashlib.sha256(repr((call.name, sorted(call.args.items(), key=str))).encode()).hexdigest()
        refused = agent.__dict__.setdefault("_lazy_refused", set())
        if key in refused:
            refused.discard(key)
            agent.stats["lazy_edit_overrides"] = agent.stats.get("lazy_edit_overrides", 0) + 1
            return None
        refused.add(key)
        agent.stats["lazy_edit_blocks"] = agent.stats.get("lazy_edit_blocks", 0) + 1
        line_no, text = found[0]
        where = f"line {line_no} of the new text" if call.name != "write_file" else f"line {line_no}"
        rel = agent.ctx.rel(p) if p is not None else str(call.args.get("path", "the file"))
        return (f"Error: not applied to {rel}: the new text has a placeholder comment instead of code "
                f"({where}: `{text[:80]}`), and this call would delete {gone} line{'s' if gone != 1 else ''} "
                f"that the placeholder stands for.\nHint: write out the code in full, or edit only the lines that "
                f"change (edit_file with a small old_string). If the comment is really meant to be in the file, "
                f"send the same call again.")


@register(RECEIPTS)
class EditReceipts(Middleware):
    def before_tool(self, agent, call):
        if call.name in WRITE_TOOLS and isinstance(call.args, dict):
            snaps = agent.__dict__.setdefault("_receipt_before", {})
            if len(snaps) > 64:
                snaps.clear()
            p = _target(agent, call)
            snaps[call.id] = (p, _read(p))
        return None

    def after_tool(self, agent, call, out, is_error):
        snaps = agent.__dict__.get("_receipt_before", {})
        snap = snaps.pop(call.id, None)
        if is_error or snap is None or call.name not in WRITE_TOOLS:
            return None
        p, old = snap
        p = _target(agent, call) or p  # a middleware may have filled the path in
        new = _read(p)
        if new is None:
            return None
        note = receipt(call.name, old, new)
        if not note:
            return None
        if note.startswith("[no change"):
            agent.stats["edit_noops"] = agent.stats.get("edit_noops", 0) + 1
        agent.stats["edit_receipts"] = agent.stats.get("edit_receipts", 0) + 1
        return f"{out}\n{note}"
