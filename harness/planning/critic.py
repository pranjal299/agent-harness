"""Critic review: a second model call, with a fresh short context, reviews a completion claim.

The reviewer sees only the task and a little evidence (files changed, the last tool results), so
it is not anchored by the worker's reasoning or by its own claims (round 22, see CLAIM_TOOLS). If it answers REVISE, the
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
    critic_review.max_mech          default 4   mechanical refusals in a row with no progress (requirements mode)
    critic_review.summary           default "omit" (round 22): the agent's own finish summary is not
                                    shown to the reviewer; "include" shows it, as before round 22
    critic_review.reviewers         default 1 (round 26): independent reviewer calls on the same input
    critic_review.revise_at         default: a majority of reviewers (1 when there is one); the
                                    finish is sent back when at least this many answer REVISE.
                                    Reviewer models: agent.review_models (a list, cycled) if the
                                    caller sets it, else the agent's own model.
    critic_review.mode              default "requirements" (round 4): the reviewer works from the
                                    request's own list (see the class docstring); "free" is the
                                    round 1 one-line critique. No list in the request: free.
Request purpose is "review" (proposal docs/proposals/planning-review-purpose.md).
"""
from __future__ import annotations

import re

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


# Round 22 (confirmation bias in tool-using judges, arXiv 2611.05662: one false pre-screen note
# flipped up to 40% of correct verdicts): the reviewer sees what the run did, never what the agent
# says about it. Left out: the finish summary (unless critic_review.summary=include), the agent's
# prose, the results of tools whose output is the agent's own words (its to-do list, its notes, a
# helper's report), and the harness notes appended after a tool result (the plan restated with its
# done marks, nudges).
CLAIM_TOOLS = frozenset({"todo_write", "note", "read_notes", "finish", "spawn_subagent", "spawn_subagents"})
_TAIL = re.compile(r"\n\n(?:\[plan\] Goal:|\[harness\])")


def observed(m) -> str | None:
    """A tool result as evidence: None for the agent's own words, harness notes cut off."""
    if m.role != "tool" or m.name in CLAIM_TOOLS:
        return None
    hit = _TAIL.search(m.content)
    return m.content[:hit.start()] if hit else m.content


def trajectory(agent, chars: int) -> str:
    lines = []
    for m in agent.messages[1:]:
        if m.role == "assistant":
            for c in m.tool_calls:
                if c.name not in CLAIM_TOOLS:
                    lines.append(f"> {c.name} {str(c.args)[:300]}")
        elif m.role == "tool":
            out = observed(m)
            if out is not None:
                lines.append(f"[{m.name}] {out[:1500]}")
        elif m.role == "user" and not m.meta.get("harness_note") and not m.content.startswith(("[harness]", "[plan]")):
            lines.append(f"[user] {m.content[:500]}")  # a later turn of the user's, not a harness note
    text = "\n".join(lines)
    return text[-chars:]


REQ_SYSTEM = (
    "You review another agent's work before it is handed in. The task's requirements are numbered, "
    "each with what the harness could check mechanically. Compare the evidence with each requirement. "
    "Reply with one line: APPROVE, or REVISE <number>: <what is missing for that requirement>. "
    "A REVISE that names no listed requirement is ignored.")
REVISE_N = re.compile(r"^\s*REVISE\s*#?(\d{1,3})\b\s*:?\s*(.*)$", re.I | re.S)


def touched_paths(agent) -> set[str]:
    from harness.planning.request_checklist import WRITE_TOOLS
    paths = {str(p).lstrip("./") for p in agent.ctx.edit_counts}
    paths |= {str(m.meta.get("args", {}).get("path")).lstrip("./") for m in agent.messages
              if m.role == "tool" and m.name in WRITE_TOOLS and not m.meta.get("error")
              and m.meta.get("args", {}).get("path")}
    return paths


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
        out = observed(m)
        if out is None:
            continue
        c = f"[{m.name}] {out[:300]}"
        if used + len(c) > chars:
            break
        tail.append(c)
        used += len(c)
    return "\n".join(parts + list(reversed(tail)))


@register(CRITIC)
class CriticReview(Middleware):
    """Free mode: one-line verdict on the task as a whole.

    Requirements mode ("critic as a requirements list plus a diff review"): the request's bullet or
    numbered lines are the criteria, fixed before the work. Criteria the harness can check on disk
    (request_checklist.assess) are refused without a model call when unmet. Otherwise the reviewer
    gets the numbered list, each tagged with the mechanical result, plus the usual diff evidence,
    and must cite a requirement number to send the work back; an uncited REVISE is ignored and
    counted. With no list in the request it behaves like free mode.
    """

    def __init__(self, agent):
        super().__init__(agent)
        self.rounds = 0
        self.mech = 0
        self.mech_mark = -1

    def _requirements(self, agent):
        from harness.planning.request_checklist import assess, criteria_from
        crit = criteria_from(agent.task_prompt or "")
        if len(crit) < 2:
            return None
        unmet, unverifiable = assess(crit, touched_paths(agent), agent.workspace)
        unmet_base = {u.split(" [now:")[0] for u in unmet}
        tagged = []
        for i, c in enumerate(crit, 1):
            tag = ("no evidence on disk" if c in unmet_base else
                   "not checkable mechanically" if c in unverifiable else "evidence on disk")
            tagged.append(f"{i}. {c} [{tag}]")
        return crit, unmet, tagged

    def on_finish(self, agent, summary):
        cfg = agent.config.extra
        reqs = self._requirements(agent) if cfg.get("critic_review.mode", "requirements") == "requirements" else None
        progress = agent.stats.get("tool_calls", 0) - agent.stats.get("tool_errors", 0)
        if progress != self.mech_mark:  # new work since the last refusal: the next claim is a new one
            self.mech = 0
        if reqs and reqs[1] and self.mech < int(cfg.get("critic_review.max_mech", 4)):
            self.mech_mark = progress
            # mechanical findings cost no model call, so they don't use up the reviewer's rounds
            self.mech += 1
            agent.stats["critic_mech_rejections"] = agent.stats.get("critic_mech_rejections", 0) + 1
            agent.stats["critic_rejections"] = agent.stats.get("critic_rejections", 0) + 1
            return (False, f"[harness] {len(reqs[1])} of {len(reqs[0])} requirements in the request have no "
                           "evidence yet:\n- " + "\n- ".join(reqs[1]) + "\nDo them, then call finish again.")
        if self.rounds >= int(cfg.get("critic_review.max_rounds", 1)):
            return None
        has_verifier = agent.verifier is not None and agent.config.verify_before_finish
        if has_verifier and not cfg.get("critic_review.with_verifier", False):
            return None  # an executable check is stronger and cheaper than a reviewer's opinion
        if cfg.get("critic_review.evidence", "diff") == "trajectory":
            ev = trajectory(agent, int(cfg.get("critic_review.trajectory_chars", 24000)))
        else:
            ev = evidence(agent, int(cfg.get("critic_review.evidence_chars", 2000)))
        body = f"<task>\n{agent.task_prompt}\n</task>\n"
        if cfg.get("critic_review.summary", "omit") == "include":
            body += f"<summary>\n{summary}\n</summary>\n"
        body += f"<evidence>\n{ev}\n</evidence>"
        if reqs:
            body += "\n<requirements>\n" + "\n".join(reqs[2]) + "\n</requirements>"
        req = ModelRequest(system=REQ_SYSTEM if reqs else REVIEW_SYSTEM, messages=[Message("user", body)], tools=[],
                           purpose="review", max_tokens=300)
        from harness.planning.planner import aux_complete

        n = max(1, int(cfg.get("critic_review.reviewers", 1)))
        need = int(cfg.get("critic_review.revise_at", n // 2 + 1))
        models = list(getattr(agent, "review_models", None) or [agent.model])
        revises, answered, latency = [], 0, 0.0
        for i in range(n):
            resp = aux_complete(agent, models[i % len(models)], req)
            if resp is None:
                continue  # an unavailable reviewer abstains
            answered += 1
            # separate prefix from the main conversation: charge as uncached input, and leave the
            # main cache simulator alone so the next act call still hits its cache
            agent.sub_usage.add(Usage(input_tokens=cachemod.request_tokens(req),
                                      output_tokens=resp.usage.output_tokens))
            latency = max(latency, resp.latency_s)  # reviewers run side by side
            agent.stats["critic_calls"] = agent.stats.get("critic_calls", 0) + 1
            v = self._verdict(agent, (resp.text or "").strip(), reqs)
            if v is not None:
                revises.append(v)
        if not answered:
            return None  # reviewer unavailable: the finish stands, as with the reviewer off
        agent.clock.advance(latency)
        if n > 1:
            agent.stats["critic_revise_votes"] = agent.stats.get("critic_revise_votes", 0) + len(revises)
        verdict = "APPROVE"
        if revises and len(revises) >= min(need, answered):
            # the reason most reviewers gave (a cited requirement counts by its number), first on a tie
            key = lambda r: (m.group(1) if (m := re.match(r"requirement (\d+) ", r)) else r)
            verdict = "REVISE: " + max(revises, key=lambda r: (sum(key(x) == key(r) for x in revises),
                                                               -revises.index(r)))
        else:
            agent.stats["critic_approvals"] = agent.stats.get("critic_approvals", 0) + 1
        if verdict.upper().startswith("REVISE"):
            self.rounds += 1
            agent.stats["critic_rejections"] = agent.stats.get("critic_rejections", 0) + 1
            reason = verdict[7:].lstrip(" :")
            who = "A reviewer" if n == 1 else f"{len(revises)} of {answered} reviewers"
            return (False, f"[harness] {who} found a problem: {reason}\n"
                           "Check it; fix it if it is real, then call finish again.")
        return None

    def _verdict(self, agent, text: str, reqs) -> str | None:
        """One reviewer's answer as a REVISE reason, or None for an approval."""
        if not text.upper().startswith("REVISE"):
            return None
        if reqs:
            m = REVISE_N.match(text)
            k = int(m.group(1)) if m else 0
            if not 1 <= k <= len(reqs[0]):
                agent.stats["critic_uncited"] = agent.stats.get("critic_uncited", 0) + 1
                return None
            return f"requirement {k} ({reqs[0][k - 1]}): {m.group(2).strip()}"
        return text[6:].lstrip(" :")

    def state(self):
        return {"rounds": self.rounds, "mech": self.mech, "mech_mark": self.mech_mark}

    def load_state(self, data):
        self.rounds = data.get("rounds", 0)
        self.mech = data.get("mech", 0)
        self.mech_mark = data.get("mech_mark", -1)
