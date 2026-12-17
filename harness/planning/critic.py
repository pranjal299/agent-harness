"""Critic review: a second model call, with a fresh short context, reviews a completion claim.

The reviewer sees only the task, the agent's summary and a little evidence (files changed, the
last tool results), so it is not anchored by the worker's reasoning. If it answers REVISE, the
completion is refused with its reason. Evaluator-optimizer pattern (Anthropic, "Building
effective agents"); self-refine / Reflexion; planner-generator-evaluator split in Anthropic's
long-running harness write-up.

Off by default: on tasks with an executable verifier it adds cost and false alarms (see
docs/results/planning.md). Useful where no verifier exists.

Parameters (HarnessConfig.extra):
    critic_review.max_rounds        default 1
    critic_review.evidence_chars    default 2000
    critic_review.evidence          default "diff": task, summary, files changed, recent results.
                                    "trajectory": the whole transcript (tail, trajectory_chars),
                                    the costlier variant that one verification study found no better
    critic_review.trajectory_chars  default 24000
    critic_review.with_verifier     default False (skip when the task has an executable verifier)
Request purpose is "review" (proposal docs/proposals/planning-review-purpose.md).
"""
from __future__ import annotations

from harness import cache as cachemod
from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.types import Message, ModelRequest, Usage

CRITIC = register_flag("critic_review", "Fresh-context reviewer checks the answer before finish",
                       area="planning", default=False)

REVIEW_SYSTEM = (
    "You review another agent's work before it is handed in. Compare the work with the task. "
    "Reply with one line: APPROVE, or REVISE: <the specific requirement that is not met>. "
    "Only say REVISE for a concrete, checkable problem.")


def trajectory(agent, chars: int) -> str:
    lines = []
    for m in agent.messages[1:]:
        if m.role == "assistant":
            for c in m.tool_calls:
                lines.append(f"> {c.name} {str(c.args)[:300]}")
            if m.content:
                lines.append(f"> {m.content[:500]}")
        elif m.role == "tool":
            lines.append(f"[{m.name}] {m.content[:1500]}")
        else:
            lines.append(f"[{m.role}] {m.content[:500]}")
    text = "\n".join(lines)
    return text[-chars:]


def evidence(agent, chars: int) -> str:
    parts = []
    if agent.ctx.edit_counts:
        parts.append("Files changed: " + ", ".join(sorted(agent.ctx.edit_counts)))
    written = sorted({m.meta.get("args", {}).get("path") for m in agent.messages
                      if m.role == "tool" and m.name == "write_file" and not m.meta.get("error")} - {None})
    if written:
        parts.append("Files written: " + ", ".join(written))
    used = sum(len(p) for p in parts)
    tail = []
    for m in reversed(agent.messages):
        if m.role != "tool":
            continue
        c = f"[{m.name}] {m.content[:300]}"
        if used + len(c) > chars:
            break
        tail.append(c)
        used += len(c)
    return "\n".join(parts + list(reversed(tail)))


@register(CRITIC)
class CriticReview(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.rounds = 0

    def on_finish(self, agent, summary):
        cfg = agent.config.extra
        if self.rounds >= int(cfg.get("critic_review.max_rounds", 1)):
            return None
        has_verifier = agent.verifier is not None and agent.config.verify_before_finish
        if has_verifier and not cfg.get("critic_review.with_verifier", False):
            return None  # an executable check is stronger and cheaper than a reviewer's opinion
        if cfg.get("critic_review.evidence", "diff") == "trajectory":
            ev = trajectory(agent, int(cfg.get("critic_review.trajectory_chars", 24000)))
        else:
            ev = evidence(agent, int(cfg.get("critic_review.evidence_chars", 2000)))
        body = (f"<task>\n{agent.task_prompt}\n</task>\n<summary>\n{summary}\n</summary>\n"
                f"<evidence>\n{ev}\n</evidence>")
        req = ModelRequest(system=REVIEW_SYSTEM, messages=[Message("user", body)], tools=[],
                           purpose="review", max_tokens=300)
        resp = agent.model.complete(req)
        # separate prefix from the main conversation: charge as uncached input, and leave the
        # main cache simulator alone so the next act call still hits its cache
        agent.sub_usage.add(Usage(input_tokens=cachemod.request_tokens(req),
                                  output_tokens=resp.usage.output_tokens))
        agent.clock.advance(resp.latency_s)
        agent.stats["critic_calls"] = agent.stats.get("critic_calls", 0) + 1
        verdict = (resp.text or "").strip()
        if not verdict.upper().startswith("REVISE"):
            agent.stats["critic_approvals"] = agent.stats.get("critic_approvals", 0) + 1
        if verdict.upper().startswith("REVISE"):
            self.rounds += 1
            agent.stats["critic_rejections"] = agent.stats.get("critic_rejections", 0) + 1
            reason = verdict[6:].lstrip(" :")
            return (False, f"[harness] A reviewer found a problem: {reason}\n"
                           "Check it; fix it if it is real, then call finish again.")
        return None

    def state(self):
        return {"rounds": self.rounds}

    def load_state(self, data):
        self.rounds = data.get("rounds", 0)
