"""A list sent where the tool wants a string, or a comma string where it wants a list, is read the way it was meant
or sent back, never wrapped wrong (flag list_shape_repair, tools round 124).

Argument coercion (strict_schema) turns a plain string sent for an array into a one-item list: "a" becomes ["a"].
For "billing, urgent, vip" that gives ["billing, urgent, vip"], one tag that the service stores, and nobody is told.
The reverse slip, ["a@x.com", "b@x.com"] for a parameter described as "comma-separated emails", is refused and costs
a turn. Databricks (AI Engineer Sydney, Dec 2026, ideas log) traced about $100k a year of model spend to one tool that
split a comma line and was given the wrong input type, and advised tools that accept both shapes.

With the flag on, inside strict_schema's coercion:
- array wanted, a string with commas, semicolons or line breaks sent: split it when every part is plainly one
  item, i.e. the items have an enum and every part is in it, the items are integers or numbers and every part parses,
  or the items have a pattern or a format (email, uri, date, date-time, uuid, ipv4) and every part matches. A string
  that is itself an allowed item stays one item. A comma string is also split when the parameter's own description
  says its values are comma-separated. Otherwise the call is refused with a hint to send a JSON array,
  in place of the silent one-item list. A string with no separator is still wrapped as before.
- string wanted, a list of strings or numbers sent: joined when the parameter's description says how the values are
  separated (comma, space, semicolon, newline, pipe), with that separator. Otherwise it is refused as before.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from uuid import UUID

from ..config import register_flag

FLAG = register_flag("list_shape_repair", "Split a comma string sent for a list only when every part is plainly one "
                     "item (enum, number, pattern, format) and otherwise ask for a JSON array instead of wrapping it "
                     "as one item; join a list sent for a string when the description names the separator",
                     area="tools")

_SEPS = [(re.compile(r"comma|,[ -]?separated|csv", re.I), ","), (re.compile(r"semicolon", re.I), ";"),
         (re.compile(r"pipe[- ]?(?:separated|delimited)|separated by \|", re.I), "|"),
         (re.compile(r"new ?line|one per line|line[- ]separated", re.I), "\n"),
         (re.compile(r"space[- ]?(?:separated|delimited)|separated by (?:a )?spaces?|whitespace[- ]separated", re.I),
          " ")]
_EMAIL = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")
_IPV4 = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")


def _fmt_ok(s: str, fmt: str) -> bool:
    try:
        if fmt == "email":
            return bool(_EMAIL.match(s))
        if fmt in ("uri", "url"):
            return bool(re.match(r"^[a-z][a-z0-9+.-]*://\S+$", s, re.I))
        if fmt == "date":
            date.fromisoformat(s)
            return True
        if fmt == "date-time":
            datetime.fromisoformat(s.replace("Z", "+00:00"))
            return True
        if fmt == "uuid":
            UUID(s)
            return True
        if fmt == "ipv4":
            m = _IPV4.match(s)
            return bool(m) and all(int(x) <= 255 for x in m.groups())
    except ValueError:
        return False
    return False


def split_list(value: str, schema: dict) -> tuple[str, object]:
    """For a string sent where an array is wanted: ("split", list), ("wrap", [value]) or ("ask", hint)."""
    items = schema.get("items") if isinstance(schema.get("items"), dict) else {}
    s = value.strip()
    if "enum" in items and s in items["enum"]:
        return "wrap", [value]
    if "\n" in s:
        parts = [p.strip() for p in s.splitlines()]
    elif ";" in s and "," not in s:
        parts = [p.strip() for p in s.split(";")]
    elif "," in s:
        parts = [p.strip() for p in s.split(",")]
    else:
        return "wrap", [value]
    parts = [p for p in parts if p]
    if not parts:
        return "wrap", [value]
    it = items.get("type")
    if "enum" in items:
        if all(p in items["enum"] for p in parts):
            return "split", parts
    elif it in ("integer", "number"):
        try:
            nums = [int(p) if re.fullmatch(r"[-+]?\d+", p) else float(p) for p in parts]
            if it == "integer" and not all(isinstance(n, int) for n in nums):
                raise ValueError
            return "split", nums
        except ValueError:
            pass
    elif "pattern" in items and all(re.search(items["pattern"], p) for p in parts):
        return "split", parts
    elif isinstance(items.get("format"), str) and all(_fmt_ok(p, items["format"]) for p in parts):
        return "split", parts
    elif _SEPS[0][0].search(str(schema.get("description", "")) + " " + str(items.get("description", ""))) \
            and "," in s and "\n" not in s:
        return "split", parts  # the parameter itself says the values may come comma-separated
    return "ask", ('send a JSON array with one item per entry, e.g. ["' + '", "'.join(parts[:3]) + '"], or ["'
                   + s.replace('"', "'")[:60] + '"] if it is one item')


def join_list(value: list, schema: dict) -> tuple[bool, str]:
    """For a list sent where a string is wanted: (True, joined) when the description names the separator."""
    if not value or not all(isinstance(v, (str, int, float)) and not isinstance(v, bool) for v in value):
        return False, ""
    desc = str(schema.get("description", ""))
    for pat, sep in _SEPS:
        if pat.search(desc):
            return True, sep.join(str(v) for v in value)
    return False, ""
