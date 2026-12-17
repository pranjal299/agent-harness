"""How densely read_file numbers the lines it shows, as a per-model setting (`read_line_numbers`).

read_file shows a window as "  12| code" on every line. The prefix costs characters on every line read, and
whether it pays for itself depends on the model: Factory measured numbering every line at -22% cost for Opus on
one task but +8% for GLM and +32% for Kimi, and keeps it opt-in per model; Cursor A/B-tested numbering every
tenth line and saw -1.6% cache-read tokens with no quality loss (ideas log, Dec 17).

`cfg.extra["read_line_numbers"]` picks the density:
  "every"  every line numbered (the default; what read_file did before)
  "tenth"  the first line of the window and every line whose number ends in 0; other lines carry no prefix
  "none"   no prefixes; the header still gives the window's first and last line numbers
or a dict from model-name glob to one of those, e.g. {"claude-*": "every", "glm-*": "none", "*": "tenth"}.
`read_line_numbers.mode` takes a single mode too, so an eval config can say "full|read_line_numbers.mode=tenth".
The glob is matched against the model's `name`. With nothing configured read_file is unchanged.

Sparse numbering leaves the model a new way to get an edit wrong: it copies a block where some lines carry
"20| " and the rest do not, and edit_strip_line_numbers (which needs every line prefixed) leaves it alone.
So under this flag, when old_string is not in the file verbatim, some but not all of its lines carry a
prefix, and the prefix-stripped text occurs in the file exactly once, edit_file gets the stripped text
(and new_string loses the same prefixes). Anything less certain is left for edit_file to report.
Bench: harness/tools/bench/line_numbers.py.
"""
from __future__ import annotations

import fnmatch
import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("read_line_numbers", "Per-model line-number density in read_file (every line, every tenth "
                     "line, or none) from cfg.extra['read_line_numbers'], with edit leniency for blocks copied "
                     "from sparsely numbered reads; unchanged when not configured", area="tools")

MODES = ("every", "tenth", "none")
_PREFIX = re.compile(r"^[ \t]*\d+\| ?")


def mode_for(config: Any, model_name: str | None) -> str:
    """The density for this model: "every" when the flag is off or nothing matches."""
    if config is None or not config.on(FLAG):
        return "every"
    extra = getattr(config, "extra", None) or {}
    spec = extra.get("read_line_numbers", extra.get("read_line_numbers.mode"))
    if spec is None:
        return "every"
    if isinstance(spec, str):
        if spec not in MODES:
            raise ValueError(f"read_line_numbers must be one of {MODES}, not {spec!r}")
        return spec
    if not isinstance(spec, dict):
        raise ValueError("read_line_numbers must be a mode or a dict from model glob to mode")
    name = model_name or ""
    # most specific glob first: the longest pattern that matches, "*" last
    for pat in sorted(spec, key=lambda p: (p == "*", -len(p))):
        if fnmatch.fnmatchcase(name, pat):
            mode = spec[pat]
            if mode not in MODES:
                raise ValueError(f"read_line_numbers[{pat!r}] must be one of {MODES}, not {mode!r}")
            return mode
    return "every"


def model_name(ctx: Any) -> str | None:
    agent = getattr(ctx, "agent", None)
    model = getattr(agent, "model", None)
    return getattr(model, "name", None)


def format_lines(chunk: list[str], offset: int, mode: str) -> tuple[str, str]:
    """(body, note for the header) for lines numbered from `offset`."""
    width = len(str(offset + len(chunk)))
    if mode == "every":
        return "\n".join(f"{str(i).rjust(width)}| {ln}" for i, ln in enumerate(chunk, start=offset)), ""
    if mode == "none":
        return "\n".join(chunk), "; no line numbers shown"
    out = []
    for i, ln in enumerate(chunk, start=offset):
        out.append(f"{str(i).rjust(width)}| {ln}" if (i == offset or i % 10 == 0) else ln)
    return "\n".join(out), "; only every 10th line is numbered (the prefix is not part of the file)"


def _some_prefixed(text: str) -> bool:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    hits = sum(1 for ln in lines if _PREFIX.match(ln))
    return 0 < hits < len(lines)


def _strip(text: str) -> str:
    return "\n".join(_PREFIX.sub("", ln, count=1) for ln in text.split("\n"))


@register(FLAG)
class SparsePrefixStrip(Middleware):
    def before_tool(self, agent, call):
        if call.name != "edit_file" or not isinstance(call.args, dict):
            return None
        if mode_for(agent.config, getattr(agent.model, "name", None)) == "every":
            return None
        old = call.args.get("old_string")
        if not isinstance(old, str) or not _some_prefixed(old):
            return None
        try:
            text = agent.ctx.resolve(str(call.args.get("path", ""))).read_text()
        except Exception:  # noqa: BLE001  let edit_file report the missing file itself
            return None
        if old in text:
            return None
        stripped = _strip(old)
        if text.count(stripped) != 1:
            return None
        args = dict(call.args)
        args["old_string"] = stripped
        new = args.get("new_string")
        if isinstance(new, str) and any(_PREFIX.match(ln) for ln in new.splitlines()):
            args["new_string"] = _strip(new)
        agent.stats["edit_sparse_prefix_strips"] = agent.stats.get("edit_sparse_prefix_strips", 0) + 1
        call.args = args
        call.raw_args = None
        return call
