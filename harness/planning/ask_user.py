"""ask_user: the agent can ask the user one short question when the request leaves out something
it needs and cannot find (round 27).

Idea from intake 34 (U Vienna, arXiv 2603.26233: asking first on vague tasks 70.4 vs 54.8 with no
asking, at lower cost; single runs). The answer comes from `agent.user_answer(question) -> str`,
which the caller sets (a terminal can prompt, an app can route the question to its user, an eval
plays the user). With no one to answer (no callback, or the callback returns None), the tool says
so and asks the agent to make the most reasonable assumption and state it in its summary, so an
unattended run never waits.

Off by default: it adds a tool description to every request, and an agent that asks when the
answer was already in the request costs the user a turn.

Parameters (HarnessConfig.extra):
    ask_user.max_questions   default 2   questions per run; then the tool asks for an assumption
"""
from __future__ import annotations

from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema

ASK = register_flag("ask_user", "ask_user tool: one short question to the user when the request leaves out a needed detail",
                    area="planning", default=False)

NO_ONE = ("No one is available to answer. Make the most reasonable assumption, carry on, and state the "
          "assumption in your final summary.")


def ask_user(ctx, args) -> str:
    agent = ctx.agent
    q = str(args.get("question") or "").strip()
    if not q:
        raise ToolError("question must be a non-empty string.", 'Example: {"question": "Which region is the client in?"}')
    used = agent.stats.get("ask_user_calls", 0)
    limit = int(agent.config.extra.get("ask_user.max_questions", 2))
    if used >= limit:
        raise ToolError(f"You have asked {used} questions in this run, the limit.", NO_ONE)
    agent.stats["ask_user_calls"] = used + 1
    answer_fn = getattr(agent, "user_answer", None)
    answer = answer_fn(q) if callable(answer_fn) else None
    if answer is None or not str(answer).strip():
        agent.stats["ask_user_unanswered"] = agent.stats.get("ask_user_unanswered", 0) + 1
        return NO_ONE
    return f"The user answered: {str(answer).strip()}"


@register(ASK)
class AskUser(Middleware):
    def tools(self, agent):
        if agent.depth > 0:
            return []  # a helper has no user of its own; it reports gaps to its caller
        return [Tool(ToolSchema(
            "ask_user",
            "Ask the user one short question. Use it only when the request leaves out a detail you need "
            "and cannot find in the files, such as which of two or three choices they mean. Don't ask about "
            "anything the request or the files already answer.",
            {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]},
            examples=[{"question": "Which region should the total be for: north, south or west?"}]),
            ask_user, read_only=True)]
