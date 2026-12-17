"""edit_file leniency for line-number prefixes copied from read_file.

read_file shows lines as "  12| code". Models often paste those prefixes into edit_file's
old_string. When old_string is not in the file verbatim and every non-blank line carries such
a prefix, strip it (and from new_string when every non-blank line there carries one too), then
let edit_file run as usual, so exact-once matching and fuzzy_edit still apply. Measured by
harness/tools/bench/edit_fuzz.py.
"""
from __future__ import annotations

import re

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("edit_strip_line_numbers", "Strip read_file line-number prefixes (\"12| \") that the model "
                     "copied into edit_file's old_string/new_string when old_string is not found verbatim",
                     area="tools")

_PREFIX = re.compile(r"^[ \t]*\d+\| ?")


def all_prefixed(text: str) -> bool:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return bool(lines) and all(_PREFIX.match(ln) for ln in lines)


def strip_prefixes(text: str) -> str:
    return "\n".join(_PREFIX.sub("", ln, count=1) for ln in text.split("\n"))


@register(FLAG)
class StripLineNumbers(Middleware):
    def before_tool(self, agent, call):
        if call.name != "edit_file" or not isinstance(call.args, dict):
            return None
        old = call.args.get("old_string")
        if not isinstance(old, str) or not all_prefixed(old):
            return None
        try:
            text = agent.ctx.resolve(str(call.args.get("path", ""))).read_text()
        except Exception:  # noqa: BLE001  let edit_file report the missing file itself
            return None
        if old in text:
            return None  # the prefixes are really in the file
        args = dict(call.args)
        args["old_string"] = strip_prefixes(old)
        new = args.get("new_string")
        if isinstance(new, str) and all_prefixed(new):
            args["new_string"] = strip_prefixes(new)
        agent.stats["edit_prefix_strips"] = agent.stats.get("edit_prefix_strips", 0) + 1
        call.args = args
        call.raw_args = None
        return call
