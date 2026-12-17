"""Compact tables for JSON lists of records (flag result_tables, applied inside result_shaping).

A list of records repeats every key in every record. Written as a table, the keys appear once:

    orders[3]{id,customer.name,total,status}:
    1001,Acme,120.5,paid
    1002,"Smith, J",80,open
    1003,Beta Ltd,,refunded

Cells: numbers, true, false and null as in JSON; a plain string bare; a string that holds a comma, quote,
bracket at the start, newline or edge space, or that would read as a number/true/false/null, in JSON quotes;
lists and objects as compact JSON. An empty cell means the record has no such key. A nested object whose every
present value is itself an object is flattened one level (customer.name). Lists whose records share
few keys (under half the cells filled) stay JSON. Nothing is lost: `untabulate`
turns the text back into the same JSON value, and the tests check that on every payload.

A dict whose values include such lists keeps its other fields as one JSON line, with "[table below]" in place
of each list, then the tables follow. Anything else stays JSON.
"""
from __future__ import annotations

import json
import re
from typing import Any

PLACEHOLDER = "[table below]"
_NUM = re.compile(r"-?\d+(\.\d+)?([eE][+-]?\d+)?$")
_HEADER = re.compile(r"^(?P<name>[^\[\n]*)\[(?P<n>\d+)\]\{(?P<keys>.*)\}:$")
_UNSAFE = set(',"\n\r\t')
MAX_KEYS = 40
MIN_FILL = 0.5  # share of cells that must hold a value


def _bare_ok(s: str) -> bool:
    return (bool(s) and not (_UNSAFE & set(s)) and s == s.strip() and s[0] not in "[{"
            and s not in ("true", "false", "null") and not _NUM.match(s))


def cell(v: Any) -> str:
    if isinstance(v, str):
        return v if _bare_ok(v) else json.dumps(v, ensure_ascii=False)
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _flat_keys(rows: list[dict]) -> tuple[list[str], set[str]] | None:
    """(column keys in first-seen order, the flattened ones). Fields whose every present value is a non-empty
    object are flattened one level. None when the rows do not make a clean table."""
    order: list[str] = []
    for r in rows:
        for k in r:
            if k not in order:
                order.append(k)
    cols: list[str] = []
    flat: set[str] = set()
    for k in order:
        if "." in k:
            return None  # a dotted key would read back as a nested one
        vals = [r[k] for r in rows if k in r]
        if all(isinstance(v, dict) and v and all("." not in s for s in v) for v in vals):
            sub: list[str] = []
            for v in vals:
                for s in v:
                    if s not in sub:
                        sub.append(s)
            for s in sub:
                cols.append(f"{k}.{s}")
                flat.add(f"{k}.{s}")
        else:
            cols.append(k)
    if len(cols) > MAX_KEYS or len(set(cols)) != len(cols):
        return None
    return cols, flat


def _get(r: dict, col: str, flat: set[str]):
    if col in flat:
        head, tail = col.split(".", 1)
        sub = r.get(head)
        if isinstance(sub, dict) and tail in sub:
            return True, sub[tail]
        return False, None
    if col in r:
        return True, r[col]
    return False, None


def table(name: str, rows: list[dict]) -> str | None:
    found = _flat_keys(rows)
    if found is None:
        return None
    cols, flat = found
    filled = sum(_get(r, c, flat)[0] for r in rows for c in cols)
    if filled < MIN_FILL * len(rows) * len(cols):
        return None  # mostly-empty rows are a run of commas the model has to count
    head_name = name if name == "" or _bare_ok(name) else json.dumps(name, ensure_ascii=False)
    if "[" in head_name or "{" in head_name or "\n" in head_name:
        return None
    lines = [f"{head_name}[{len(rows)}]{{{','.join(cell(c) for c in cols)}}}:"]
    for r in rows:
        out = []
        for c in cols:
            present, v = _get(r, c, flat)
            out.append(cell(v) if present else "")
        lines.append(",".join(out))
    return "\n".join(lines)


def _records(v: Any, min_rows: int) -> bool:
    return isinstance(v, list) and len(v) >= min_rows and all(isinstance(x, dict) and x for x in v)


def tabulate(value: Any, min_rows: int = 3) -> str | None:
    """Table text for a list of records, or for a dict holding such lists; None when nothing applies."""
    if _records(value, min_rows):
        return table("items", value)
    if isinstance(value, dict):
        keys = [k for k, v in value.items() if _records(v, min_rows)]
        if not keys:
            return None
        parts, rest = [], dict(value)
        for k in keys:
            t = table(k, value[k])
            if t is None:
                continue
            parts.append(t)
            rest[k] = PLACEHOLDER
        if not parts:
            return None
        return "\n".join([json.dumps(rest, ensure_ascii=False)] + parts)
    return None


# ---- decoding (tests and the bench use it to prove nothing is lost) ----

def _split_row(line: str) -> list[str]:
    cells, buf, depth, quote, esc = [], [], 0, False, False
    for ch in line:
        if quote:
            buf.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                quote = False
            continue
        if ch == '"':
            quote = True
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            cells.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    cells.append("".join(buf))
    return cells


def _parse_cell(c: str) -> Any:
    if c.startswith(('"', "[", "{")) or c in ("true", "false", "null") or _NUM.match(c):
        return json.loads(c)
    return c


def _parse_table(lines: list[str]) -> tuple[str, list[dict]]:
    m = _HEADER.match(lines[0])
    if not m:
        raise ValueError(f"not a table header: {lines[0]!r}")
    name = m.group("name")
    name = json.loads(name) if name.startswith('"') else name
    cols = [_parse_cell(c) for c in _split_row(m.group("keys"))]
    rows = []
    for line in lines[1:1 + int(m.group("n"))]:
        r: dict = {}
        for c, raw in zip(cols, _split_row(line)):
            if raw == "":
                continue
            v = _parse_cell(raw)
            if "." in c:  # tables never hold dotted keys except flattened ones
                head, tail = c.split(".", 1)
                r.setdefault(head, {})[tail] = v
            else:
                r[c] = v
        rows.append(r)
    return name, rows


def untabulate(text: str) -> Any:
    lines = text.split("\n")
    if _HEADER.match(lines[0]):  # a top-level list ("items[n]{...}:")
        return _parse_table(lines)[1]
    value = json.loads(lines[0])
    i = 1
    while i < len(lines):
        m = _HEADER.match(lines[i])
        if not m:
            raise ValueError(f"expected a table header at line {i + 1}")
        n = int(m.group("n"))
        name, rows = _parse_table(lines[i:i + 1 + n])
        value[name] = rows
        i += 1 + n
    return value


def is_table_text(text: str) -> bool:
    return any(_HEADER.match(line) for line in text.split("\n")[:50])
