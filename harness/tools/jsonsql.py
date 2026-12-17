"""SQL over saved JSON results (flag json_sql, tools round 63).

When a tool result is too long for context, the harness saves the whole output to a file and shows the head
(spill_to_file, or result_fields for MCP calls). If that output was JSON holding lists of records (an API
listing, `kubectl get -o json`, a JSONL log), the model is left paging through the file or writing a one-off
script to count, filter or join it. Vercel and Braintrust ran the same questions over the same data with an SQL
tool, with bash over JSON files, and with search and read: SQL got 100% at 156k tokens, bash 52.7% at 1.06M
(log: SQL tool vs bash-over-JSON).

This module adds:

- `sql_query(path, sql)`: loads a JSON, JSONL or CSV file in the workspace into an in-memory SQLite database
  and runs one read-only query. Each list of records becomes a table: a top-level list is `data`, a list under
  a key takes the key's name (`items`, `results`, `features`). Nested objects are flattened into dotted
  columns (`"user.login"`, quoted in SQL); lists and deeper objects are stored as JSON text, readable with
  SQLite's json_extract and json_each. With no sql it describes the tables.
- An offer after a spill: when a saved output loads into at least one table of `json_sql.min_rows` (10) rows,
  one line is added to the result naming the tables, their row counts and first columns, and how to query
  them. The tool is hidden until then (deferred), so sessions that never spill JSON pay nothing for it.

The database lives in memory and is rebuilt when the file changes; only SELECT, WITH, VALUES and EXPLAIN run,
and a query is stopped after `json_sql.timeout_s` (5) seconds.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
import time
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from . import tables
from .base import Tool, ToolContext, ToolError

FLAG = register_flag("json_sql", "Offer an SQL tool over a JSON, JSONL or CSV result once it is saved to a file "
                     "because it was too long to show", area="tools")

MAX_COLS = 200
MAX_DEPTH = 3  # nested objects flattened this many levels into dotted columns
_SPILL = re.compile(r"(?:Full output saved to|full result \(\d+ tokens\) is in) (\S+?\.(?:txt|json|jsonl|csv))[;.\s]")
_READ_ONLY = re.compile(r"^\s*(select|with|values|explain)\b", re.I)


# ---- loading ----

def parse(text: str, suffix: str = "") -> Any:
    """The data in a file's text: JSON, then JSONL, then a harness table, then CSV (for .csv files)."""
    s = text.strip()
    if not s:
        return None
    try:
        return json.loads(s)
    except ValueError:
        pass
    lines = [ln for ln in s.splitlines() if ln.strip()]
    if len(lines) > 1:
        try:
            return [json.loads(ln) for ln in lines]
        except ValueError:
            pass
    if tables.is_table_text(s):
        try:
            return tables.untabulate(s)
        except ValueError:
            pass
    if suffix == ".csv" or _csv_like(lines):
        rows = list(csv.DictReader(io.StringIO(s)))
        if rows and all(None not in r for r in rows):
            return [{k: _num(v) for k, v in r.items()} for r in rows]
    return None


_HEAD_FIELD = re.compile(r"[A-Za-z_][\w.-]*( [\w.-]+){0,3}")


def _csv_like(lines: list[str]) -> bool:
    """A header row of short names and the same number of commas on every line."""
    if len(lines) < 3 or "," not in lines[0] or len({ln.count(",") for ln in lines}) != 1:
        return False
    head = next(csv.reader([lines[0]]))
    return all(len(h) <= 40 and _HEAD_FIELD.fullmatch(h) for h in head) and len(set(head)) == len(head)


def _num(v: str) -> Any:
    if re.fullmatch(r"-?\d{1,18}", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+([eE][+-]?\d+)?", v):
        return float(v)
    return v


def _is_records(v: Any) -> bool:
    return (isinstance(v, list) and len(v) > 0
            and sum(isinstance(x, dict) for x in v) >= 0.8 * len(v))


def _is_keyed(v: Any) -> bool:
    """A dict used as a keyed collection: 5 or more entries, all objects ({"lodash": {...}, "react": {...}})."""
    return (isinstance(v, dict) and len(v) >= 5 and all(isinstance(x, dict) and x for x in v.values())
            and len({frozenset(x) for x in v.values()}) <= max(1, len(v) // 2))


def find_tables(value: Any, max_depth: int = 4) -> dict[str, list[dict]]:
    """Lists of records in a parsed value, by table name: a top-level list is `data`, a list under a key takes
    the key's name, looked for up to max_depth levels down (GraphQL wraps lists in data.repo.issues.nodes).
    A dict of 5 or more similar objects is a table too, with the keys in a `_key` column."""
    found: dict[str, list[dict]] = {}

    def add(name: str, rows: list) -> None:
        name = re.sub(r"\W", "_", name)[:40] or "data"
        if name[0].isdigit():
            name = "t_" + name
        base, n = name, 2
        while name.lower() in (k.lower() for k in found):
            name, n = f"{base}_{n}", n + 1
        found[name] = [r for r in rows if isinstance(r, dict)]

    def keyed(d: dict) -> list[dict]:
        return [{"_key": k, **v} for k, v in d.items()]

    def walk(v: Any, name: str, depth: int) -> None:
        if _is_records(v):
            add(name, v)
        elif _is_keyed(v):
            add(name, keyed(v))
        elif isinstance(v, dict) and depth < max_depth:
            for k, x in v.items():
                walk(x, str(k), depth + 1)

    walk(value, "data", 0)
    return found


def flatten(rec: dict, prefix: str = "", depth: int = 0, out: dict | None = None) -> dict:
    out = {} if out is None else out
    for k, v in rec.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict) and v and depth < MAX_DEPTH - 1:
            out[key] = v  # the whole object too, so `milestone IS NULL` stays true only where it is null
            flatten(v, key + ".", depth + 1, out)
        else:
            out[key] = v
    return out


def _cell(v: Any) -> Any:
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int) and not -2**63 <= v < 2**63:
        return str(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, sort_keys=True)
    return v


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _strict_quotes(conn: sqlite3.Connection) -> None:
    """Make a double-quoted name that matches no column an error. By default SQLite reads it as a string, so a
    mistyped "user.logn" = 'x' would quietly match nothing and a count would come back 0."""
    for opt in ("SQLITE_DBCONFIG_DQS_DML", "SQLITE_DBCONFIG_DQS_DDL"):
        if hasattr(sqlite3, opt) and hasattr(conn, "setconfig"):
            conn.setconfig(getattr(sqlite3, opt), False)


def build(found: dict[str, list[dict]]) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    for name, rows in found.items():
        flat = [flatten(r) for r in rows]
        cols: dict[str, None] = {}
        for r in flat:
            for k in r:
                if len(cols) < MAX_COLS:
                    cols.setdefault(k, None)
        names = list(cols) or ["value"]
        conn.execute(f"CREATE TABLE {_q(name)} ({', '.join(_q(c) for c in names)})")
        conn.executemany(f"INSERT INTO {_q(name)} VALUES ({', '.join('?' * len(names))})",
                         [[_cell(r.get(c)) for c in names] for r in flat])
    conn.commit()
    _strict_quotes(conn)
    return conn


def describe(conn: sqlite3.Connection, max_cols: int = 40) -> list[tuple[str, int, list[str]]]:
    out = []
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY rowid"):
        n = conn.execute(f"SELECT COUNT(*) FROM {_q(name)}").fetchone()[0]
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({_q(name)})")]
        cols = [c for c in cols if not any(o.startswith(c + ".") for o in cols)]  # objects shown by their fields
        out.append((name, n, cols[:max_cols] + ([f"... {len(cols) - max_cols} more"] if len(cols) > max_cols else [])))
    return out


_SAFE_NAME = re.compile(r"[A-Za-z_][\w.-]{0,39}")


def _shown(cols: list[str]) -> list[str]:
    """Column names safe to print outside the untrusted-data fence: short identifiers only. A key in the data
    could hold any text, including instructions, so the others are counted, not shown."""
    ok = [c for c in cols if _SAFE_NAME.fullmatch(c)]
    return ok + ([f"{len(cols) - len(ok)} other columns"] if len(ok) < len(cols) else [])


def _col_ref(c: str) -> str:
    return c if re.fullmatch(r"[A-Za-z_]\w*", c) else _q(c)


def _tables(ctx: ToolContext, path: str) -> tuple[dict[str, list[dict]], str]:
    p = ctx.resolve(path)
    if not p.is_file():
        raise ToolError(f"No file at {path}.", "Give the path a saved result named, relative to the workspace.")
    st = p.stat()
    key = (str(p), st.st_mtime_ns, st.st_size)
    cache = ctx.__dict__.setdefault("_json_sql", {})
    if key not in cache:
        found = find_tables(parse(p.read_text(errors="replace"), p.suffix.lower()))
        if not found:
            raise ToolError(f"{path} holds no list of records that could become a table.",
                            "sql_query reads JSON, JSONL or CSV holding lists of objects; read_file or grep it instead.")
        for k in [k for k in cache if k[0] == str(p)]:
            del cache[k]
        cache[key] = (found, ctx.rel(p))
    return cache[key]


def _schema_text(conn: sqlite3.Connection) -> str:
    return "; ".join(f"{n} ({rows} rows): {', '.join(_col_ref(c) for c in cols)}" for n, rows, cols in describe(conn))


def run(ctx: ToolContext, path: str, sql: str = "", max_rows: int = 50) -> str:
    found, rel = _tables(ctx, path)
    if sql.strip() and (not _READ_ONLY.match(sql) or ";" in sql.strip().rstrip(";")):
        raise ToolError("sql_query runs one read-only query (SELECT, WITH, VALUES or EXPLAIN).",
                        "Write a single SELECT.")
    conn = build(found)
    try:
        if not sql.strip():
            return f"Tables in {rel}: {_schema_text(conn)}"
        return _query(ctx, conn, sql, max_rows)
    finally:
        conn.close()


def _query(ctx: ToolContext, conn: sqlite3.Connection, sql: str, max_rows: int) -> str:
    limit = float(ctx.config.extra.get("json_sql.timeout_s", 5)) if ctx.config is not None else 5.0
    deadline = time.monotonic() + limit
    conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
    try:
        cur = conn.execute(sql)
        got = cur.fetchmany(max_rows + 1)
    except sqlite3.OperationalError as e:
        if "interrupted" in str(e):
            raise ToolError(f"The query ran longer than {limit:g} s and was stopped.", "Add a WHERE or LIMIT.")
        raise ToolError(f"SQL error: {e}.", f"Tables: {_schema_text(conn)}. Quote dotted columns: \"user.login\".")
    except sqlite3.Error as e:
        raise ToolError(f"SQL error: {e}.", f"Tables: {_schema_text(conn)}.")
    finally:
        conn.set_progress_handler(None, 0)
    cols = [d[0] for d in cur.description or []]
    more = len(got) > max_rows
    rows = [dict(zip(cols, r)) for r in got[:max_rows]]
    if ctx.agent is not None:
        ctx.agent.stats["json_sql_queries"] = ctx.agent.stats.get("json_sql_queries", 0) + 1
    if not rows:
        return "(no rows)"
    if len(rows) == 1 and len(cols) == 1:
        return f"{cols[0]} = {json.dumps(rows[0][cols[0]], ensure_ascii=False)}"
    body = tables.table("", rows) or "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    return body + (f"\n[first {max_rows} rows shown; add LIMIT/OFFSET or narrow the query for the rest]" if more else "")


def make_tool() -> Tool:
    def fn(ctx: ToolContext, args: dict) -> str:
        return run(ctx, args["path"], args.get("sql", ""), int(args.get("max_rows", 50)))

    tool = Tool(ToolSchema(
        "sql_query",
        "Run one read-only SQLite query over a JSON, JSONL or CSV file, such as a saved tool result. Each list of "
        "records is a table (top-level list: data); nested fields are dotted columns, quoted: \"user.login\" "
        "(the object itself is a JSON column too: user). "
        "Leave sql out to list tables and columns.",
        {"type": "object", "properties": {"path": {"type": "string"}, "sql": {"type": "string"},
                                          "max_rows": {"type": "integer", "minimum": 1, "maximum": 500}},
         "required": ["path"]},
        examples=[{"path": ".harness/spill/bash_3.txt", "sql": "SELECT state, COUNT(*) FROM data GROUP BY state"}]),
        fn, read_only=True, deferred=True)
    tool.external = True  # type: ignore[attr-defined]  # rows come from saved tool output: result_shaping fences them
    return tool


def offer(ctx: ToolContext, out: str, min_rows: int = 10) -> str | None:
    """The line to add to a result whose saved full output loads into tables, or None."""
    m = _SPILL.search(out)
    if not m:
        return None
    try:
        found, rel = _tables(ctx, m.group(1))
    except (ToolError, OSError, PermissionError):
        return None
    conn = build(found)
    try:
        desc = [(t, rows, _shown(cs)) for t, rows, cs in describe(conn, max_cols=8)
                if rows >= min_rows and _SAFE_NAME.fullmatch(t)]
        if not desc:
            return None
        name, n, cols = desc[0]
        group = None  # the example groups by the shown column with the fewest distinct values (2 or more)
        best = n
        for c in cols:
            if not _SAFE_NAME.fullmatch(c):
                continue
            k = conn.execute(f"SELECT COUNT(DISTINCT {_q(c)}) FROM {_q(name)}").fetchone()[0]
            if 2 <= k < best and k <= max(2, n // 2):
                group, best = c, k
    finally:
        conn.close()
    if "[harness] Only " in out:  # the model picked fields (result_fields): name the tables, not every column
        where = "; ".join(f"{t} ({rows} rows)" for t, rows, _ in desc[:3])
    else:
        where = "; ".join(f"{t} ({rows} rows: {', '.join(c if ' ' in c else _col_ref(c) for c in cs)})"
                          for t, rows, cs in desc[:3])
    example = (f"SELECT {_col_ref(group)}, COUNT(*) FROM {name} GROUP BY 1" if group
               else f"SELECT COUNT(*) FROM {name}")
    return (f"[harness] The saved output is table data: {where}. For counts, filters, sums or joins, use "
            f"sql_query(path=\"{rel}\", sql='{example}') rather than reading it in pages.]")


@register(FLAG)
class JsonSql(Middleware):
    def tools(self, agent) -> list:
        self.tool = make_tool()
        return [self.tool]

    def after_tool(self, agent, call, out, is_error):
        if is_error or call.name == "sql_query" or not isinstance(out, str):
            return None
        line = offer(agent.ctx, out, int(agent.config.extra.get("json_sql.min_rows", 10)))
        if line is None:
            return None
        if self.tool.deferred:
            self.tool.deferred = False  # shown from the next request on
        agent.stats["json_sql_offers"] = agent.stats.get("json_sql_offers", 0) + 1
        return out + "\n" + line
