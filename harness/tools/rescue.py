"""Tool calls written as text: rescue them, or ask for a proper call (tools round 42).

Models sometimes write a tool call into their reply text instead of using the tool-calling interface:
`<tool_call>{"name": ...}</tool_call>` (Hermes/Qwen chat templates), `<function=name>{...}</function>`
(Llama 3.1), a fenced ```json block, a bare JSON object, or `read_file(path="a.py")`. The harness treats a
reply with no tool calls as a claim that the work is done, so the call never runs; the verifier then says
"not finished", and the model, which believes it acted, is now confused. Forge (CAIS 2026 demo, in the
ideas log) reports rescue parsing plus corrective retries took an 8B model from single digits to 84% and
Sonnet 4.6 from 85% to 98% on its tasks.

With the flag on, a reply that has text but no tool calls is checked:
- Rescue: a snippet in one of the formats above that names a registered tool, with an arguments object,
  becomes a real ToolCall (ids `rescued_<n>`). It then goes through the normal before_tool chain, so
  policy, taint guard, strict arguments and the effect ledger all still apply. At most 4 per reply.
- A snippet copied word for word from a recent tool result is never run: a quoted example in a README is
  not the model's own call. It is counted and reported instead.
- Nudge: when a reply has a tool-call marker for a registered tool but nothing could be parsed (broken
  JSON, unknown argument shape), the completion claim is refused through on_finish with the tool's name,
  its required arguments and the correct way to call it. Up to 3 times per run
  (cfg.extra["tool_call_rescue.max_nudges"]).
- cfg.extra["tool_call_rescue.mode"] = "nudge" never runs a rescued call: the model is told the exact
  call it wrote and asked to resend it properly.
- A short note after the first rescue in a run tells the model its call was run and to use the interface.

Prose that only mentions a tool ("I used read_file to check") matches nothing: a snippet needs structure
(a tag, a JSON object with the tool's name, or a whole line that is a call).

Stats: tool_calls_rescued, tool_call_rescue_<format>, tool_call_rescue_quoted_skipped,
tool_call_format_nudges.
"""
from __future__ import annotations

import ast
import json
import re
from dataclasses import replace
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolCall

FLAG = register_flag("tool_call_rescue", "Rescue tool calls a model wrote as text (<tool_call> tags, <function=...>, "
                     "fenced or bare JSON, name(arg=...) lines) into real calls that pass the normal checks; skip "
                     "snippets copied from tool results; refuse a done-claim that holds a broken call", area="tools")

MAX_CALLS = 4
NAME_KEYS = ("name", "tool", "tool_name", "function", "recipient_name")
ARG_KEYS = ("arguments", "parameters", "args", "input", "params")
_TAG = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)
_FN = re.compile(r"<function=([A-Za-z_][\w.\-]*)>\s*(.*?)\s*</function>", re.S)
_FENCE = re.compile(r"```([\w\-]*)[ \t]*\n(.*?)```", re.S)
_LINE_CALL = re.compile(r"^\s*([A-Za-z_][\w.]*)\((.*)\)\s*;?\s*$")
_QUOTED_LOOKBACK = 8


def _strip_ns(name: str, names: set[str]) -> str | None:
    if name in names:
        return name
    for pre in ("functions.", "tools.", "default_api.", "mcp."):
        if name.startswith(pre) and name[len(pre):] in names:
            return name[len(pre):]
    return None


def _from_obj(obj: Any, names: set[str]) -> list[tuple[str, dict]]:
    """(tool, args) pairs from a decoded JSON value, or [] if it is not a call to a known tool."""
    if isinstance(obj, list):
        out = []
        for o in obj[:MAX_CALLS]:
            out.extend(_from_obj(o, names))
        return out
    if not isinstance(obj, dict):
        return []
    if obj.get("type") == "function" and isinstance(obj.get("function"), dict):
        obj = obj["function"]
    name = next((obj[k] for k in NAME_KEYS if isinstance(obj.get(k), str)), None)
    if name is None and isinstance(obj.get("function"), dict):
        return _from_obj(obj["function"], names)
    if name is None:
        return []
    tool = _strip_ns(name, names)
    if tool is None:
        return []
    args: Any = next((obj[k] for k in ARG_KEYS if k in obj), {})
    if isinstance(args, str):
        try:
            args = json.loads(args) if args.strip() else {}
        except ValueError:
            return []
    if not isinstance(args, dict):
        return []
    return [(tool, args)]


def _py_call(line: str, names: set[str]) -> tuple[str, dict] | None:
    m = _LINE_CALL.match(line)
    if not m or _strip_ns(m.group(1), names) is None:
        return None
    try:
        node = ast.parse(line.strip().rstrip(";"), mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Call) or node.args:
        return None
    try:
        args = {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords if kw.arg}
    except (ValueError, SyntaxError):
        return None
    if len(args) != len(node.keywords):
        return None
    return _strip_ns(m.group(1), names), args  # type: ignore[return-value]


def _json_objects(text: str) -> list[tuple[str, Any]]:
    """(snippet, value) for each top-level JSON object or array that decodes, scanning left to right."""
    dec, out, i = json.JSONDecoder(), [], 0
    while i < len(text) and len(out) < 16:
        j = min((p for p in (text.find("{", i), text.find("[", i)) if p >= 0), default=-1)
        if j < 0:
            break
        try:
            val, end = dec.raw_decode(text, j)
        except ValueError:
            i = j + 1
            continue
        out.append((text[j:end], val))
        i = end
    return out


def extract(text: str, names: set[str]) -> list[dict]:
    """Calls written in `text`: [{"tool", "args", "format", "snippet"}], in order, deduplicated."""
    found: list[dict] = []
    taken: list[tuple[int, int]] = []

    def push(tool: str, args: dict, fmt: str, snippet: str) -> None:
        if not any(f["tool"] == tool and f["args"] == args for f in found):
            found.append({"tool": tool, "args": args, "format": fmt, "snippet": snippet})

    def add(tool: str, args: dict, fmt: str, snippet: str, span: tuple[int, int]) -> None:
        if any(a <= span[0] < b for a, b in taken if (a, b) != span):
            return
        if span not in taken:
            taken.append(span)
        push(tool, args, fmt, snippet)

    for m in _TAG.finditer(text):
        for snip, val in _json_objects(m.group(1)):
            for tool, args in _from_obj(val, names):
                add(tool, args, "tool_call_tag", snip, m.span())
    for m in _FN.finditer(text):
        tool = _strip_ns(m.group(1), names)
        if tool is None:
            continue
        body = m.group(2).strip() or "{}"
        try:
            args = json.loads(body)
        except ValueError:
            continue
        if isinstance(args, dict):
            add(tool, args, "function_tag", m.group(0), m.span())
    for m in _FENCE.finditer(text):
        body = m.group(2)
        before = len(found)
        for snip, val in _json_objects(body):
            for tool, args in _from_obj(val, names):
                add(tool, args, "fenced_json", snip, m.span())
        if len(found) == before and not any(a <= m.start() < b for a, b in taken):
            for line in body.splitlines():
                pc = _py_call(line, names)
                if pc:
                    push(pc[0], pc[1], "python_call", line.strip())
            if len(found) > before:
                taken.append(m.span())
    pos = 0
    for snip, val in _json_objects(text):
        start = text.find(snip, pos)
        pos = start + len(snip)
        for tool, args in _from_obj(val, names):
            add(tool, args, "bare_json", snip, (start, pos))
    for m in re.finditer(r"^.*$", text, re.M):
        if any(a <= m.start() < b for a, b in taken):
            continue
        pc = _py_call(m.group(0), names)
        if pc:
            add(pc[0], pc[1], "python_call", m.group(0).strip(), m.span())
    return found[:MAX_CALLS]


def looks_like_attempt(text: str, names: set[str]) -> str | None:
    """The tool a reply seems to try to call, when it has a call marker but nothing parsed."""
    for m in _FN.finditer(text):
        if _strip_ns(m.group(1), names):
            return _strip_ns(m.group(1), names)
    for m in re.finditer(r'"(?:name|tool|tool_name|function)"\s*:\s*"([A-Za-z_][\w.\-]*)"', text):
        t = _strip_ns(m.group(1), names)
        if t:
            return t
    for m in re.finditer(r"^\s*([A-Za-z_][\w.]*)\(", text, re.M):
        t = _strip_ns(m.group(1), names)
        if t:
            return t
    if "<tool_call>" in text:
        return ""
    return None


@register(FLAG)
class ToolCallRescue(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.n = 0
        self.nudges = 0
        self.pending: str | None = None
        self.noted = False
        self.notes: list[str] = []

    def _x(self, key: str, default):
        return self.agent.config.extra.get(f"tool_call_rescue.{key}", default)

    def _count(self, agent, key: str, n: int = 1) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + n

    def _names(self, agent) -> set[str]:
        return {t.schema.name for t in agent.registry.all()}

    def _recent_tool_text(self, agent) -> str:
        msgs = [m for m in agent.messages if m.role == "tool"][-_QUOTED_LOOKBACK:]
        return "\n".join(str(m.content) for m in msgs)

    def _usage(self, agent, tool: str) -> str:
        t = agent.registry.get(tool)
        req = (getattr(t, "schema", None) and (t.schema.parameters or {}).get("required")) or []
        return f"{tool}" + (f" (required arguments: {', '.join(req)})" if req else "")

    def after_model(self, agent, resp):
        self.pending = None
        if resp.tool_calls or not (resp.text or "").strip():
            return None
        names = self._names(agent)
        calls = extract(resp.text, names)
        if calls:
            recent = self._recent_tool_text(agent)
            fresh = []
            for c in calls:
                if len(c["snippet"]) >= 12 and c["snippet"] in recent:
                    self._count(agent, "tool_call_rescue_quoted_skipped")
                    continue
                fresh.append(c)
            if not fresh:
                return None
            if self._x("mode", "rescue") == "nudge":
                c = fresh[0]
                self.pending = (f"Your last reply wrote a call to {c['tool']} as text, so it did not run and the "
                                f"task is not done. Send it again as a real tool call: {c['tool']} with arguments "
                                f"{json.dumps(c['args'], ensure_ascii=False)[:500]}.")
                return None
            out = []
            for c in fresh:
                self.n += 1
                out.append(ToolCall(f"rescued_{self.n}", c["tool"], c["args"], raw_args=json.dumps(c["args"])))
                self._count(agent, "tool_calls_rescued")
                self._count(agent, f"tool_call_rescue_{c['format']}")
            if not self.noted:
                self.noted = True
                self.notes.append("[harness] Your last reply wrote a tool call as text. It was run this time; "
                                  "send tool calls through the tool-calling interface, not in the reply text.")
            return replace(resp, tool_calls=out, stop_reason="tool_use")
        tool = looks_like_attempt(resp.text, names)
        if tool is not None:
            what = self._usage(agent, tool) if tool else "the tool"
            self.pending = (f"Your last reply looks like a call to {what} written as text, but it could not be "
                            "read, so nothing ran and the task is not done. Make the call through the "
                            "tool-calling interface with a JSON object of arguments.")
        return None

    def on_finish(self, agent, summary):
        if self.pending is None:
            return None
        msg, self.pending = self.pending, None
        if self.nudges >= int(self._x("max_nudges", 3)):
            return None
        self.nudges += 1
        self._count(agent, "tool_call_format_nudges")
        return False, msg

    def tail_notes(self, agent) -> list[str]:
        out, self.notes = self.notes, []
        return out

    def state(self) -> dict[str, Any]:
        return {"n": self.n, "nudges": self.nudges, "noted": self.noted}

    def load_state(self, data: dict[str, Any]) -> None:
        self.n = int(data.get("n", 0) or 0)
        self.nudges = int(data.get("nudges", 0) or 0)
        self.noted = bool(data.get("noted", False))
