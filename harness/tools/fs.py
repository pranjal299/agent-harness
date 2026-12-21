"""File tools: read (windowed), write, edit (exact + fuzzy), list, grep.

Design notes (see docs/RESEARCH.md):
* SWE-agent: windowed viewer (100 lines) beat whole-file reads; lint-on-edit beat no lint.
* aider: flexible patching of imperfect edits cut edit errors ~9x.
* Staleness check: refuse to overwrite a file that changed since the agent read it.
"""
from __future__ import annotations

import ast
import difflib
import fnmatch
import os
import re
from pathlib import Path
from typing import Any

from ..config import register_flag
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError
from .linenums import format_lines, mode_for, model_name

BLANK_EDGE = register_flag(
    "edit_anchor_blank_edge",
    "An old_string that starts with a blank line only matches where that blank line is a real line, not the "
    "end of the line before it (a plain substring match let such edits land beside the line they meant to "
    "replace)",
    area="tools",
)

READ_GUARD = register_flag(
    "read_file_guard", "read_file reports binary files by type and size instead of dumping replacement "
    "characters, and cuts lines over 2000 characters (minified code, data blobs) with a note on how to see "
    "the rest; without it one huge line can fill the output cap so that only the header survives", area="tools")
MAX_LINE = 2000
_MAGIC = [(b"\x89PNG", "PNG image"), (b"\xff\xd8\xff", "JPEG image"), (b"GIF8", "GIF image"), (b"%PDF", "PDF"),
          (b"PK\x03\x04", "zip archive"), (b"\x7fELF", "executable"), (b"\x1f\x8b", "gzip archive"),
          (b"SQLite format 3", "SQLite database")]


def _binary_note(ctx: ToolContext, p: Path) -> str | None:
    with open(p, "rb") as f:
        head = f.read(8192)
    if b"\x00" not in head:
        return None
    kind = next((name for magic, name in _MAGIC if head.startswith(magic)), "binary file")
    return (f"[{ctx.rel(p)} is a {kind} ({p.stat().st_size} bytes), not text, so it is not shown. "
            f"Inspect it with bash if you need to, e.g. `file {ctx.rel(p)}` or `xxd {ctx.rel(p)} | head`.]")


def _cut_line(line: str, n: int, rel: str) -> str:
    if len(line) <= MAX_LINE:
        return line
    return (f"{line[:MAX_LINE]} [... {len(line) - MAX_LINE} more characters on this line; see them with bash: "
            f"sed -n '{n}p' {rel} | cut -c{MAX_LINE + 1}-{2 * MAX_LINE}]")


GREP_GUARD = register_flag(
    "grep_guard", "grep skips binary files (and says how many matched), shows each hit as a window around the "
    "match instead of the first 200 characters of the line, and when hits pass max_results lists the "
    "remaining files with their counts so the model can narrow the search", area="tools")
GREP_WINDOW = 200

GREP_DEFS = register_flag(
    "grep_definitions_first", "When grep finds more matches than it shows, show the lines that define a matched "
    "name (def, class, assignment, function, const, type and the like) first, so the definition is not lost "
    "past the cap", area="tools")

_DEF_RX = [re.compile(p) for p in (
    r"^\s*(?:async\s+)?def\s+(\w+)",
    r"^\s*class\s+(\w+)",
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s+(\w+)",
    r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*[=:]",
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:fn|func|fun)\s+(?:\([^)]*\)\s*)?(\w+)",
    r"^\s*(?:export\s+)?(?:pub\s+)?(?:struct|interface|type|enum|trait|union)\s+(\w+)",
    r"^(\w+)\s*(?::[^=]+)?=(?!=)",
)]


DEFS_SHOWN = 10
_HIT_FILE = re.compile(r"^(.*?):\d+: ")


def definition_name(line: str) -> str | None:
    """The name a line defines, by language-agnostic patterns; None for other lines."""
    for rx in _DEF_RX:
        m = rx.match(line)
        if m:
            return m.group(1)
    return None


def _defines_match(line: str, rx: re.Pattern) -> bool:
    name = definition_name(line)
    return bool(name) and any(m.start() <= line.find(name) < m.end() or name in m.group(0)
                              for m in rx.finditer(line))



def _hit_text(line: str, m: re.Match) -> str:
    line = line.strip()
    if len(line) <= GREP_WINDOW:
        return line
    s = line.find(m.group(0)) if m.group(0) else -1
    s = max(0, s) if s >= 0 else 0
    start = max(0, s - (GREP_WINDOW - len(m.group(0))) // 2)
    piece = line[start:start + GREP_WINDOW]
    return ("..." if start > 0 else "") + piece + ("..." if start + GREP_WINDOW < len(line) else "")


RELATIVE_INDENT = register_flag(
    "fuzzy_edit_relative_indent",
    "Fuzzy edits keep each line's indentation relative to old_string (tabs counted as 4 columns) and refuse "
    "a match whose relative indentation differs; the older re-indent shifted only lines indented like the first",
    area="tools",
)

SKIP_DIRS = {".git", "__pycache__", ".harness", "node_modules", ".venv"}


def _lint(path: Path, text: str) -> str | None:
    if path.suffix != ".py":
        return None
    try:
        ast.parse(text)
    except SyntaxError as e:
        line = (e.text or "").rstrip()
        return f"SyntaxError: {e.msg} at line {e.lineno}: {line}"
    return None


def _check_stale(ctx: ToolContext, p: Path) -> None:
    if not ctx.config.stale_edit_check or not p.exists():
        return
    key = str(p)
    if key not in ctx.read_state:
        raise ToolError(
            f"Refusing to modify {ctx.rel(p)}: you have not read it in this session.",
            "Read the file first (read_file), then make the change.",
        )
    if ctx.read_state[key] != ctx.digest(p):
        raise ToolError(
            f"Refusing to modify {ctx.rel(p)}: it changed on disk since you last read it.",
            "Read it again to see the current content, then redo the change on top of it.",
        )


def _drop_stale_bytecode(p: Path) -> None:
    """Python checks .pyc freshness by mtime (whole seconds) and size, so a same-size edit within
    the second after a run keeps executing the old code. Delete the cached bytecode on every edit."""
    if p.suffix == ".py":
        for pyc in (p.parent / "__pycache__").glob(p.stem + ".*.pyc"):
            try:
                pyc.unlink()
            except OSError:
                pass


ATOMIC = register_flag(
    "atomic_writes",
    "File tools (write_file, edit_file, apply_patch) write to a temporary file beside the target, flush it to "
    "disk and rename it into place, so a crash, a kill or a full disk mid-write leaves the old file or the new "
    "one, never a cut-off file; the file's permissions are kept, and a file with hard links is still written in "
    "place so the links stay shared",
    area="tools",
)


_UMASK = os.umask(0)
os.umask(_UMASK)


def _atomic_write(p: Path, text: str) -> None:
    """Write `text` to `p` by temp file + fsync + rename (tools round 103). Raises OSError; the target is
    untouched when it does."""
    import tempfile
    mode = None
    try:
        st = p.stat()
        if st.st_nlink > 1:  # renaming would split the hard link; keep the old in-place write
            p.write_text(text)
            return
        mode = st.st_mode & 0o7777
    except FileNotFoundError:
        pass
    import time
    for old in p.parent.glob(f".{p.name}.*.harness-tmp"):  # left by an earlier write that was killed
        try:
            if time.time() - old.stat().st_mtime > 60:
                old.unlink()
        except OSError:
            pass
    fd, tmp = tempfile.mkstemp(prefix=f".{p.name}.", suffix=".harness-tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        else:
            os.chmod(tmp, 0o666 & ~_UMASK)  # what a plain write would have created
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:  # make the rename itself durable
        dfd = os.open(str(p.parent), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


def _write_checked(ctx: ToolContext, p: Path, new_text: str, old_text: str | None) -> str:
    err = _lint(p, new_text) if ctx.config.edit_lint else None
    if err:
        raise ToolError(
            f"Edit NOT applied to {ctx.rel(p)}: it would introduce a {err}",
            "Fix the replacement text (check indentation, brackets and quotes) and try again.",
        )
    p.parent.mkdir(parents=True, exist_ok=True)
    if ctx.config.on(ATOMIC):
        try:
            _atomic_write(p, new_text)
        except OSError as e:
            raise ToolError(f"Edit NOT applied to {ctx.rel(p)}: writing failed ({e.strerror or e}); the file is "
                            "unchanged.", "Free space or fix the cause, then try again.") from e
    else:
        p.write_text(new_text)
    _drop_stale_bytecode(p)
    ctx.read_state[str(p)] = ctx.digest(p)
    ctx.edit_counts[str(p)] = ctx.edit_counts.get(str(p), 0) + 1
    return ""


# ---------------------------------------------------------------- read_file
def read_file(ctx: ToolContext, args: dict[str, Any]) -> str:
    p = ctx.resolve(args["path"])
    if not p.exists():
        raise ToolError(f"File not found: {args['path']}", "Use list_dir or grep to find the right path.")
    if p.is_dir():
        raise ToolError(f"{args['path']} is a directory", "Use list_dir to see its contents.")
    guard = ctx.config.on(READ_GUARD)
    if guard:
        note = _binary_note(ctx, p)
        if note is not None:
            return note
    text = p.read_text(errors="replace")
    ctx.read_state[str(p)] = ctx.digest(p)
    lines = text.splitlines()
    if not ctx.config.read_window and "offset" not in args and "limit" not in args:
        if guard and any(len(ln) > MAX_LINE for ln in lines):
            return "\n".join(_cut_line(ln, i, ctx.rel(p)) for i, ln in enumerate(lines, 1))
        return text
    offset = max(1, int(args.get("offset", 1)))
    default_limit = ctx.config.read_window_lines if ctx.config.read_window else len(lines)
    limit = int(args.get("limit", default_limit))
    chunk = lines[offset - 1 : offset - 1 + limit]
    if guard:
        chunk = [_cut_line(line, i, ctx.rel(p)) for i, line in enumerate(chunk, start=offset)]
    body, note = format_lines(chunk, offset, mode_for(ctx.config, model_name(ctx)))
    end = offset + len(chunk) - 1
    header = f"[{ctx.rel(p)} lines {offset}-{end} of {len(lines)}{note}]"
    more = ""
    if end < len(lines):
        more = f"\n[{len(lines) - end} more lines; call read_file with offset={end + 1} to continue]"
    return f"{header}\n{body}{more}"


# ---------------------------------------------------------------- write_file
def write_file(ctx: ToolContext, args: dict[str, Any]) -> str:
    p = ctx.resolve(args["path"], for_write=True)
    _check_stale(ctx, p)
    old = p.read_text() if p.exists() else None
    _write_checked(ctx, p, args["content"], old)
    return f"Wrote {ctx.rel(p)} ({len(args['content'].splitlines())} lines)."


# ---------------------------------------------------------------- edit_file
def _fuzzy_replace(text: str, old: str, new: str) -> str | None:
    """Match `old` ignoring per-line leading/trailing whitespace; re-indent `new`.

    Mirrors aider's 'relative leading whitespace' strategy."""
    t_lines = text.splitlines(keepends=True)
    o_lines = [ln.strip() for ln in old.strip("\n").splitlines()]
    if not o_lines:
        return None
    n = len(o_lines)
    hits = [i for i in range(len(t_lines) - n + 1) if [ln.strip() for ln in t_lines[i : i + n]] == o_lines]
    if len(hits) != 1:
        return None
    i = hits[0]
    target_indent = re.match(r"\s*", t_lines[i]).group(0)
    new_lines = new.strip("\n").splitlines()
    first_new_indent = re.match(r"\s*", new_lines[0]).group(0) if new_lines else ""
    reindented = []
    for ln in new_lines:
        if ln.startswith(first_new_indent):
            ln = target_indent + ln[len(first_new_indent) :]
        reindented.append(ln + "\n")
    return "".join(t_lines[:i] + reindented + t_lines[i + n :])


def _cols(ws: str) -> int:
    return len(ws.expandtabs(4))


def _indent(ln: str) -> str:
    return ln[: len(ln) - len(ln.lstrip(" \t"))]


def _fuzzy_replace_relative(text: str, old: str, new: str, keep_blank_edges: bool = False) -> str | None:
    """Like _fuzzy_replace, but indentation is handled line by line, in columns.

    A match must have the same indentation, relative to its least indented line, as old_string
    (otherwise the edit could land with Python blocks shifted, so it is refused). new_string's lines
    are then moved by the difference between the file's base indentation and old_string's."""
    t_lines = text.splitlines(keepends=True)
    o_raw = (old if keep_blank_edges else old.strip("\n")).split("\n")
    o_lines = [ln.strip() for ln in o_raw]
    if not any(o_lines):
        return None
    n = len(o_lines)
    hits = [i for i in range(len(t_lines) - n + 1) if [ln.strip() for ln in t_lines[i : i + n]] == o_lines]
    if len(hits) != 1:
        return None
    i = hits[0]
    span = [ln.rstrip("\r\n") for ln in t_lines[i : i + n]]

    def rel(lines: list[str]) -> list[int | None]:
        cols = [_cols(_indent(ln)) if ln.strip() else None for ln in lines]
        base = min(c for c in cols if c is not None)
        return [None if c is None else c - base for c in cols]

    if rel(o_raw) != rel(span):
        return None
    o_base = min(_cols(_indent(ln)) for ln in o_raw if ln.strip())
    t_base = min(_cols(_indent(ln)) for ln in span if ln.strip())
    unit = "\t" if any(_indent(ln).startswith("\t") for ln in span) else " "
    shift = t_base - o_base
    out = []
    for ln in (new if keep_blank_edges else new.strip("\n")).split("\n"):
        if ln.strip():
            col = max(0, _cols(_indent(ln)) + shift)
            lead = "\t" * (col // 4) + " " * (col % 4) if unit == "\t" else " " * col
            ln = lead + ln.lstrip(" \t")
        out.append(ln + "\n")
    return "".join(t_lines[:i] + out + t_lines[i + n :])


def _closest(text: str, old: str) -> str:
    lines = text.splitlines()
    first = old.strip().splitlines()[0].strip() if old.strip() else ""
    best = difflib.get_close_matches(first, [ln.strip() for ln in lines], n=1, cutoff=0.5)
    if not best:
        return ""
    idx = [ln.strip() for ln in lines].index(best[0])
    window = "\n".join(f"{i + 1}| {lines[i]}" for i in range(max(0, idx - 1), min(len(lines), idx + 3)))
    return f"Closest match near line {idx + 1}:\n{window}"


def _find_all(text: str, old: str, anchor_blank_edge: bool) -> list[int]:
    """Non-overlapping match positions, as str.count/replace see them. With anchor_blank_edge, an
    old_string that starts with a newline must start at a line boundary, so its leading blank line
    is a real blank line."""
    out, i = [], text.find(old)
    while i != -1:
        if not (anchor_blank_edge and old.startswith("\n") and i > 0 and text[i - 1] != "\n"):
            out.append(i)
            i = text.find(old, i + len(old))
        else:
            i = text.find(old, i + 1)
    return out


def _replace_at(text: str, hits: list[int], n: int, new: str) -> str:
    parts, last = [], 0
    for i in hits:
        parts += [text[last:i], new]
        last = i + n
    return "".join(parts) + text[last:]


def edit_file(ctx: ToolContext, args: dict[str, Any]) -> str:
    p = ctx.resolve(args["path"], for_write=True)
    if not p.exists():
        raise ToolError(f"File not found: {args['path']}", "Use write_file to create a new file.")
    _check_stale(ctx, p)
    text = p.read_text()
    old, new = args["old_string"], args["new_string"]
    hits = _find_all(text, old, ctx.config.on(BLANK_EDGE)) if old else []
    count = len(hits)
    if count == 1 or (count > 1 and args.get("replace_all")):
        new_text = _replace_at(text, hits if args.get("replace_all") else hits[:1], len(old), new)
    elif count > 1:
        raise ToolError(
            f"old_string matches {count} places in {ctx.rel(p)}.",
            "Include more surrounding lines so it matches exactly once, or set replace_all=true.",
        )
    else:
        fuzzy = None
        if ctx.config.fuzzy_edit:
            if ctx.config.on(RELATIVE_INDENT):
                fuzzy = _fuzzy_replace_relative(text, old, new, keep_blank_edges=ctx.config.on(BLANK_EDGE))
            else:
                fuzzy = _fuzzy_replace(text, old, new)
        if fuzzy is None:
            hint = _closest(text, old) if ctx.config.actionable_errors else ""
            raise ToolError(
                f"old_string not found in {ctx.rel(p)}.",
                (hint + "\n" if hint else "") + "Copy old_string exactly from a fresh read_file (without the line-number prefix).",
            )
        new_text = fuzzy
    _write_checked(ctx, p, new_text, text)
    return f"Edited {ctx.rel(p)}."


# ---------------------------------------------------------------- list_dir
def list_dir(ctx: ToolContext, args: dict[str, Any]) -> str:
    root = ctx.resolve(args.get("path", "."))
    depth = int(args.get("depth", 2))
    if not root.is_dir():
        raise ToolError(f"Not a directory: {args.get('path', '.')}")
    out: list[str] = []
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        level = len(Path(dirpath).parts) - base_depth
        if level >= depth:
            dirnames[:] = []
        indent = "  " * level
        if level > 0:
            out.append(f"{indent[:-2]}{Path(dirpath).name}/")
        for f in sorted(filenames):
            out.append(f"{indent}{f}")
    return "\n".join(out) or "(empty)"


# ---------------------------------------------------------------- grep
def grep(ctx: ToolContext, args: dict[str, Any]) -> str:
    root = ctx.resolve(args.get("path", "."))
    try:
        rx = re.compile(args["pattern"])
    except re.error as e:
        raise ToolError(f"Invalid regex: {e}", "Escape special characters like ( [ . with a backslash.")
    glob = args.get("glob")
    max_hits = int(args.get("max_results", 50))
    hits: list[str] = []
    files = [root] if root.is_file() else sorted(
        Path(dp) / f for dp, dns, fs in os.walk(root) for f in fs if not (set(Path(dp).parts) & SKIP_DIRS)
    )
    total = 0
    guard = ctx.config.on(GREP_GUARD)
    binary_hits: list[str] = []
    overflow: dict[str, int] = {}
    defs_first = ctx.config.on(GREP_DEFS)
    defs: list[tuple[bool, str, str, bool]] = []  # (shown anyway, hit line, file, defines the match itself)
    for f in files:
        if glob and not fnmatch.fnmatch(f.name, glob):
            continue
        try:
            if guard:
                data = f.read_bytes()
                if b"\x00" in data[:8192]:
                    if rx.search(data.decode("latin-1")):
                        binary_hits.append(ctx.rel(f))
                    continue
                text = data.decode("utf-8", errors="replace")
            else:
                text = f.read_text(errors="replace")
            for i, line in enumerate(text.splitlines(), 1):
                m = rx.search(line)
                if m:
                    total += 1
                    if defs_first and len(defs) < 200 and _defines_match(line, rx):
                        shown = _hit_text(line, m) if guard else line.strip()[:200]
                        exact = definition_name(line) == m.group(0)
                        defs.append((len(hits) < max_hits, f"{ctx.rel(f)}:{i}: {shown}", ctx.rel(f), exact))
                    if len(hits) < max_hits:
                        shown = _hit_text(line, m) if guard else line.strip()[:200]
                        hits.append(f"{ctx.rel(f)}:{i}: {shown}")
                    elif guard:
                        overflow[ctx.rel(f)] = overflow.get(ctx.rel(f), 0) + 1
        except (OSError, UnicodeDecodeError):
            continue
    tail = ""
    if binary_hits:
        names = ", ".join(binary_hits[:5]) + (f" and {len(binary_hits) - 5} more" if len(binary_hits) > 5 else "")
        tail = f"\n[binary files that match, not shown: {names}]"
    if not hits:
        return f"No matches for {args['pattern']!r}." + (tail.replace("\n", " ", 1) if tail else "")
    defs_note = ""
    # definitions of exactly the matched text first, then of names that contain it; at most 10
    defs = sorted(defs, key=lambda d: not d[3])[:DEFS_SHOWN]
    late = [(h, f) for shown, h, f, _ in defs if not shown]
    if defs_first and total > len(hits) and late:
        # put every definition line first; the cap still holds, the tail gives way
        early = [h for shown, h, _, _ in defs if shown]
        rest = [h for h in hits if h not in early]
        lead = early + [h for h, _ in late]
        keep = max(0, max_hits - len(lead))
        for h in rest[keep:]:  # pushed past the cap: count them where the overflow list can name them
            m = _HIT_FILE.match(h)
            if guard and m:
                overflow[m.group(1)] = overflow.get(m.group(1), 0) + 1
        hits = lead + rest[:keep]
        for h, f in late:  # those lines are no longer "not shown"
            if guard and f in overflow:
                overflow[f] -= 1
                if overflow[f] <= 0:
                    del overflow[f]
        defs_note = f"\n[{len(lead)} definition line{'s' if len(lead) > 1 else ''} shown first]"
    more = ""
    if total > len(hits):
        more = f"\n[{total - len(hits)} more matches not shown; narrow the pattern or path]"
        if overflow:
            top = sorted(overflow.items(), key=lambda kv: (-kv[1], kv[0]))
            listed = ", ".join(f"{name} ({n})" for name, n in top[:20])
            extra = f" and {len(top) - 20} more files" if len(top) > 20 else ""
            more = (f"\n[{total - len(hits)} more matches not shown, in: {listed}{extra}. "
                    f"Narrow the pattern, or pass path= one of these files]")
    return "\n".join(hits) + defs_note + more + tail


def tools() -> list[Tool]:
    S = ToolSchema
    return [
        Tool(S("read_file", "Read a text file. Returns numbered lines in a window; use offset/limit to page.",
               {"type": "object", "properties": {"path": {"type": "string"}, "offset": {"type": "integer"},
                                                  "limit": {"type": "integer"}}, "required": ["path"]},
               examples=[{"path": "src/app.py"}, {"path": "src/app.py", "offset": 101, "limit": 50}]),
             read_file, read_only=True),
        Tool(S("write_file", "Create or overwrite a file with the given content.",
               {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"]},
               examples=[{"path": "notes/todo.txt", "content": "first line\n"}]),
             write_file),
        Tool(S("edit_file", "Replace old_string with new_string in a file. old_string must match exactly once "
                            "(copy it from read_file without the line-number prefix).",
               {"type": "object", "properties": {"path": {"type": "string"}, "old_string": {"type": "string"},
                                                  "new_string": {"type": "string"}, "replace_all": {"type": "boolean"}},
                "required": ["path", "old_string", "new_string"]},
               examples=[{"path": "src/app.py", "old_string": "    return a - b\n", "new_string": "    return a + b\n"}]),
             edit_file),
        Tool(S("list_dir", "List files under a directory (default depth 2).",
               {"type": "object", "properties": {"path": {"type": "string"}, "depth": {"type": "integer"}}},
               examples=[{"path": "."}]),
             list_dir, read_only=True),
        Tool(S("grep", "Search file contents with a regex. Returns path:line: text, capped.",
               {"type": "object", "properties": {"pattern": {"type": "string"}, "path": {"type": "string"},
                                                  "glob": {"type": "string"}, "max_results": {"type": "integer"}},
                "required": ["pattern"]},
               examples=[{"pattern": "def parse_", "glob": "*.py"}]),
             grep, read_only=True),
    ]
