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
import random
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import cache as cachemod
from . import codemode, prompts, tokens
from .config import HarnessConfig
from .loop import LoopDetector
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
        self.loops = LoopDetector(repeat_threshold=cfg.loop_repeat_threshold)
        self.cache = cachemod.CacheSimulator()
        self.messages: list[Message] = []
        self.usage = Usage()
        self.sub_usage = Usage()
        self.task_prompt = ""
        self.step = 0
        self.stats: dict[str, Any] = {
            "model_calls": 0, "tool_calls": 0, "tool_errors": 0, "repaired_args": 0, "loops": 0,
            "compactions": 0, "clears": 0, "verify_rejections": 0, "retries": 0, "spills": 0,
            "truncations": 0, "peak_context": 0, "subagents": 0, "denied": 0, "budget_warnings": 0,
            "dropped_errors": 0, "code_runs": 0, "parallel_batches": 0,
        }
        self._warned = set()

    # ------------------------------------------------------------------ public API
    def run(self, prompt: str, resume: bool = False) -> RunResult:
        self.task_prompt = prompt
        if resume and self._load_checkpoint():
            pass
        else:
            self.messages = [Message("user", self._initial_user_message(prompt))]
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
        return RunResult(
            finished=self.ctx.finished is not None,
            summary=(self.ctx.finished or {}).get("summary", ""),
            error=error, steps=self.step, usage=total,
            stats={**self.stats, "sim_time": self.clock.now(), "main_usage": self.usage, "sub_usage": self.sub_usage},
            messages=self.messages,
        )

    def verify(self) -> tuple[bool, str]:
        if self.verifier is None:
            return True, ""
        ok, report = self.verifier()
        if not ok:
            self.stats["verify_rejections"] += 1
        return ok, report

    # ------------------------------------------------------------------ one turn
    def _turn(self) -> None:
        self._manage_context()
        req = self._build_request()
        resp = self._call_model(req)
        assistant = Message("assistant", resp.text, list(resp.tool_calls))
        self.messages.append(assistant)
        if not resp.tool_calls:
            self._handle_text_only(resp.text)
            return
        calls = resp.tool_calls
        results: list[tuple[ToolCall, str, bool]] = []
        if not self.config.parallel_tools and len(calls) > 1:
            first, rest = calls[0], calls[1:]
            results.append(self._execute_call(first))
            for c in rest:
                results.append((c, "Error: only one tool call per turn is allowed. Call it again in your next turn.", True))
            self.clock.advance(self._latency(first))
        elif len(calls) > 1 and all(self._is_read_only(c) for c in calls):
            self.stats["parallel_batches"] += 1
            with ThreadPoolExecutor(max_workers=min(8, len(calls))) as ex:
                results = list(ex.map(self._execute_call, calls))
            self.clock.advance(max(self._latency(c) for c in calls))
        else:
            for c in calls:
                results.append(self._execute_call(c))
                self.clock.advance(self._latency(c))
        nudges: list[str] = []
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
            if self.messages and self.messages[-1].role == "tool":
                self.messages[-1].content += "\n\n" + tail
            else:
                self.messages.append(Message("user", tail))

    def _handle_text_only(self, text: str) -> None:
        """A reply without tool calls is a claim of completion."""
        if self.config.verify_before_finish:
            ok, report = self.verify()
            if not ok:
                self.messages.append(Message("user", "[harness] Not finished: verification failed.\n" + report +
                                             "\nFix the failures, re-run the checks, then call finish."))
                return
        self.ctx.finished = {"summary": text}

    def _tail_notes(self, nudges: list[str]) -> str:
        parts = list(nudges)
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
            out = tool.fn(self.ctx, args)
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
                head = head[: head.rfind("\n")] if "\n" in head else head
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
            output, err, n = codemode.run(code, self.execute_raw, str(self.workspace), guarded=self.config.permissions)
        except codemode.CodeError as e:
            raise ToolError(str(e), "Fix the script and run it again.")
        self.stats["tool_calls"] += n
        if err:
            raise ToolError(f"Script raised an exception (after {n} tool calls). Output so far:\n{output[-1500:]}\n{err[-1500:]}",
                            "Fix the script and run it again.")
        return output.strip() or "[script printed nothing; print the values you need]"

    def spawn_subagent(self, task: str) -> str:
        if self.depth >= 1:
            raise ToolError("Sub-agents cannot spawn further sub-agents.")
        self.stats["subagents"] += 1
        cfg = self.config.without("subagents", "verify_before_finish", "checkpointing")
        cfg.max_steps = self.config.subagent_max_steps
        child = Agent(self.model, self.workspace, cfg, catalog=self.catalog, skills=self.skills,
                      task_hooks=self.ctx.task_hooks, clock=self.clock, depth=self.depth + 1,
                      seed=self.rng.randint(0, 10**9))
        child.ctx.read_state = dict(self.ctx.read_state)
        limit_words = self.config.subagent_summary_tokens * 3 // 4
        res = child.run(f"{task}\n\nWhen done, call finish with a summary of at most {limit_words} words that "
                        "contains everything the caller needs (exact values, paths, names). Do not modify files unless the task says so.")
        self.sub_usage.add(res.usage)
        self.ctx.read_state.update(child.ctx.read_state)
        summary = res.summary if res.finished else f"[sub-agent did not finish: {res.error}] {res.summary}"
        max_chars = self.config.subagent_summary_tokens * 4
        return summary[:max_chars] + (" [summary truncated]" if len(summary) > max_chars else "")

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
        return f"{prompt}\n\n<workspace-snapshot>\n{snap}{extra}\n</workspace-snapshot>"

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
        attempts = self.config.retry_max if self.config.retry_backoff else 1
        last: Exception | None = None
        for i in range(attempts):
            try:
                resp = self.model.complete(req)
                break
            except TransientModelError as e:
                last = e
                self.stats["retries"] += 1
                if i + 1 < attempts:
                    delay = self.config.retry_base_delay * (2 ** i) * (1 + 0.25 * self.rng.random())
                    self.clock.sleep(delay)
        else:
            raise TransientModelError(f"gave up after {attempts} attempt(s): {last}")
        self.stats["model_calls"] += 1
        u = resp.usage
        if u.cache_read_tokens == 0 and u.cache_write_tokens == 0 and u.input_tokens == 0:
            u = self.cache.account(req)  # estimate when the provider did not report
            u.output_tokens = resp.usage.output_tokens
        self.usage.add(u)
        self.clock.advance(resp.latency_s)
        return resp

    # ------------------------------------------------------------------ context management
    def context_tokens(self) -> int:
        return cachemod.request_tokens(self._build_request())

    def _manage_context(self) -> None:
        cfg = self.config
        n = self.context_tokens()
        if cfg.compaction and n > cfg.compaction_trigger * cfg.context_window:
            self._compact()
            return
        if cfg.clear_old_tool_results and n > cfg.clear_trigger_tokens:
            self._clear_old_results()

    def _clear_old_results(self) -> None:
        tool_idx = [i for i, m in enumerate(self.messages) if m.role == "tool"]
        cleared = 0
        for i in tool_idx[: -self.config.clear_keep_last or None]:
            m = self.messages[i]
            if m.meta.get("cleared") or tokens.count(m.content) < 100:
                continue
            args = json.dumps(m.meta.get("args", {}), sort_keys=True)[:160]
            where = f" Full output was saved to {m.meta['spill']}." if m.meta.get("spill") else ""
            m.content = f"[cleared to save context: output of {m.name}({args}).{where} Re-run the call if you need it again.]"
            m.meta["cleared"] = True
            cleared += 1
        if cleared:
            self.stats["clears"] += 1

    def _compact(self) -> None:
        self.stats["compactions"] += 1
        history = "\n\n".join(f"[{m.role}{':' + m.name if m.name else ''}] {m.text()}" for m in self.messages)
        req = ModelRequest(system=prompts.COMPACT_SYSTEM, messages=[Message("user", history)], tools=[],
                           purpose="compact", max_tokens=4000)
        # The summary call itself can be too large; keep its input to the window.
        budget = int(self.config.context_window * 0.9) * 4
        if len(history) > budget:
            req.messages = [Message("user", history[-budget:])]
        resp = self.model.complete(req)
        u = self.cache.account(req)
        u.output_tokens = resp.usage.output_tokens
        self.usage.add(u)
        self.cache.reset()
        keep = self.config.compaction_keep_last
        tail_start = max(1, len(self.messages) - keep)
        while tail_start < len(self.messages) and self.messages[tail_start].role != "assistant":
            tail_start += 1
        tail = self.messages[tail_start:]
        recent_files = list(dict.fromkeys(reversed([m.meta.get("args", {}).get("path") for m in self.messages
                                                    if m.name == "read_file" and m.meta.get("args")])))[:5]
        parts = [self._initial_user_message(self.task_prompt), "[harness] Earlier context was compacted. Summary of work so far:", resp.text]
        if self.ctx.todos:
            parts.append("Todo list:\n" + meta.render_todos(self.ctx.todos))
        if self.config.notes_memory and self.ctx.notes_path.exists():
            parts.append("Your notes:\n" + self.ctx.notes_path.read_text())
        if recent_files:
            parts.append("Recently read files: " + ", ".join(p for p in recent_files if p))
        self.messages = [Message("user", "\n\n".join(parts))] + tail

    # ------------------------------------------------------------------ checkpoints
    @property
    def checkpoint_path(self) -> Path:
        return self.ctx.state_dir / "checkpoint.json"

    def _save_checkpoint(self) -> None:
        data = {
            "step": self.step, "task": self.task_prompt, "todos": self.ctx.todos,
            "read_state": self.ctx.read_state, "loaded_tools": sorted(self.ctx.loaded_tools),
            "messages": [{"role": m.role, "content": m.content, "tool_call_id": m.tool_call_id, "name": m.name,
                          "meta": {k: v for k, v in m.meta.items() if k in ("cleared", "error", "spill", "args")},
                          "tool_calls": [{"id": t.id, "name": t.name, "args": t.args} for t in m.tool_calls]}
                         for m in self.messages],
        }
        tmp = self.checkpoint_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, default=str))
        tmp.replace(self.checkpoint_path)

    def _load_checkpoint(self) -> bool:
        p = self.checkpoint_path
        if not (self.config.checkpointing and p.exists()):
            return False
        data = json.loads(p.read_text())
        self.step = data["step"]
        self.ctx.todos = data["todos"]
        self.ctx.read_state = data["read_state"]
        self.ctx.loaded_tools = set(data.get("loaded_tools", []))
        self.messages = [Message(d["role"], d["content"], [ToolCall(t["id"], t["name"], t["args"]) for t in d["tool_calls"]],
                                 d["tool_call_id"], d["name"], d.get("meta", {})) for d in data["messages"]]
        self.messages.append(Message("user", "[harness] Resumed from a checkpoint after an interruption. "
                                              "Check the current state of files before continuing."))
        return True
