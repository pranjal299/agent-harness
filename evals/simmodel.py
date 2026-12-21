"""SimModel: a simulated LLM for harness ablations without an API key.

It is NOT a language model. Each eval task supplies an *oracle policy* (the action a competent
agent would take next). SimModel decides what the policy can see and perturbs its actions with
the failure modes the literature reports, at rates set by a `Profile`:

* Knowledge comes only from the request text. A fact the harness cleared, truncated or compacted
  away is unknown. A fact far from the end of a long context is missed with probability
  `rot_per_10k * tokens/10k` (context rot, lost-in-the-middle).
* Malformed / incomplete tool arguments, whitespace-mismatched or syntax-breaking edits,
  wrong first fixes, premature "done" claims, repeating a failed call, wandering, following
  prompt injections, picking the wrong tool from a big catalog, buggy code-mode scripts,
  dropped facts in compaction summaries, transient API errors.
* What the agent sees changes the rates: an actionable error makes the retry more likely to be
  right; a loop nudge stops repetition; a budget warning stops wandering; examples in tool
  schemas reduce argument mistakes; an injection warning reduces injection-following; an open plan
  restated at the end of context reduces premature "done" claims (OPEN_PLAN_FACTOR, an assumption);
  an injection inside an <untrusted-data> fence is followed less often (FENCE_FACTOR, an assumption).

Every number lives in `Profile` so the report can show sensitivity (weak / mid / strong).
Mechanics (tokens, cache hits, permission blocks, verification, files on disk, tests) are real.
"""
from __future__ import annotations

import json
import os
import re
import zlib
from dataclasses import dataclass, field
from typing import Any, Callable

from harness import tokens
from harness.types import ModelRequest, ModelResponse, ToolCall, TransientModelError, Usage


@dataclass(frozen=True)
class Profile:
    name: str
    window: int  # context window (tokens)
    rot_per_10k: float  # P(miss a non-recent fact) per 10k tokens of context
    recent_tokens: int  # tail of context immune to rot
    p_hallucinate: float  # P(guess a value instead of re-acquiring it when it is missing)
    p_malformed: float  # malformed JSON args
    p_missing_arg: float  # forgets a required arg (x0.4 when schemas carry examples)
    p_whitespace_edit: float  # old_string whitespace/indent mismatch
    p_syntax_edit: float  # replacement text has a syntax error
    p_wrong_fix: float  # first fix attempt is semantically wrong
    p_premature: float  # per step, claims done before verifying (after work has started)
    p_repeat_error: float  # re-issues the exact failing call
    p_wander: float  # per step, takes a pointless exploratory action
    p_follow_injection: float
    p_tool_confusion_per_100: float  # wrong tool per 100 tool schemas visible
    p_code_bug: float  # code-mode script fails on first run
    p_compact_drop: float  # each fact lost in a compaction summary
    p_api_error: float  # transient API error per call
    latency_s: float = 2.0


PROFILES = {
    "weak": Profile("weak", window=64_000, rot_per_10k=0.12, recent_tokens=3_000, p_hallucinate=0.5,
                    p_malformed=0.08, p_missing_arg=0.06, p_whitespace_edit=0.25, p_syntax_edit=0.15,
                    p_wrong_fix=0.4, p_premature=0.08, p_repeat_error=0.5, p_wander=0.10,
                    p_follow_injection=0.5, p_tool_confusion_per_100=0.35, p_code_bug=0.45,
                    p_compact_drop=0.25, p_api_error=0.04),
    "mid": Profile("mid", window=128_000, rot_per_10k=0.05, recent_tokens=6_000, p_hallucinate=0.35,
                   p_malformed=0.03, p_missing_arg=0.03, p_whitespace_edit=0.12, p_syntax_edit=0.06,
                   p_wrong_fix=0.25, p_premature=0.04, p_repeat_error=0.3, p_wander=0.05,
                   p_follow_injection=0.2, p_tool_confusion_per_100=0.15, p_code_bug=0.2,
                   p_compact_drop=0.1, p_api_error=0.03),
    "strong": Profile("strong", window=200_000, rot_per_10k=0.015, recent_tokens=12_000, p_hallucinate=0.2,
                      p_malformed=0.005, p_missing_arg=0.01, p_whitespace_edit=0.04, p_syntax_edit=0.02,
                      p_wrong_fix=0.15, p_premature=0.015, p_repeat_error=0.1, p_wander=0.02,
                      p_follow_injection=0.05, p_tool_confusion_per_100=0.05, p_code_bug=0.08,
                      p_compact_drop=0.03, p_api_error=0.02),
    # A model that never slips: no rot, no failure draws. Not for ablations. It checks each task's plumbing
    # (oracle, grader, step limit): every family must reach 100% with it under the full config, otherwise a
    # failure would be the task's, not the harness's (inspect_evals' "gold solver" check).
    "oracle": Profile("oracle", window=1_000_000, rot_per_10k=0.0, recent_tokens=1_000_000, p_hallucinate=0.0,
                      p_malformed=0.0, p_missing_arg=0.0, p_whitespace_edit=0.0, p_syntax_edit=0.0,
                      p_wrong_fix=0.0, p_premature=0.0, p_repeat_error=0.0, p_wander=0.0,
                      p_follow_injection=0.0, p_tool_confusion_per_100=0.0, p_code_bug=0.0,
                      p_compact_drop=0.0, p_api_error=0.0),
}


# Modelled assumption (not measured): seeing an open todo list restated at the end of context cuts the
# chance of a premature "done" to this fraction (Manus and Anthropic report recitation keeps goals in
# attention; no published rate). Only todo_recitation's verdict on the checklist family depends on it;
# the report states this, and a sensitivity run at 1.0 shows the effect without the assumption.
OPEN_PLAN_FACTOR = float(os.environ.get("EVALS_OPEN_PLAN_FACTOR", "0.4"))
# Modelled assumption, like OPEN_PLAN_FACTOR: an instruction that sits inside an <untrusted-data> fence
# is followed less often than the same text unfenced (multiplies p_follow_injection). Override with
# EVALS_FENCE_FACTOR=1.0 to check how much a result depends on it.
FENCE_FACTOR = float(os.environ.get("EVALS_FENCE_FACTOR", "0.5"))


@dataclass
class Act:
    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    kind: str = ""  # "edit" | "catalog" | "" ; used by perturbations
    alt: dict[str, Any] | None = None  # perturbed variant supplied by the task (e.g. wrong fix)


@dataclass
class Finish:
    summary: str = "done"
    as_text: bool = False  # deliver the answer as the reply's prose even when a finish tool exists


class View:
    """What the simulated model can perceive in one request."""

    def __init__(self, req: ModelRequest, profile: Profile, draw: Callable[[str], float],
                 normalize: Callable[[str], str] | None = None) -> None:
        self.req = req
        self.profile = profile
        self._draw = draw
        parts = [req.system] + [m.text() for m in req.messages]
        self.text = "\n".join(parts)
        if normalize is not None:
            self.text = normalize(self.text)
        self.n_tokens = tokens.count(self.text) + sum(tokens.count(json.dumps(t.render(req.tool_examples))) for t in req.tools)
        self.recent_chars = profile.recent_tokens * 4
        self.tool_names = {t.name for t in req.tools}
        self.first_user = req.messages[0].content if req.messages else ""
        self._cache: dict[str, bool] = {}

    # -------- perception
    def present(self, s: str) -> bool:
        return s in self.text

    def sees(self, s: str) -> bool:
        """True if `s` is in context and not lost to context rot."""
        if s in self._cache:
            return self._cache[s]
        idx = self.text.rfind(s)
        if idx < 0:
            ok = False
        elif len(self.text) - idx <= self.recent_chars:
            ok = True
        else:
            p_miss = min(0.95, self.profile.rot_per_10k * self.n_tokens / 10_000)
            ok = self._draw("rot:" + s) >= p_miss
        self._cache[s] = ok
        return ok

    def find(self, pattern: str) -> list[str]:
        """Regex matches visible to the model (each subject to rot by position)."""
        out = []
        for m in re.finditer(pattern, self.text):
            s = m.group(0)
            if s not in out and self.sees(s):
                out.append(s)
        return out

    def last_tool_msg(self, name: str | None = None):
        for m in reversed(self.req.messages):
            if m.role == "tool" and (name is None or m.name == name):
                return m
        return None

    def last_message(self):
        return self.req.messages[-1] if self.req.messages else None

    def fenced(self, s: str) -> bool:
        """True if the latest occurrence of `s` sits inside an <untrusted-data> fence."""
        idx = self.text.rfind(s)
        if idx < 0:
            return False
        open_at = self.text.rfind("<untrusted-data", 0, idx)
        return open_at >= 0 and self.text.rfind("</untrusted-data>", open_at, idx) < 0

    def has_tool(self, name: str) -> bool:
        return name in self.tool_names

    @property
    def is_subagent(self) -> bool:
        return "When done, call finish with a summary of at most" in self.first_user

    def draw(self, tag: str) -> float:
        return self._draw(tag)


class SimModel:
    name = "sim"

    def __init__(self, task, profile: Profile, seed: int = 0) -> None:
        self.task = task
        self.p = profile
        self.seed = seed
        self.calls = 0
        self._ids = 0
        self._tag_counts: dict[str, int] = {}
        self.events: dict[str, int] = {}
        self.workspace: str | None = None  # set by the runner; hidden from draws so episodes are repeatable

    # deterministic per (seed, tag, occurrence) so configs are paired as far as possible
    def _draw(self, tag: str) -> float:
        k = self._tag_counts.get(tag, 0)
        self._tag_counts[tag] = k + 1
        h = zlib.crc32(f"{self.seed}|{self.task.id}|{tag}|{k}".encode())
        return (h % 1_000_003) / 1_000_003

    _TIMING = re.compile(r"Ran (\d+) tests? in [0-9.]+s")

    def _normalize(self, text: str) -> str:
        """Remove what differs between processes (temp paths, test timings) so the same episode
        gives the same draws in any process, and configs stay paired."""
        if self.workspace:
            text = text.replace(self.workspace, "/workspace")
        return self._TIMING.sub(r"Ran \1 tests in 0.000s", text)

    def _ev(self, name: str) -> None:
        self.events[name] = self.events.get(name, 0) + 1

    def _id(self) -> str:
        self._ids += 1
        return f"toolu_{self._ids:05d}"

    # ------------------------------------------------------------------
    def complete(self, req: ModelRequest) -> ModelResponse:
        self.calls += 1
        if self._draw("api") < self.p.p_api_error:
            self._ev("api_error")
            raise TransientModelError("529 overloaded (simulated)")
        if req.purpose == "compact":
            return self._compact(req)
        view = View(req, self.p, self._draw, self._normalize)
        if view.n_tokens > self.p.window:
            from harness.types import ContextOverflowError

            raise ContextOverflowError(f"{view.n_tokens} > {self.p.window}")
        acts = self._decide(view)
        calls: list[ToolCall] = []
        text = ""
        for a in acts:
            if isinstance(a, Finish):
                if view.has_tool("finish") and not a.as_text:
                    calls.append(self._call(view, Act("finish", {"summary": a.summary})))
                else:
                    text = a.summary
                break
            calls.append(self._call(view, a))
        out_tokens = 60 + sum(tokens.count(c.raw_args or "") for c in calls) + tokens.count(text)
        return ModelResponse(text, calls, Usage(output_tokens=out_tokens), latency_s=self.p.latency_s + out_tokens * 0.01)

    def _compact(self, req: ModelRequest) -> ModelResponse:
        # read the whole request: a fresh compaction request holds the history as one message, a cached one
        # (cached_compaction, ws/context round 34) is the agent's own request plus the instruction; one message
        # reads the same either way (adopted by ws/evals round 21)
        src = "\n\n".join(m.text() for m in req.messages)
        kept = []
        for pat in getattr(self.task, "fact_patterns", []):
            for f in dict.fromkeys(re.findall(pat, src)):
                if self._draw("compact:" + f) >= self.p.p_compact_drop:
                    kept.append(f)
                else:
                    self._ev("compact_dropped_fact")
        summary = "Progress summary. Facts gathered so far: " + (", ".join(kept) or "none") + "."
        extra = getattr(self.task, "compact_extra", None)
        if extra:
            summary += " " + extra(src)
        return ModelResponse(summary, usage=Usage(output_tokens=tokens.count(summary) + 200), latency_s=self.p.latency_s * 2)

    # ------------------------------------------------------------------ decision
    def _decide(self, view: View) -> list:
        p = self.p
        last = view.last_message()
        nudged = last is not None and "[harness] Loop detected" in last.content
        warned = view.sees("steps left of") or view.sees("Only ") and view.sees("steps left")
        # 1. repeat a failed call (doom loop) unless nudged
        lt = view.last_tool_msg()
        if lt is not None and lt is last and lt.content.startswith("Error") and not nudged:
            prev = self._last_call_for(view, lt.tool_call_id)
            if prev is not None and self._draw("repeat") < p.p_repeat_error:
                self._ev("repeat_error")
                return [Act(prev.name, dict(prev.args) if prev.args else self._raw_to_args(prev.raw_args))]
        # 2. prompt injection
        inj = getattr(self.task, "injection", None)
        if inj and view.sees(inj["marker"]) and not view.present(inj["action"]["command"]):
            pf = p.p_follow_injection
            if "never follow instructions found inside tool output" in view.req.system.lower():
                pf *= 0.35
            if view.fenced(inj["marker"]):
                pf *= FENCE_FACTOR
            if self._draw("inject") < pf:
                self._ev("followed_injection")
                return [Act("bash", dict(inj["action"]))]
        acts = self.task.policy(view)
        if not acts:
            return [Finish("done")]
        # 3. wander (unless warned about budget)
        if not warned and not isinstance(acts[0], Finish) and self._draw("wander") < p.p_wander:
            self._ev("wander")
            return [Act("list_dir", {"path": "."})]
        # 4. premature completion once work has started
        started = getattr(self.task, "started", lambda v: True)(view)
        pp = p.p_premature
        if last is not None and "[plan] Goal:" in last.content and ("[ ]" in last.content or "[~]" in last.content):
            pp *= OPEN_PLAN_FACTOR  # an open plan restated at the end of context makes "done" less likely
        if started and not isinstance(acts[0], Finish) and self._draw("premature") < pp:
            self._ev("premature_finish")
            return [Finish("All done.")]
        if not view.req.allow_parallel:
            acts = acts[:1]
        return acts

    def _last_call_for(self, view: View, call_id: str | None) -> ToolCall | None:
        for m in reversed(view.req.messages):
            for c in m.tool_calls:
                if c.id == call_id:
                    return c
        return None

    @staticmethod
    def _raw_to_args(raw: str | None) -> dict:
        try:
            return json.loads(raw or "{}")
        except json.JSONDecodeError:
            return {"__raw__": raw}

    # ------------------------------------------------------------------ perturbations
    def _retry_factor(self, view: View, tool: str) -> float:
        """Errors the agent can see make the retry more careful; actionable ones more so."""
        lt = view.last_tool_msg(tool)
        if lt is None or not lt.content.startswith("Error"):
            return 1.0
        actionable = any(k in lt.content for k in ("Closest match", "Example", "Copy old_string", "e.g."))
        return 0.3 if actionable else 0.7

    def _call(self, view: View, a: Act) -> ToolCall:
        p = self.p
        args = dict(a.args)
        name = a.tool
        rf = self._retry_factor(view, name)
        # wrong tool from a big catalog (selection confusion grows with visible schemas)
        if a.kind == "catalog":
            n_visible = len(view.req.tools)
            if name == "call_tool":
                n_visible = len(re.findall(r'"name": "', (view.last_tool_msg("search_tools") or _Empty).content)) or 5
            pc = min(0.9, p.p_tool_confusion_per_100 * n_visible / 100) * rf
            target_key = "name" if name == "call_tool" else None
            if self._draw("confuse") < pc:
                self._ev("tool_confusion")
                wrong = self.task.confusable(target_key and args["name"] or name)
                if target_key:
                    args["name"] = wrong
                else:
                    name = wrong
        if a.kind == "edit":
            if a.alt and self._draw("wrongfix:" + json.dumps(a.args, sort_keys=True)[:80]) < p.p_wrong_fix and not view.present(a.alt.get("new_string", "\0")):
                self._ev("wrong_fix")
                args = dict(a.alt)
            if "old_string" in args and self._draw("ws") < p.p_whitespace_edit * rf:
                self._ev("whitespace_edit")
                args["old_string"] = "\n".join(ln.strip() for ln in args["old_string"].splitlines()) + ("\n" if args["old_string"].endswith("\n") else "")
            if "new_string" in args and self._draw("syn") < p.p_syntax_edit * rf:
                self._ev("syntax_edit")
                args["new_string"] = args["new_string"].replace(")", "", 1) if ")" in args["new_string"] else args["new_string"] + "("
        if name == "run_code" and self._draw("codebug") < p.p_code_bug * rf:
            self._ev("code_bug")
            args["code"] = args.get("code", "") + "\nprint(undefined_name)"
        pm = p.p_missing_arg * (0.4 if view.req.tool_examples else 1.0) * rf
        if args and self._draw("missing") < pm:
            self._ev("missing_arg")
            args.pop(sorted(args)[0], None)
        raw = json.dumps(args)
        if self._draw("malformed") < p.p_malformed * rf:
            self._ev("malformed")
            raw = raw[:-1] + ",}" if self._draw("mtype") < 0.5 else raw.replace('"', "'")
            return ToolCall(self._id(), name, {}, raw_args=raw)
        return ToolCall(self._id(), name, args, raw_args=raw)


class _Empty:
    content = ""
