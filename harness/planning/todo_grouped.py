"""Grouped to-do list: show the plan under state headings with counts, not in list order.

Source (ideas log, Dec 21): a state-grouped checklist after tool-history clearing, items under
"in progress / to do / done" headings with counts, against the same items in ID order with
[x]/[ ] marks. With Haiku 5.5 on 12 synthetic batches (96 runs), rereads of pages whose output had
been cleared fell from 10.21 to 4.73 per run in the next 20 calls, and clean finishes by call 160
rose from 30/48 to 43/48 (arXiv 2612.16239). The idea: once the results that showed an item was
done are gone, the list is the only record, and a flat list makes the model scan every mark.

With the flag on, the harness renders the plan restated at the end of context (todo_recitation)
and the todo_write result as:

    [plan] Goal: ...
    In progress (1):
    [~] item 7
    To do (14):
    [ ] item 8
    ...
    Done (9 of 24): item 1; item 2; ...

Open items keep their [~]/[ ] marks and their order; done items go on one line, the newest last.
Done names past `todo_grouped.done_names` (default 40) are counted, not listed.

It rewrites only text the harness wrote this turn (the tail of the newest message before it is
sent, and the todo_write result), so the cached prefix is untouched. A list with nothing done is
left as it is.

Parameters (HarnessConfig.extra):
    todo_grouped.done_names   default 40
"""
from __future__ import annotations

from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.tools import meta

TODO_GROUPED = register_flag("todo_grouped",
                             "Show the to-do list under in progress / to do / done headings with counts",
                             area="planning", default=False)

PLAN_MARK = "[plan] Goal:"


def render_grouped(todos: list[dict[str, str]], done_names: int = 40) -> str:
    prog = [t["content"] for t in todos if t["status"] == "in_progress"]
    todo = [t["content"] for t in todos if t["status"] not in ("in_progress", "done")]
    done = [t["content"] for t in todos if t["status"] == "done"]
    lines = []
    if prog:
        lines.append(f"In progress ({len(prog)}):")
        lines += [f"[~] {c}" for c in prog]
    if todo:
        lines.append(f"To do ({len(todo)}):")
        lines += [f"[ ] {c}" for c in todo]
    if done:
        shown = done[-done_names:] if done_names > 0 else []
        more = len(done) - len(shown)
        names = "; ".join(shown)
        if more:
            names = (f"{more} earlier; " + names) if names else f"{more} items"
        lines.append(f"Done ({len(done)} of {len(todos)}): {names}")
    return "\n".join(lines)


@register(TODO_GROUPED)
class TodoGrouped(Middleware):
    def _render(self, agent) -> str | None:
        todos = agent.ctx.todos
        if not todos or not any(t["status"] == "done" for t in todos):
            return None
        return render_grouped(todos, int(agent.config.extra.get("todo_grouped.done_names", 40)))

    def before_turn(self, agent) -> None:
        # the tail notes of the last turn were appended to the newest message and not sent yet
        if not agent.messages:
            return
        m = agent.messages[-1]
        i = m.content.rfind(PLAN_MARK)
        flat = meta.render_todos(agent.ctx.todos) if agent.ctx.todos else ""
        new = self._render(agent)
        if i < 0 or not new or not flat:
            return
        j = m.content.find(flat, i)
        if j < 0:
            return
        m.content = m.content[:j] + new + m.content[j + len(flat):]
        agent.stats["todo_grouped"] = agent.stats.get("todo_grouped", 0) + 1

    def after_tool(self, agent, call, out, is_error):
        if is_error or call.name != "todo_write":
            return None
        new = self._render(agent)
        flat = meta.render_todos(agent.ctx.todos)
        if not new or flat not in out:
            return None
        return out.replace(flat, new)
