"""Harness-level tools: todo, notes, finish, tool search, skills, sub-agents, code mode."""
from __future__ import annotations

import json
import re
from typing import Any

from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

STATUSES = ("pending", "in_progress", "done")


def render_todos(todos: list[dict[str, str]]) -> str:
    mark = {"pending": "[ ]", "in_progress": "[~]", "done": "[x]"}
    return "\n".join(f"{mark.get(t['status'], '[ ]')} {t['content']}" for t in todos)


def todo_write(ctx: ToolContext, args: dict[str, Any]) -> str:
    items = args.get("items")
    if not isinstance(items, list) or not items:
        raise ToolError("items must be a non-empty list of {content, status}.",
                        'Example: {"items": [{"content": "fix parser", "status": "in_progress"}]}')
    todos = []
    for it in items:
        if not isinstance(it, dict) or "content" not in it:
            raise ToolError("each item needs a content field.", 'Example item: {"content": "write tests", "status": "pending"}')
        st = it.get("status", "pending")
        if st not in STATUSES:
            raise ToolError(f"status must be one of {STATUSES}, got {st!r}.")
        todos.append({"content": str(it["content"]), "status": st})
    ctx.todos = todos
    open_n = sum(t["status"] != "done" for t in todos)
    return f"Todo list updated ({open_n} open):\n{render_todos(todos)}"


def note(ctx: ToolContext, args: dict[str, Any]) -> str:
    text = str(args.get("text", "")).strip()
    if not text:
        raise ToolError("text is empty.")
    with ctx.notes_path.open("a") as f:
        f.write(f"- {text}\n")
    return "Noted. Notes survive context compaction; read them with read_notes."


def read_notes(ctx: ToolContext, args: dict[str, Any]) -> str:
    return ctx.notes_path.read_text() if ctx.notes_path.exists() else "(no notes yet)"


def finish(ctx: ToolContext, args: dict[str, Any]) -> str:
    summary = str(args.get("summary", ""))
    if ctx.agent is not None:  # middleware gates always; the task verifier only with verify_before_finish
        ok, report = ctx.agent.verify(args.get("summary", ""))
        if not ok:
            raise ToolError(
                "Not finished: verification failed.\n" + report,
                "Fix the failures above, re-run the checks yourself, then call finish again.",
            )
    ctx.finished = {"summary": summary}
    return "Finished."


# ---------------------------------------------------------------- tool search
def _score(query: str, text: str) -> int:
    q = set(re.findall(r"[a-z0-9]+", query.lower()))
    t = re.findall(r"[a-z0-9]+", text.lower())
    return sum(1 for w in t if w in q)


def search_tools(ctx: ToolContext, args: dict[str, Any]) -> str:
    from . import search as ts

    query = str(args.get("query", ""))
    reg = ctx.agent.registry
    cfg = ctx.config
    limit = int(args.get("limit", 5))
    if cfg.on(ts.BM25):
        top = [t for _, t in ts.index_for(reg).search(query, limit)]
    else:
        scored = sorted(((_score(query, t.name.replace("_", " ") + " " + t.schema.description), t.name, t)
                         for t in reg.deferred()), key=lambda x: (-x[0], x[1]))
        top = [t for s, _, t in scored[:limit] if s > 0]
    if not top:
        hint = "Try other words for the action or the object, e.g. 'invoice create'."
        if cfg.on(ts.NAMESPACES):
            hint += " Namespaces: " + ", ".join(f"{n} ({c})" for n, c in ts.namespaces(reg).items()) + "."
        raise ToolError(f"No tools match {query!r}.", hint)
    if cfg.on(ts.NAMESPACES):
        top = ts.expand_namespaces(reg, top, cfg)
    for t in top:
        ctx.loaded_tools.add(t.name)
    how = ("They are now in your tool list; call them directly by name." if cfg.on(ts.DIRECT)
           else "Call them with call_tool.")
    text = f"Matching tools ({how}):\n" + "\n".join(
        json.dumps(t.schema.render(ctx.config.tool_examples), sort_keys=True) for t in top)
    if ctx.config.code_mode and ctx.config.on(ts.CHAINING):
        text += ("\nTo use several catalog tools in a row, call them inside one run_code script: "
                 "tools.<name>(**args) returns each result as a string; print only what you need.")
    return text


def call_tool(ctx: ToolContext, args: dict[str, Any]) -> str:
    name = str(args.get("name", ""))
    tool = ctx.agent.registry.get(name)
    if tool is None or not tool.deferred:
        raise ToolError(f"Unknown catalog tool {name!r}.", "Use search_tools to find the exact name first.")
    if name not in ctx.loaded_tools:
        raise ToolError(f"Tool {name!r} has not been loaded.", "Call search_tools first so you can see its schema.")
    arguments = args.get("arguments", {})
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            raise ToolError("arguments must be a JSON object.")
    return ctx.agent.execute_raw(name, arguments)


# ---------------------------------------------------------------- skills
def load_skill(ctx: ToolContext, args: dict[str, Any]) -> str:
    name = str(args.get("name", ""))
    sk = ctx.skills.get(name)
    if sk is None:
        raise ToolError(f"No skill named {name!r}.", f"Available skills: {', '.join(sorted(ctx.skills)) or 'none'}.")
    return sk["body"]


# ---------------------------------------------------------------- subagents / code
def spawn_subagent(ctx: ToolContext, args: dict[str, Any]) -> str:
    task = str(args.get("task", "")).strip()
    if not task:
        raise ToolError("task is empty.", "Describe the objective, the output format and the boundaries.")
    return ctx.agent.spawn_subagent(task)


def run_code(ctx: ToolContext, args: dict[str, Any]) -> str:
    return ctx.agent.run_code(str(args.get("code", "")))


def tools(config, has_catalog: bool, has_skills: bool) -> list[Tool]:
    S = ToolSchema
    out = [
        Tool(S("finish", "Call when the task is complete. Give a short summary of what you did and how you verified it.",
               {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]},
               examples=[{"summary": "Fixed off-by-one in parse(); all 12 tests pass."}]),
             finish, read_only=False),
    ]
    if config.todo_recitation:
        out.append(Tool(S("todo_write", "Replace the todo list. Keep exactly one item in_progress; mark items done only after verifying them.",
                          {"type": "object", "properties": {"items": {"type": "array", "items": {
                              "type": "object", "properties": {"content": {"type": "string"},
                                                               "status": {"type": "string", "enum": list(STATUSES)}},
                              "required": ["content", "status"]}}}, "required": ["items"]},
                          examples=[{"items": [{"content": "reproduce bug", "status": "done"},
                                               {"content": "fix parser", "status": "in_progress"}]}]),
                        todo_write, read_only=True))
    if config.notes_memory:
        out.append(Tool(S("note", "Save a fact you will need later (paths, values, decisions). Notes survive compaction.",
                          {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
                          examples=[{"text": "API key name is in config/settings.toml line 12"}]),
                        note, read_only=True))
        out.append(Tool(S("read_notes", "Read your saved notes.", {"type": "object", "properties": {}}), read_notes, read_only=True))
    if config.tool_search and has_catalog:
        out.append(Tool(S("search_tools", "Search the catalog of additional tools by keywords; returns their schemas.",
                          {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
                           "required": ["query"]}, examples=[{"query": "create invoice"}]),
                        search_tools, read_only=True))
        out.append(Tool(S("call_tool", "Call a catalog tool found with search_tools.",
                          {"type": "object", "properties": {"name": {"type": "string"}, "arguments": {"type": "object"}},
                           "required": ["name", "arguments"]},
                          examples=[{"name": "billing_create_invoice", "arguments": {"customer_id": "c_12", "amount": 40}}]),
                        call_tool, read_only=False))
    if config.skills and has_skills:
        out.append(Tool(S("load_skill", "Load the full instructions of a skill listed in the system prompt.",
                          {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
                          examples=[{"name": "release-checklist"}]),
                        load_skill, read_only=True))
    if config.subagents:
        out.append(Tool(S("spawn_subagent", "Delegate a self-contained sub-task to a helper with a fresh context. "
                                            "Give the objective, the output you want back and the boundaries. Returns its summary.",
                          {"type": "object", "properties": {"task": {"type": "string"}}, "required": ["task"]},
                          examples=[{"task": "Read docs/api.md and return the three endpoint names that accept PATCH. Do not edit files."}]),
                        spawn_subagent, read_only=True, latency_s=0.0))
    if config.code_mode:
        out.append(Tool(S("run_code", "Run Python that calls tools as tools.<name>(**kwargs) (each returns a string). "
                                      "Only what you print comes back. Use it to loop over many calls or filter big results.",
                          {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]},
                          examples=[{"code": "import json\nfor i in range(3):\n    print(tools.read_file(path=f'part{i}.txt')[:80])"}]),
                        run_code, read_only=False, latency_s=0.2))
    return out
