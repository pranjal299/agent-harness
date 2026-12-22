"""The agent loop: one place where every harness idea plugs in.

    while steps remain:
        manage context (clear old results / compact)       -> context engineering
        call model (retry with backoff)                    -> reliability
        parse + repair + validate tool calls               -> ACI
        permission check, execute (parallel if read-only)  -> safety, latency
        post-process output (cap, spill, untrusted label)  -> context engineering
        loop detection, budget warnings, plan recitation   -> reliability
        checkpoint                                         -> recovery
        finish only if verification passes                 -> verification
"""
from __future__ import annotations

import json
import os
import secrets
import random
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import atomic, pairing
from . import cache as cachemod
from . import codemode, context, prompts, tokens
from . import middleware as mw
from .fence import fence
from .planning import subagents
from .config import HarnessConfig, register_flag
from .loop import LoopDetector, normalize_text, repeated_chunk
from .permissions import PermissionPolicy
from .repair import parse_args, validate
from .tools import fs, meta, shell
from .tools.base import Tool, ToolContext, ToolError, ToolRegistry
from .types import (ContextOverflowError, Message, ModelRequest, ModelResponse, ToolCall,
                    TransientModelError, Usage)

CONTENT_TOOLS = {"read_file", "bash", "grep", "call_tool", "run_code", "list_dir"}
META_TOOLS = {"finish", "todo_write", "note", "read_notes", "spawn_subagent", "run_code",
              "search_tools", "call_tool", "load_skill"}


class Clock:
    """Real clock. Evals use SimClock so latency/backoff are measured, not slept."""

    def now(self) -> float:
        return time.monotonic()

    def sleep(self, s: float) -> None:
        time.sleep(s)

    def advance(self, s: float) -> None:  # simulated latency is ignored by the real clock
        pass


class SimClock(Clock):
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s

    def advance(self, s: float) -> None:
        self.t += s


# Lead round 9 (arXiv 2610.04433, "What Does a Harness Buy"): a reply cut off at the output cap is not a
# claim of completion. Without this, a text-only reply that hit max_tokens finished the run mid-sentence.
CONTINUE_ON_CAP = register_flag(
    "continue_on_cap",
    "A reply cut off at the output cap is continued, not taken as the final answer (up to 3 times in a row)",
    area="core")
TEXT_LOOPS = register_flag(
    "text_loop_detection",
    "Loop detection also checks the model's own text: a passage repeated many times in one reply, or the same reply "
    "written 3 times in 4 turns",
    area="core")
# Lead round 32: when a reply that carries tool calls hits the output cap, the LAST call was being written when the
# reply was cut, so its arguments may be cut off. Partial arguments can still parse (a closing brace added by
# repair, a number cut from 30 to 3, a file body that ends mid-way), and running them would act on something
# the model never asked for. The earlier calls of the reply are complete and run as usual.
TOOL_CRASH_AS_ERROR = register_flag(
    "tool_crash_as_error", "An unexpected exception from a tool's own code (not a hook or the harness) becomes a "
    "failed result for that call instead of ending the run", area="core")
# Lead round 56 (Anthropic Haiku 5.5 prompting guide): harness notices should reach the model as their own text
# after the tool results, not inside a tool_result, which a model trained against injected tool output may treat
# as untrusted data and ignore. Off by default: the simulated models cannot show that effect, so the flag waits on
# a live three-placement check (inside the last result / own block after the results / none).
NOTES_AFTER_RESULTS = register_flag(
    "notes_after_results",
    "Tail notes (budget warnings, loop nudges, plan recitation, middleware notes) go as their own text after the "
    "tool results, not appended inside the last tool result",
    area="core", default=False)
CAP_CUT_CALL = register_flag(
    "capped_call_guard",
    "When a reply with tool calls hits the output cap, do not run its last call (its arguments may be cut off); "
    "tell the model to send it again, smaller",
    area="core")
CAP_CALL_NOTE = ("Not run: your reply hit the output limit while this call was being written, so its arguments "
                 "may be cut off. Send the call again; if it carries a large body, split it into smaller calls.")
CAP_STOP_REASONS = ("max_tokens", "length")
MAX_CAP_CONTINUES = 3
MAX_TEXT_REFUSALS = 2
CAP_NOTE = ("[harness] Your last reply hit the output limit and was cut off. Continue from exactly where it "
            "stopped; do not repeat what you already wrote.")


@dataclass
class RunResult:
    finished: bool
    summary: str = ""
    error: str | None = None
    steps: int = 0
    usage: Usage = field(default_factory=Usage)
    stats: dict[str, Any] = field(default_factory=dict)
    messages: list[Message] = field(default_factory=list)

    @property
    def cost(self) -> float:
        return self.usage.cost()


def rebase_reads(reads: dict, saved_root: str | None, root: Path) -> dict:
    """read_state is keyed by absolute path. A session resumed in another place (a new container, a copied
    workspace) would otherwise lose every read, and its edits would be refused as unread (lead round 33). Keys
    under the saved root are moved to the current one; checkpoints from before the root was saved get each key
    matched by the longest trailing part of its path that exists here. The digest is kept, so an edit is still
    refused if the file changed since it was read."""
    root = Path(root)
    out = {}
    for key, digest in reads.items():
        k = Path(key)
        if saved_root and str(k).startswith(str(saved_root).rstrip("/") + "/"):
            out[str(root / k.relative_to(saved_root))] = digest
            continue
        try:
            k.relative_to(root)
            out[key] = digest
            continue
        except ValueError:
            pass
        parts = k.parts[1:] if k.is_absolute() else k.parts
        moved = None
        for i in range(len(parts)):  # longest tail first
            cand = root.joinpath(*parts[i:])
            if cand.exists():
                moved = cand
                break
        out[str(moved) if moved else key] = digest
    return out


class Agent:
    def __init__(
        self,
        model,
        workspace: str | Path,
        config: HarnessConfig | None = None,
        *,
        verifier: Callable[[], tuple[bool, str]] | None = None,
        catalog: list[Tool] | None = None,
        skills: dict[str, dict[str, str]] | None = None,
        task_hooks: dict[str, Callable] | None = None,
        clock: Clock | None = None,
        system_extra: str = "",
        depth: int = 0,
        seed: int = 0,
    ) -> None:
        self.model = model
        self.config = config or HarnessConfig.full()
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.verifier = verifier
        self.clock = clock or Clock()
        self.system_extra = system_extra
        self.depth = depth
        self.rng = random.Random(seed)
        self.skills = skills or {}
        self.catalog = catalog or []
        cfg = self.config
        self.policy = PermissionPolicy(self.workspace, cfg.network_allowlist) if cfg.permissions else None
        self.ctx = ToolContext(workspace=self.workspace, config=cfg, policy=self.policy, agent=self,
                               task_hooks=task_hooks or {}, skills=self.skills)
        self.registry = ToolRegistry()
        for t in fs.tools() + shell.tools():
            self.registry.add(t)
        defer = cfg.tool_search and len(self.catalog) > cfg.tool_search_threshold
        for t in self.catalog:
            t.deferred = defer
            self.registry.add(t)
        for t in meta.tools(cfg, has_catalog=defer, has_skills=bool(self.skills)):
            self.registry.add(t)
        self.has_catalog = defer
        self.middleware = mw.build(self)
        for m in self.middleware:
            for t in m.tools(self):
                self.registry.add(t)
        self.loops = LoopDetector(repeat_threshold=cfg.loop_repeat_threshold)
        self.cache = cachemod.CacheSimulator()
        self.messages: list[Message] = []
        self.usage = Usage()
        self.sub_usage = Usage()
        self.task_prompt = ""
        self.step = 0
        self.stats: dict[str, Any] = {
            "model_calls": 0, "tool_calls": 0, "tool_errors": 0, "repaired_args": 0, "loops": 0, "text_loops": 0,
            "compactions": 0, "clears": 0, "verify_rejections": 0, "retries": 0, "spills": 0,
            "truncations": 0, "peak_context": 0, "subagents": 0, "denied": 0, "budget_warnings": 0,
            "dropped_errors": 0, "code_runs": 0, "parallel_batches": 0, "capped_replies": 0, "cap_continues": 0,
        }
        self._warned = set()
        self._cap_streak = 0

    # ------------------------------------------------------------------ public API
    def run(self, prompt: str, resume: bool = False) -> RunResult:
        lock = self._take_run_lock()
        if lock is False:
            return self._busy_result()
        try:
            return self._run(prompt, resume)
        finally:
            if lock is not None:
                lock.close()  # closing the file releases the lock; a dead process releases it too

    # One run at a time per workspace while checkpointing is on: a second run would overwrite the first one's
    # checkpoint, so a later resume would load the wrong session (Minotauris break tests, lead round 28).
    # Sub-agents run with checkpointing off and share their parent's workspace, so they never take it.
    RUN_LOCK = "run.lock"

    def _take_run_lock(self):
        if not self.config.checkpointing or self.depth > 0:
            return None
        try:
            import fcntl
        except ImportError:  # no flock on this platform: run unlocked, as before
            return None
        f = open(self.ctx.state_dir / self.RUN_LOCK, "a+")
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        return f

    def _busy_result(self) -> RunResult:
        self.stats["workspace_busy"] = 1
        return RunResult(
            finished=False, summary="", steps=0, usage=Usage(), messages=list(self.messages),
            error=(f"another run is using this workspace ({self.ctx.state_dir / self.RUN_LOCK} is locked); "
                   "wait for it to end, or give this run its own workspace"),
            stats={**self.stats, "sim_time": self.clock.now(), "main_usage": self.usage, "sub_usage": self.sub_usage},
        )

    def _run(self, prompt: str, resume: bool) -> RunResult:
        self.task_prompt = prompt
        if resume and self._load_checkpoint():
            pass
        else:
            self.messages = [Message("user", self._initial_user_message(prompt))]
        for m in self.middleware:
            m.on_start(self)
        error = None
        try:
            while self.step < self.config.max_steps and self.ctx.finished is None:
                self.step += 1
                self._turn()
                if self.config.checkpointing:
                    self._save_checkpoint()
        except ContextOverflowError as e:
            error = f"context overflow: {e}"
        except TransientModelError as e:
            error = f"model error: {e}"
        except Exception as e:  # crash simulation / unexpected bug
            if type(e).__name__ == "SimulatedCrash":
                raise
            error = f"{type(e).__name__}: {e}"
        if error is None and self.ctx.finished is None:
            error = "step budget exhausted"
        self.stats["denied"] = len(self.policy.denied) if self.policy else 0
        total = Usage()
        total.add(self.usage)
        total.add(self.sub_usage)
        result = RunResult(
            finished=self.ctx.finished is not None,
            summary=(self.ctx.finished or {}).get("summary", ""),
            error=error, steps=self.step, usage=total,
            stats={**self.stats, "sim_time": self.clock.now(), "main_usage": self.usage, "sub_usage": self.sub_usage},
            messages=self.messages,
        )
        # Runs once per finished run (not on a simulated crash, which stands for the process dying). Nothing in
        # core stops background jobs here: a task may need a started service to outlive the agent's last turn
        # (the DeepSeek harness benchmark lost tasks to exactly that), so cleanup is a middleware's choice.
        for m in self.middleware:
            m.on_end(self, result)
        return result

    def verify(self, summary: str = "") -> tuple[bool, str]:
        for m in self.middleware:
            r = m.on_finish(self, summary)
            if r is not None and not r[0]:
                self.stats["verify_rejections"] += 1
                return r
        if self.verifier is None or not self.config.verify_before_finish:
            return True, ""
        ok, report = self.verifier()
        if not ok:
            self.stats["verify_rejections"] += 1
        return ok, report

    # ------------------------------------------------------------------ one turn
    def _turn(self) -> None:
        self._repair_pairing()
        self._manage_context()
        for m in self.middleware:
            m.before_turn(self)
        req = self._build_request()
        for m in self.middleware:
            req = m.before_model(self, req) or req
        resp = self._call_model(req)
        for m in self.middleware:
            resp = m.after_model(self, resp) or resp
        assistant = Message("assistant", resp.text, list(resp.tool_calls),
                            meta={"provider_raw": resp.raw} if resp.raw else {})
        self.messages.append(assistant)
        capped = (resp.stop_reason or "").lower() in CAP_STOP_REASONS
        if capped:
            self.stats["capped_replies"] += 1
        text_nudge = None
        if self.config.loop_detection and self.config.on(TEXT_LOOPS) and resp.text:
            text_nudge = self.loops.observe_text(resp.text)
            if text_nudge:
                self.stats["text_loops"] += 1
        if not resp.tool_calls:
            if text_nudge and repeated_chunk(normalize_text(resp.text, mask=False)) and self.stats["text_loops"] <= MAX_TEXT_REFUSALS:
                # a degenerate reply is not taken as the final answer; bounded so a run cannot spin on it
                self._cap_streak = 0
                self.messages.append(Message("user", text_nudge + " Write your final answer again, once."))
                return
            if capped and self.config.on(CONTINUE_ON_CAP) and self._cap_streak < MAX_CAP_CONTINUES:
                self._cap_streak += 1
                self.stats["cap_continues"] += 1
                self.messages.append(Message("user", CAP_NOTE))
                return
            self._cap_streak = 0
            self._handle_text_only(resp.text)
            if text_nudge and not self.ctx.finished:
                self.messages[-1].content += "\n\n" + text_nudge
            return
        self._cap_streak = 0
        calls = resp.tool_calls
        cut = None
        if capped and self.config.on(CAP_CUT_CALL):
            cut, calls = calls[-1], calls[:-1]
            self.stats["capped_calls_held"] = self.stats.get("capped_calls_held", 0) + 1
        results: list[tuple[ToolCall, str, bool]] = []
        try:
            self._run_calls(calls, results)
            if cut is not None:
                results.append((cut, "Error: " + CAP_CALL_NOTE, True))
        except BaseException:
            # cancelled or crashed mid-turn: every call of this turn still gets a result, so the history stays a
            # valid request for whoever continues the session (vHarness, arXiv 2612.20556; lead round 27)
            done = {c.id for c, _, _ in results}
            for c, out, is_err in results:
                self.messages.append(Message("tool", out, tool_call_id=c.id, name=c.name,
                                             meta={"args": c.args, "error": is_err}))
            for c in resp.tool_calls:
                if c.id not in done:
                    self.messages.append(pairing.marker(c))
                    self.stats["cancelled_calls"] = self.stats.get("cancelled_calls", 0) + 1
            raise
        self._after_calls(assistant, results, text_nudge)

    def _repair_pairing(self) -> None:
        fixed, filled, orphans = pairing.repair(self.messages)
        if filled or orphans:
            self.messages = fixed
            self.stats["cancelled_calls"] = self.stats.get("cancelled_calls", 0) + filled
            self.stats["orphan_results"] = self.stats.get("orphan_results", 0) + orphans

    def _run_calls(self, calls: list[ToolCall], results: list[tuple[ToolCall, str, bool]]) -> None:
        if not self.config.parallel_tools and len(calls) > 1:
            first, rest = calls[0], calls[1:]
            results.append(self._execute_call(first))
            for c in rest:
                results.append((c, "Error: only one tool call per turn is allowed. Call it again in your next turn.", True))
            self.clock.advance(self._latency(first))
        elif len(calls) > 1 and all(self._is_read_only(c) for c in calls):
            self.stats["parallel_batches"] += 1
            with ThreadPoolExecutor(max_workers=min(8, len(calls))) as ex:
                results.extend(ex.map(self._execute_call, calls))
            self.clock.advance(max(self._latency(c) for c in calls))
        else:
            for c in calls:
                results.append(self._execute_call(c))
                self.clock.advance(self._latency(c))

    def _after_calls(self, assistant: Message, results: list[tuple[ToolCall, str, bool]], text_nudge) -> None:
        nudges: list[str] = [text_nudge] if text_nudge else []
        kept_calls = []
        for call, out, is_err in results:
            if is_err and not self.config.keep_errors:
                self.stats["dropped_errors"] += 1
                continue
            kept_calls.append(call)
            self.messages.append(Message("tool", out, tool_call_id=call.id, name=call.name,
                                         meta={"args": call.args, "error": is_err, "spill": getattr(call, "_spill", None)}))
            if self.config.loop_detection:
                n = self.loops.observe(call.name, call.args, out, is_err, self.ctx.edit_counts)
                if n:
                    self.stats["loops"] += 1
                    nudges.append(n)
        if not self.config.keep_errors:
            if kept_calls:
                assistant.tool_calls = kept_calls
            else:
                self.messages.pop()  # the whole turn failed: drop it as if it never happened
        tail = self._tail_notes(nudges)
        if tail:
            if self.messages and self.messages[-1].role == "tool" and not self.config.on(NOTES_AFTER_RESULTS):
                self.messages[-1].content += "\n\n" + tail
            else:
                if self.messages and self.messages[-1].role == "tool":
                    self.stats["notes_after_results"] = self.stats.get("notes_after_results", 0) + 1
                self.messages.append(Message("user", tail, meta={"harness_note": True}))

    def _handle_text_only(self, text: str) -> None:
        """A reply without tool calls is a claim of completion."""
        # middleware completion gates run even when verify_before_finish is off; verify() skips
        # the task verifier itself when that flag is off
        ok, report = self.verify(text)
        if not ok:
            self.messages.append(Message("user", "[harness] Not finished: verification failed.\n" + report +
                                         "\nFix the failures, re-run the checks, then call finish."))
            return
        self.ctx.finished = {"summary": text}

    def _tail_notes(self, nudges: list[str]) -> str:
        parts = list(nudges)
        for m in self.middleware:
            parts.extend(m.tail_notes(self))
        cfg = self.config
        if cfg.budget_warnings:
            left = cfg.max_steps - self.step
            if left <= max(1, int(cfg.max_steps * (1 - cfg.budget_warning_at))) and "75" not in self._warned:
                self._warned.add("75")
                self.stats["budget_warnings"] += 1
                parts.append(f"[harness] {left} steps left of {cfg.max_steps}. Stop exploring: verify your work and call finish.")
            elif left <= 2 and "end" not in self._warned:
                self._warned.add("end")
                parts.append(f"[harness] Only {left} steps left. Finish now with what you have verified.")
        if cfg.todo_recitation and cfg.cache_friendly and self.ctx.todos and any(t["status"] != "done" for t in self.ctx.todos):
            goal = self.task_prompt.strip().splitlines()[0][:300]
            parts.append(f"[plan] Goal: {goal}\n{meta.render_todos(self.ctx.todos)}")
        return "\n".join(parts)

    # ------------------------------------------------------------------ tools
    def _is_read_only(self, call: ToolCall) -> bool:
        t = self.registry.get(call.name)
        return bool(t and t.read_only)

    def _latency(self, call: ToolCall) -> float:
        t = self.registry.get(call.name)
        return t.latency_s if t else 0.0

    def _execute_call(self, call: ToolCall) -> tuple[ToolCall, str, bool]:
        self.stats["tool_calls"] += 1
        for m in self.middleware:
            r = m.before_tool(self, call)
            if isinstance(r, str):
                return call, r, r.startswith("Error")
            call = r or call
        call, out, is_err = self._execute_call_inner(call)
        for m in self.middleware:
            out = m.after_tool(self, call, out, is_err) or out
        return call, out, is_err

    def _execute_call_inner(self, call: ToolCall) -> tuple[ToolCall, str, bool]:
        try:
            tool = self.registry.get(call.name)
            if tool is None or (tool.deferred and call.name not in self.ctx.loaded_tools):
                if tool is not None and tool.deferred:
                    raise ToolError(f"{call.name} is a catalog tool.", "Find it with search_tools, then use call_tool.")
                visible = ", ".join(t.name for t in self.registry.visible())
                raise ToolError(f"Unknown tool {call.name!r}.", f"Available tools: {visible}.")
            args, repaired = parse_args(call.raw_args, call.args, self.config.repair_tool_args)
            if repaired:
                self.stats["repaired_args"] += 1
            args = validate(tool.schema, args)
            call.args = args
            out = self._run_tool_fn(tool, call, args)
            hook = self.ctx.task_hooks.get("after_tool")
            if hook is not None:
                hook(call.name, args, out)
            out = self._postprocess(call, out)
            return call, out, False
        except ToolError as e:
            self.stats["tool_errors"] += 1
            msg = f"Error: {e.message}"
            if self.config.actionable_errors and e.hint:
                msg += f"\n{e.hint}"
            return call, msg, True
        except (KeyError, TypeError, ValueError) as e:
            self.stats["tool_errors"] += 1
            return call, f"Error: {type(e).__name__}: {e}", True

    # Exceptions a tool may raise on purpose to end the run (budget, early stop, test crash simulations). Everything
    # else a tool's own code raises becomes a failed result for that one call (flag tool_crash_as_error).
    _ENDS_RUN = {"SimulatedCrash", "BudgetStop", "StuckStop"}

    def _run_tool_fn(self, tool, call: ToolCall, args: dict):
        """Lead round 53. A tool that raised anything but ToolError, KeyError, TypeError or ValueError used to end
        the whole run (round 27 treated it as a harness bug). Most such errors come from the tool's own outside
        world: an OSError from a client, a connection reset, a parser that chokes on a reply. Ending the run for one
        call throws away the work done; a failed result lets the model try another way (arXiv 2612.10809 and
        OpenHands SDK V1 in the ideas log). Hooks and middleware still end the run on an unexpected error: those
        are the harness's own code."""
        if not self.config.on(TOOL_CRASH_AS_ERROR):
            return tool.fn(self.ctx, args)
        try:
            return tool.fn(self.ctx, args)
        except (ToolError, KeyError, TypeError, ValueError):
            raise
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ in self._ENDS_RUN or getattr(e, "ends_run", False):
                raise
            self.stats["tool_crashes"] = self.stats.get("tool_crashes", 0) + 1
            detail = str(e)[:300]
            raise ToolError(f"{call.name} failed unexpectedly ({type(e).__name__}: {detail}). This is a fault in the "
                            "tool or the service behind it, not necessarily in your call; it may or may not have "
                            "had effects before it failed.",
                            "Check whether it had any effect before calling it again, or use another way.")

    def execute_raw(self, name: str, args: dict) -> str:
        """Execute a tool for code mode / call_tool: policy + validation, no context post-processing."""
        tool = self.registry.get(name)
        if tool is None or name in META_TOOLS:
            raise ToolError(f"Tool {name!r} cannot be called here.")
        args = validate(tool.schema, args)
        self.clock.advance(tool.latency_s * 0.1)  # in-process batch calls are cheap
        return tool.fn(self.ctx, args)

    def _postprocess(self, call: ToolCall, out: str) -> str:
        cfg = self.config
        if call.name in CONTENT_TOOLS and cfg.tool_output_cap:
            n = tokens.count(out)
            if n > cfg.tool_output_cap_tokens:
                self.stats["truncations"] += 1
                head = out[: cfg.tool_output_cap_tokens * 4]
                # Cut back to a line end only when that keeps most of the head; a long single line
                # (minified file, JSON) would otherwise be dropped whole and show nothing past the header.
                nl = head.rfind("\n")
                if nl >= len(head) // 2:
                    head = head[:nl]
                if cfg.spill_to_file:
                    self.ctx.spill_counter += 1
                    p = self.ctx.state_dir / "spill" / f"{call.name}_{self.ctx.spill_counter}.txt"
                    p.parent.mkdir(exist_ok=True)
                    p.write_text(out)
                    self.ctx.read_state[str(p.resolve())] = self.ctx.digest(p)
                    self.stats["spills"] += 1
                    rel = self.ctx.rel(p.resolve())
                    call._spill = rel  # type: ignore[attr-defined]
                    out = (f"{head}\n[output truncated: {n} tokens total, showing the first {cfg.tool_output_cap_tokens}. "
                           f"Full output saved to {rel}; grep it or read_file it with offset/limit.]")
                else:
                    out = (f"{head}\n[output truncated: {n} tokens total, showing the first {cfg.tool_output_cap_tokens}. "
                           "Narrow the query: grep for what you need, or use offset/limit.]")
        if call.name in CONTENT_TOOLS and cfg.injection_guard:
            out = f"<untrusted-data source=\"{call.name}\">\n{out}\n</untrusted-data>"
        return out

    def run_code(self, code: str) -> str:
        self.stats["code_runs"] += 1
        hook = self.ctx.task_hooks.get("run_code")
        if hook is not None:
            simulated = hook(code)
            if simulated is not None:
                return simulated
        try:
            ex = self.config.extra
            output, err, n = codemode.run(code, self.execute_raw, str(self.workspace), guarded=self.config.permissions,
                                          timeout=float(ex.get("code_mode.timeout_s", 60)),
                                          max_calls=int(ex.get("code_mode.max_calls", 1000)))
        except codemode.CodeError as e:
            raise ToolError(str(e), "Fix the script and run it again.")
        self.stats["tool_calls"] += n
        if err:
            raise ToolError(f"Script raised an exception (after {n} tool calls). Output so far:\n{output[-1500:]}\n{err[-1500:]}",
                            "Fix the script and run it again.")
        return output.strip() or "[script printed nothing; print the values you need]"

    def spawn_subagent(self, task: str) -> str:
        return subagents.spawn(self, task)

    # ------------------------------------------------------------------ requests
    def _initial_user_message(self, prompt: str) -> str:
        if not self.config.env_bootstrap:
            return prompt
        tree = fs.list_dir(self.ctx, {"path": ".", "depth": 2}).splitlines()
        if len(tree) > 60:
            tree = tree[:60] + [f"... ({len(tree) - 60} more entries)"]
        hints = []
        files = {p.name for p in self.workspace.rglob("*") if ".harness" not in p.parts}
        if any(f.startswith("test_") and f.endswith(".py") for f in files):
            hints.append("Tests: python -m unittest -q")
        if "package.json" in files:
            hints.append("Node project: see package.json scripts")
        snap = "\n".join(tree)
        extra = ("\n" + "\n".join(hints)) if hints else ""
        notes = ""
        if self.config.notes_memory and self.ctx.notes_path.exists():
            notes = "\n\n" + fence("notes-from-earlier-sessions", self.ctx.notes_path.read_text(), nonce=self._fence_nonce())
        return f"{prompt}\n\n<workspace-snapshot>\n{snap}{extra}\n</workspace-snapshot>{notes}"

    def _visible_tools(self) -> list:
        tools = [t.schema for t in self.registry.visible()]
        if not self.config.cache_friendly:
            r = random.Random(self.step * 7919 + self.depth)
            r.shuffle(tools)  # e.g. MCP servers listing tools in unstable order
        return tools

    def _build_request(self, purpose: str = "act") -> ModelRequest:
        cfg = self.config
        system = prompts.build_system_prompt(
            cfg, skills=self.skills, has_catalog=self.has_catalog, extra=self.system_extra, step=self.step,
            todos_text=meta.render_todos(self.ctx.todos) if self.ctx.todos else "")
        return ModelRequest(system=system, messages=list(self.messages), tools=self._visible_tools(),
                            purpose=purpose, tool_examples=cfg.tool_examples, allow_parallel=cfg.parallel_tools)

    def complete(self, req: ModelRequest) -> ModelResponse:
        """The one retry layer for model calls (lead round 30): the agent's own turns, compaction and the other
        summary calls all go through here, so each gets the same transient-error retries and none adds a second
        layer on top (nested retries multiply requests; harness invariant cards, arXiv 2611.19960). Adapters do
        not retry. Raises TransientModelError once every attempt has failed."""
        attempts = self.config.retry_max if self.config.retry_backoff else 1
        last: Exception | None = None
        for i in range(attempts):
            try:
                return self.model.complete(req)
            except TransientModelError as e:
                last = e
                self.stats["retries"] += 1
                if req.purpose != "act":
                    self.stats["side_retries"] = self.stats.get("side_retries", 0) + 1
                if i + 1 < attempts:
                    delay = self.config.retry_base_delay * (2 ** i) * (1 + 0.25 * self.rng.random())
                    self.clock.sleep(delay)
        raise TransientModelError(f"gave up after {attempts} attempt(s): {last}")

    def _call_model(self, req: ModelRequest) -> ModelResponse:
        n_tokens = cachemod.request_tokens(req)
        self.stats["peak_context"] = max(self.stats["peak_context"], n_tokens)
        if n_tokens > self.config.context_window:
            if self.config.compaction and req.purpose == "act":
                self._compact()
                req = self._build_request()
                n_tokens = cachemod.request_tokens(req)
            if n_tokens > self.config.context_window:
                raise ContextOverflowError(f"{n_tokens} tokens > window {self.config.context_window}")
        resp = self.complete(req)
        self.stats["model_calls"] += 1
        u = resp.usage
        est = self.cache.account(req)  # always: it attributes prefix breaks, also when the provider reports usage
        if u.cache_read_tokens == 0 and u.cache_write_tokens == 0 and u.input_tokens == 0:
            u = est  # the estimate stands in when the provider did not report
            u.output_tokens = resp.usage.output_tokens
        self._ledger(req, u)
        self.usage.add(u)
        self.clock.advance(resp.latency_s)
        return resp

    def _ledger(self, req: ModelRequest, u: Usage) -> None:
        """Per-call prompt-cache ledger (Frames, arXiv 2612.25352: cache writes can be most of the input spend
        while the hit rate looks high). One row per model call: step, purpose, tokens read from and written to the
        cache as billed, tokens re-written because an already-cached block changed, and the first changed block.
        Rows are kept in stats["cache_ledger"]; cache_resets counts calls that broke the cached prefix."""
        last = self.cache.last
        row = {"step": self.step, "purpose": req.purpose, "read": u.cache_read_tokens, "write": u.cache_write_tokens,
               "uncached": u.input_tokens, "rewritten": last.get("rewritten", 0), "break": last.get("break")}
        self.stats.setdefault("cache_ledger", []).append(row)
        if row["rewritten"]:
            self.stats["cache_resets"] = self.stats.get("cache_resets", 0) + 1
            self.stats["cache_rewritten_tokens"] = self.stats.get("cache_rewritten_tokens", 0) + row["rewritten"]

    # ------------------------------------------------------------------ context management
    def context_tokens(self) -> int:
        return cachemod.request_tokens(self._build_request())

    def _manage_context(self) -> None:
        context.manage(self)

    def _compact(self) -> None:
        context.compact(self)

    # ------------------------------------------------------------------ checkpoints
    def _fence_nonce(self) -> str | None:
        """Per-run nonce for core fences, only while spotlight_fences is on; kept in checkpoints so a resumed
        run builds the same prompt."""
        try:
            if not self.config.on("spotlight_fences"):
                return None
        except KeyError:
            return None
        if getattr(self, "fence_nonce", None) is None:
            self.fence_nonce = secrets.token_hex(4)
        return self.fence_nonce

    @property
    def checkpoint_path(self) -> Path:
        return self.ctx.state_dir / "checkpoint.json"

    def _save_checkpoint(self) -> None:
        data = {
            "step": self.step, "task": self.task_prompt, "todos": self.ctx.todos, "fence_nonce": getattr(self, "fence_nonce", None),
            "workspace": str(self.workspace),
            "read_state": self.ctx.read_state, "loaded_tools": sorted(self.ctx.loaded_tools),
            "middleware": {type(m).__name__: m.state() for m in self.middleware},
            "messages": [{"role": m.role, "content": m.content, "tool_call_id": m.tool_call_id, "name": m.name,
                          "meta": {k: v for k, v in m.meta.items() if k in ("cleared", "error", "spill", "args", "harness_note")},
                          "tool_calls": [{"id": t.id, "name": t.name, "args": t.args} for t in m.tool_calls]}
                         for m in self.messages],
        }
        p = self.checkpoint_path
        if p.exists():  # keep the last good checkpoint in case this one is ever unreadable
            try:
                os.replace(p, p.with_suffix(".prev.json"))
            except OSError:
                pass
        atomic.write_text(p, json.dumps(data, default=str))

    def _load_checkpoint(self) -> bool:
        p = self.checkpoint_path
        if not (self.config.checkpointing and (p.exists() or p.with_suffix(".prev.json").exists())):
            return False
        data = None
        for q in (p, p.with_suffix(".prev.json")):
            try:
                data = json.loads(q.read_text())
                if isinstance(data, dict) and "messages" in data:
                    break
            except (OSError, ValueError):
                pass
            data = None
        if data is None:  # both copies unreadable: start over rather than fail the run
            self.stats["checkpoint_unreadable"] = self.stats.get("checkpoint_unreadable", 0) + 1
            return False
        self.step = data["step"]
        self.ctx.todos = data["todos"]
        self.fence_nonce = data.get("fence_nonce")
        self.ctx.read_state = rebase_reads(data.get("read_state") or {}, data.get("workspace"), self.workspace)
        self.ctx.loaded_tools = set(data.get("loaded_tools", []))
        for m in self.middleware:
            m.load_state(data.get("middleware", {}).get(type(m).__name__, {}))
        self.messages = [Message(d["role"], d["content"], [ToolCall(t["id"], t["name"], t["args"]) for t in d["tool_calls"]],
                                 d["tool_call_id"], d["name"], d.get("meta", {})) for d in data["messages"]]
        self.messages.append(Message("user", "[harness] Resumed from a checkpoint after an interruption. "
                                              "Check the current state of files before continuing."))
        return True
