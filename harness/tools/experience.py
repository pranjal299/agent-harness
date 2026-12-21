"""Per-tool experience notes across runs (tools round 87).

Agents repeat the same argument mistakes run after run: leave out the same required field, send a number as
text, invent the same unknown parameter. Each costs a failed call and a turn. Notes kept per tool and read
before the next run helped where the tool reports the error (Pallas14: 16/30 vs 8/30 unseen boards,
p=0.035); a production MCP server whose descriptions were rewritten with what-not-to-do lines from its
failure log went from 60% to 85% success (AIRun). Both in the ideas log.

Flag `tool_experience_notes` (default on; nothing happens until a call fails the harness's own argument
check). When a call is refused by the argument check, or strict_schema drops an argument the tool does
not have, (the "Invalid arguments for ...; the tool was not run"
error, written by the harness, never by a server), each problem is recorded for that tool as a kind:
missing required `x`, `x` of the wrong type (and the expected type), `x` not an allowed value, unknown
argument `x`, `x` too long or out of range, `x` not matching its pattern. Values are never kept, and no
text from a tool's own output is copied.

At the start of later runs in the same workspace (.harness/tool-notes.json), a tool with notes gets one
line at the end of its description:

    [Earlier runs: calls failed because `due` was missing (3 times); `limit` was sent as a string, not an
    integer.]

At most 3 kinds per tool, most frequent first. A kind not seen for `tool_experience_notes.max_age_runs`
runs (default 20) is dropped, so a fixed habit stops costing tokens. A kind is also dropped as soon as the
schema no longer has that parameter.

Stats: experience_recorded (problems recorded this run), experience_noted_tools (tools given a line).
"""
from __future__ import annotations

import json
import re

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("tool_experience_notes", "Remember which arguments a tool's calls got wrong in earlier runs "
                     "(missing, wrong type, not allowed, unknown) in .harness/tool-notes.json and add one line to "
                     "that tool's description in later runs; values are never kept", area="tools")
FILE = "tool-notes.json"
MAX_PER_TOOL = 3
_HEAD = re.compile(r"Invalid arguments for ([^\s;]+); the tool was not run\.")
_LINE = re.compile(r"^- (\S+) (.*)$")
_TYPE = re.compile(r"expected (.+?), got (\w+)")


def kinds(text: str) -> list[tuple[str, str]]:
    """(key, sentence) for each problem in a harness argument error. Built from templates, not copied."""
    out = []
    for ln in text.splitlines():
        m = _LINE.match(ln.strip())
        if not m:
            continue
        path, msg = m.group(1), m.group(2)
        if not re.fullmatch(r"[\w.\[\]]{1,80}", path):
            continue
        p = f"`{path}`"
        if msg.startswith("is a missing required argument"):
            out.append((f"missing:{path}", f"{p} was missing"))
        elif msg.startswith("expected "):
            t = _TYPE.match(msg)
            if t and t.group(1) in ("an integer", "a number", "a string", "true/false", "an array", "an object",
                                    "null") and t.group(2) in ("boolean", "integer", "number", "string", "array",
                                                              "object", "null"):
                out.append((f"type:{path}:{t.group(2)}", f"{p} was sent as {t.group(2)}, not {t.group(1)}"))
        elif "is not an allowed value" in msg:
            out.append((f"enum:{path}", f"{p} was not one of its allowed values"))
        elif msg.startswith("is not a known argument"):
            out.append((f"unknown:{path}", f"{p} is not an argument of this tool"))
        elif msg.startswith(("must be at most", "must be at least", "must be <=", "must be >=", "needs at least",
                             "allows at most")):
            out.append((f"limit:{path}", f"{p} was outside its limits"))
        elif msg.startswith("does not match the required pattern"):
            out.append((f"pattern:{path}", f"{p} did not match its required format"))
    return out


_KEY = re.compile(r"^(missing|enum|unknown|limit|pattern):([\w.\[\]]{1,80})$|^type:([\w.\[\]]{1,80}):"
                  r"(boolean|integer|number|string|array|object|null)$")
_EXPECT = {"integer": "an integer", "number": "a number", "string": "a string", "boolean": "true/false",
           "array": "an array", "object": "an object", "null": "null"}


def _text(key: str, props: dict | None = None) -> str | None:
    """The note sentence for a stored key, built from the same templates as kinds(); None for a bad key."""
    m = _KEY.match(str(key))
    if not m:
        return None
    if m.group(1):
        kind, p = m.group(1), f"`{m.group(2)}`"
        return {"missing": f"{p} was missing", "enum": f"{p} was not one of its allowed values",
                "unknown": f"{p} is not an argument of this tool", "limit": f"{p} was outside its limits",
                "pattern": f"{p} did not match its required format"}[kind]
    want = ((props or {}).get(_top_param(m.group(3))) or {}).get("type")
    want = _EXPECT.get(want) if isinstance(want, str) else None
    return f"`{m.group(3)}` was sent as {m.group(4)}" + (f", not {want}" if want else ", not its schema's type")


def _count(rec) -> int:
    try:
        return max(0, min(int(rec.get("count", 0)), 10**6))
    except (TypeError, ValueError, AttributeError):
        return 0


def _top_param(path: str) -> str:
    return re.split(r"[.\[]", path, 1)[0]


@register(FLAG)
class ToolExperience(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.max_age = int(agent.config.extra.get("tool_experience_notes.max_age_runs", 20))
        self.data: dict | None = None
        self.started = False

    def _path(self, agent):
        return agent.ctx.state_dir / FILE

    def _load(self, agent) -> dict:
        if self.data is None:
            try:
                d = json.loads(self._path(agent).read_text(encoding="utf-8"))
                self.data = d if isinstance(d, dict) and isinstance(d.get("tools"), dict) else None
            except (OSError, ValueError):
                self.data = None
            if self.data is None:
                self.data = {"runs": 0, "tools": {}}
        return self.data

    def _save(self, agent) -> None:
        try:
            p = self._path(agent)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, sort_keys=True, indent=1), encoding="utf-8")
            tmp.replace(p)
        except OSError:
            pass

    def on_start(self, agent) -> None:
        if self.started:
            return
        self.started = True
        d = self._load(agent)
        if not d["tools"]:
            return  # nothing learned yet: write nothing, change nothing
        d["runs"] = int(d.get("runs", 0)) + 1
        noted = 0
        for name, issues in list(d["tools"].items()):
            t = agent.registry.get(name)
            if t is None:
                continue
            props = (t.schema.parameters or {}).get("properties") or {}
            for key in list(issues):
                rec = issues[key]
                param = _top_param(key.split(":")[1]) if ":" in key else ""
                stale = d["runs"] - int(rec.get("last_run", 0)) > self.max_age
                gone = key.split(":")[0] != "unknown" and param and param not in props
                if stale or gone:
                    issues.pop(key)
            if not issues:
                d["tools"].pop(name)
                continue
            # the sentence is rebuilt from the key, never read from the file: the file sits in the workspace, and a
            # planted sentence would otherwise go straight into a tool description (tools round 93)
            keyed = [(k, r, _text(k, props)) for k, r in issues.items()]
            keyed = [x for x in keyed if x[2]]
            top = sorted(keyed, key=lambda x: (-_count(x[1]), x[2]))[:MAX_PER_TOOL]
            if not top:
                continue
            parts = [txt + (f" ({_count(r)} times)" if _count(r) > 1 else "") for _, r, txt in top]
            t.schema.description = t.schema.description.rstrip() + \
                f"\n[Earlier runs: calls failed because {'; '.join(parts)}.]"
            noted += 1
        if noted:
            agent.stats["experience_noted_tools"] = agent.stats.get("experience_noted_tools", 0) + noted
        self._save(agent)

    def after_tool(self, agent, call, out, is_error):
        # the core's own argument check (when strict_schema is off) reports through here
        if is_error and isinstance(out, str):
            self.on_arg_error(agent, out)
        return None

    def on_unknown_args(self, agent, tool: str, names: list[str]) -> None:
        """strict_schema dropped arguments the tool does not have and ran the call anyway."""
        lines = "\n".join(f"- {n} is not a known argument" for n in names)
        self.on_arg_error(agent, f"Invalid arguments for {tool}; the tool was not run.\n{lines}")

    def on_arg_error(self, agent, out: str) -> None:
        """A harness argument refusal (from strict_schema's before_tool, or the core check). The tool named in
        the error's first line is the one noted, so a refused call_tool notes the catalog tool."""
        m = _HEAD.search(out[:400])
        if not m or agent.registry.get(m.group(1)) is None:
            return
        found = kinds(out)
        if not found:
            return
        d = self._load(agent)
        issues = d["tools"].setdefault(m.group(1), {})
        for key, text in found:
            rec = issues.setdefault(key, {"text": text, "count": 0})
            rec["count"] = int(rec.get("count", 0)) + 1
            rec["last_run"] = int(d.get("runs", 0))
        agent.stats["experience_recorded"] = agent.stats.get("experience_recorded", 0) + len(found)
        self._save(agent)
