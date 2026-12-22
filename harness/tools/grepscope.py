"""Name the function or class around each grep hit (flag grep_scope, tools round 116).

A grep hit shows one line. Whether `retry_limit` there is read in `Client.connect` or in a test helper is not on
that line, so the model reads around the hit, often one read_file per hit, before it can act on any of them.
Two results in the ideas log measure the cost of that gap:

  * SWElsp (arXiv 2612.29124): adding language-server symbol names to grep hits and traceback frames cut API
    cost per task 10 to 21% on SWE-bench Multilingual with mini-SWE-agent, resolve rate equal or up 0.3 to 1.7;
    the navigation tools alone, without the grep annotation, lost about 5 points.
  * AgentConnect (Aug 2026): search results with inline code context needed 3.2 follow-up reads per task
    against 15.2 for locations only.

This middleware wraps the built-in grep. Each hit in a source file gets the definition it sits in, appended as
`  [in Client.connect]`: Python through the `ast` module (classes, functions and async functions, nested), other
languages by indentation, taking the nearest earlier lines with less indentation that open a def, class, fn,
func, function, struct, impl or method. A hit on a top-level line gets nothing; so does a hit on a definition
line at the top level. A file that fails to parse as Python falls back to the indentation rule. Files over
`grep_scope.max_bytes` (1 MB) and data files (json, yaml, csv, md, txt, lock...) are left as they are. Scopes are
kept per file and rebuilt when the file's size or modification time changes, so a grep after an edit is right.

The tag is cut to `grep_scope.max_chars` (60) characters, keeping the innermost names. The hit text and its
`path:line:` prefix are left unchanged, so anything that reads grep output the old way still works.
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

from ..config import register_flag
from ..middleware import Middleware, register
from .base import registry_unchanged

FLAG = register_flag("grep_scope", "After each grep hit in a source file, name the function or class it sits in "
                     "(Python by ast, other languages by indentation), so the model need not read around each hit",
                     area="tools")

_HIT = re.compile(r"^(?P<path>[^\n\[]*?):(?P<line>\d+): ")
_SKIP_EXT = {".json", ".yaml", ".yml", ".toml", ".csv", ".tsv", ".md", ".txt", ".rst", ".lock", ".ini", ".cfg",
             ".log", ".xml", ".html", ".svg", ".env", ".sql"}
_MODS = r"(?:@[\w.]+(?:\([^)]*\))?\s+)*(?:(?:[a-z]+|pub\([^)]*\))\s+)*"  # annotations, then any lowercase modifiers
_OPEN = re.compile(
    r"^\s*" + _MODS +
    r"(?:(?:def|class|fn|func|fun|function\*?|struct|impl|trait|interface|enum|module|object|namespace|"
    r"record|union|extension|protocol)\s+(?:\([^)]*\)\s*)?(?P<n>[A-Za-z_$][\w$]*(?:[.:][A-Za-z_$][\w$]*)*"
    r"(?:<[^>]*>)?(?:\s+for\s+\w+)?)"
    r"|(?P<m>[A-Za-z_$][\w$]*)\s*(?:=\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*(?::\s*[^=]+)?=>)"
    r"|\([^;]*\)\s*(?::\s*[^{;=]+)?\{\s*$))")
# Java, C#, C++-style method heads: a return type, then the name (Class::name allowed) and parameters
_TYPED = re.compile(
    r"^\s*" + _MODS + r"(?:<[^>]*>\s+)?"
    r"(?P<t>[\w<>\[\],.?*&:]+)\s+[*&]*(?P<j>(?:[A-Za-z_]\w*::)*~?[A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:const\s*)?"
    r"(?:throws\s+[\w., ]+)?\s*\{?\s*$")
_KEYWORDS = {"if", "for", "while", "switch", "catch", "return", "else", "do", "try", "with", "elif", "match",
             "throw", "await", "yield", "case", "using", "lock", "foreach", "sizeof", "typeof", "go", "defer",
             "func", "function", "fn", "fun", "lambda", "unless", "until", "loop", "select", "when", "begin",
             "rescue", "ensure", "finally", "except", "guard", "repeat", "elsif", "elseif", "synchronized"}
_NOT_TYPE = _KEYWORDS | {"new", "delete", "print", "echo"}  # words before a call that are not a return type
_STAY = re.compile(r"^(?:[})\]{]|end\b)")  # at the opener's indent, still inside its block
_CLOSE = re.compile(r"^(?:\}|end\b)")  # ends the block (unless it opens another: "} else {")
# lines that open a block without naming a scope: callbacks, literals, continued expressions
_ANON = re.compile(r"=>|\bfunc\s*\(|\bfunction\s*\*?\s*\(|\bdo\s*(?:\|[^|]*\|)?\s*$|\blambda\b|[(\[,]\s*$|[=(:]\s*\{\s*$|"
                   r"^\s*return\b|^\s*\}")
# a line that looks like a definition head the rule does not know: name(...) then a block, or words then {
_HEADISH = re.compile(r"^\s*[\w@][\w\s.:<>,\[\]@*&~]*\([^;]*\)[^;=]*[{:]\s*$|^\s*[A-Za-z_][\w\s]*\{\s*$")


def _classify(raw: str) -> tuple[str, str]:
    """('def', name) for a recognized definition head, ('anon', '') for control flow and other blocks that name
    nothing, ('unknown', '') for something that looks like a definition the rule cannot read."""
    s = raw.strip()
    first = re.match(r"[}\s]*([A-Za-z_]\w*)", s)
    if first and first.group(1) in _KEYWORDS - {"func", "function", "fn", "fun"}:
        return "anon", ""
    m = _OPEN.match(raw)
    if m:
        name = (m.group("n") or m.group("m") or "").strip()
        name = re.sub(r"<[^>]*>", "", name)
        name = re.sub(r"\s+for\s+", " for ", name)
        if name and (m.group("n") or name.split()[0] not in _KEYWORDS):
            return "def", name
    t = _TYPED.match(raw)
    if t and t.group("t") not in _NOT_TYPE and t.group("j") not in _NOT_TYPE:
        return "def", t.group("j")
    if _ANON.search(s):
        return "anon", ""
    if _HEADISH.match(raw):
        return "unknown", ""
    return "anon", ""


def _python_scopes(text: str) -> list[str] | None:
    """For each line (1-based index), the dotted path of definitions it sits in; None if text is not Python."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None
    n = text.count("\n") + 2
    scope = [""] * n

    def walk(node, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}.{child.name}" if prefix else child.name
                start = child.lineno
                end = getattr(child, "end_lineno", None) or start
                # decorators and the def line belong to the enclosing scope; the body to this one
                body_start = child.body[0].lineno if child.body else end + 1
                for i in range(max(body_start, start + 1), min(end, n - 1) + 1):
                    scope[i] = name
                walk(child, name)
            else:
                walk(child, prefix)
    walk(tree, "")
    return scope


def _indent_scopes(text: str) -> list[str]:
    """Scope per line by indentation. A hit whose innermost enclosing definition-like head the rule cannot read gets
    no scope rather than an outer one, so a tag never names a block the hit is not directly in."""
    lines = text.split("\n")
    scope = [""] * (len(lines) + 2)
    stack: list[tuple[int, str, str]] = []  # (indent of the opening line, kind, name)

    def current() -> str:
        if stack and stack[-1][1] == "unknown":
            return ""
        return ".".join(n for _, k, n in stack if k == "def")
    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        if not s or s.startswith(("//", "#", "*", "/*", "--")):
            scope[i] = current()
            continue
        ind = len(raw) - len(raw.lstrip())
        # a closing brace at the opener's indent still belongs to that scope; anything else at or left of it ends it
        while stack and (ind < stack[-1][0] or (ind == stack[-1][0] and not _STAY.match(s))):
            stack.pop()
        scope[i] = current()
        if _CLOSE.match(s) and not s.endswith("{") and stack and ind == stack[-1][0]:
            stack.pop()
            continue
        kind, name = _classify(raw)
        if kind == "anon" and s.endswith(")") and _HEADISH.match(raw + " {"):
            nxt = next((ln.strip() for ln in lines[i:i + 3] if ln.strip()), "")
            if nxt == "{":
                kind = "unknown"
        if kind != "anon":
            stack.append((ind, kind, name))
    return scope


class _Cache:
    def __init__(self) -> None:
        self.data: dict[str, tuple[tuple[int, int], list[str]]] = {}

    def scopes(self, path: Path, max_bytes: int) -> list[str] | None:
        try:
            st = path.stat()
        except OSError:
            return None
        if st.st_size > max_bytes or path.suffix.lower() in _SKIP_EXT:
            return None
        key = (st.st_size, st.st_mtime_ns)
        hit = self.data.get(str(path))
        if hit and hit[0] == key:
            return hit[1]
        try:
            raw = path.read_bytes()
        except OSError:
            return None
        if b"\x00" in raw[:8192]:
            return None
        text = raw.decode("utf-8", errors="replace")
        sc = _python_scopes(text) if path.suffix == ".py" else None
        if sc is None:
            sc = _indent_scopes(text)
        if len(self.data) > 4000:
            self.data.clear()
        self.data[str(path)] = (key, sc)
        return sc


def _short(name: str, cap: int) -> str:
    """Keep the innermost names that fit; mark a cut with a leading '...'."""
    if len(name) <= cap:
        return name
    parts = name.split(".")
    out = parts[-1][:cap - 3]
    for p in reversed(parts[:-1]):
        if len(p) + 1 + len(out) + 3 > cap:
            break
        out = f"{p}.{out}"
    return "..." + out


def annotate(text: str, resolve, cache: _Cache, max_bytes: int = 1_000_000, cap: int = 60,
             indent_rule: bool = True) -> tuple[str, int]:
    """Append [in scope] to each path:line: hit of grep output; returns (text, hits tagged)."""
    out, tagged = [], 0
    for ln in text.split("\n"):
        m = _HIT.match(ln)
        if m:
            p = resolve(m.group("path"))
            sc = cache.scopes(p, max_bytes) if p is not None and (indent_rule or p.suffix == ".py") else None
            i = int(m.group("line"))
            if sc and 0 < i < len(sc) and sc[i]:
                ln = f"{ln}  [in {_short(sc[i], cap)}]"
                tagged += 1
        out.append(ln)
    return "\n".join(out), tagged


@register(FLAG)
class GrepScope(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        ex = agent.config.extra
        self.indent_rule = bool(ex.get("grep_scope.indent_rule", True))
        self.max_bytes = int(ex.get("grep_scope.max_bytes", 1_000_000))
        self.cap = int(ex.get("grep_scope.max_chars", 60))
        self.cache = _Cache()

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if t.name != "grep" or getattr(t, "_grepscope_owner", None) is self or getattr(t, "external", False) \
                    or getattr(t, "mcp_client", None) is not None:
                continue
            t._grepscope_owner = self
            t.fn = self._wrap(t.fn, agent)

    def _wrap(self, orig, agent):
        def fn(ctx, args):
            out = orig(ctx, args)
            if not isinstance(out, str) or not out or out.startswith("No matches"):
                return out
            root = ctx.resolve(args.get("path", "."))

            def resolve(rel: str):
                for base in (None, root if root.is_dir() else root.parent):
                    try:
                        p = ctx.resolve(rel) if base is None else (base / rel)
                    except Exception:
                        continue
                    if p.is_file():
                        return p
                return None
            new, n = annotate(out, resolve, self.cache, self.max_bytes, self.cap, self.indent_rule)
            if n:
                agent.stats["grep_scope_tagged"] = agent.stats.get("grep_scope_tagged", 0) + n
            return new
        fn.__wrapped__ = orig
        return fn
