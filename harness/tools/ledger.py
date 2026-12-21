"""Effect ledger: calls with outside effects are not repeated by accident.

Idea from the research log (durable agent workflows need idempotency before checkpoints;
pydantic's at-most-once tools): a checkpoint is written after a turn, so a crash between a tool's
side effect and that checkpoint makes the resumed (or restarted) run repeat the call: a second
invoice, a second email. The same happens when a model simply issues the same send twice.

For every tool that can change something outside the workspace (MCP tools and catalog tools
that are not read-only), the ledger appends to .harness/effects.jsonl, fsynced, before and
after the call:

    requested  -> the call started
    confirmed  -> it returned; the result is kept
    failed     -> it raised a tool error, so a retry is fine

On a call with the same tool and arguments (the idempotency key) in the same task:

    confirmed -> not sent again; the earlier result comes back with a note
    requested -> the outcome is unknown (the process died mid-call): refused once with a note to
                 check whether it took effect; an identical call after that note goes through

The ledger is scoped to the task prompt, expires after `effect_ledger.ttl_s` (6 h), and is
cleared once the run finishes, so the same request next week is not blocked. Tools a trusted MCP
server marks idempotentHint, names in `effect_ledger.exempt`, and harness tools marked `workspace_only` (they
change only workspace files and check the state themselves, like undo_edit) are skipped.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("effect_ledger", "Keep a durable ledger of calls with outside effects (MCP and catalog tools) "
                     "so a crash-restart or a repeated call does not send the same thing twice", area="tools")


def guarded(tool, cfg) -> bool:
    if tool.read_only or tool.name in set(cfg.extra.get("effect_ledger.exempt", [])):
        return False
    if getattr(tool, "workspace_only", False):  # changes only the workspace and checks its own state (undo_edit)
        return False
    if getattr(tool, "idempotent", False) and getattr(tool, "trusted_server", False):
        return False
    return bool(getattr(tool, "external", False) or tool.deferred)


def effect_key(name: str, args: dict[str, Any]) -> str:
    return hashlib.sha1((name + "\0" + json.dumps(args, sort_keys=True, default=str)).encode()).hexdigest()[:16]


@register(FLAG)
class EffectLedger(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.entries: dict[str, dict[str, Any]] = {}
        self.warned: set[str] = set()
        self.scope = ""

    @property
    def path(self):
        return self.agent.ctx.state_dir / "effects.jsonl"

    def _append(self, rec: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def _load(self) -> None:
        if not self.path.exists():
            return
        ttl = float(self.agent.config.extra.get("effect_ledger.ttl_s", 6 * 3600))
        now = time.time()
        recs = []
        for line in self.path.read_text().splitlines():
            try:
                recs.append(json.loads(line))
            except ValueError:
                continue  # a torn last line from a crash mid-write
        if recs and recs[-1].get("status") == "finished":
            self.path.unlink()
            return
        for r in recs:
            if r.get("scope") != self.scope or now - r.get("t", 0) > ttl or "key" not in r:
                continue
            self.entries[r["key"]] = r

    def on_start(self, agent) -> None:
        self.scope = hashlib.sha1((agent.task_prompt or "").encode()).hexdigest()[:12]
        self._load()
        self._wrap_all(agent)

    def _wrap_all(self, agent) -> None:
        """Wrap guarded tools; also picks up tools added later (an MCP server's list changed)."""
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_ledger_owner", None) is not self and guarded(t, agent.config):
                orig = getattr(t, "_ledger_orig", t.fn)
                t._ledger_orig, t._ledger_owner = orig, self
                t.fn = self._wrap(t.name, orig)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def confirmed(self, name: str, args: dict[str, Any]) -> bool:
        """True when a call with this tool and these arguments already went through in this task."""
        prev = self.entries.get(effect_key(name, args))
        return bool(prev and prev["status"] == "confirmed")

    def _wrap(self, name, orig):
        def fn(ctx, args):
            return self._guard(name, orig, ctx, args)
        return fn

    def _guard(self, name, orig, ctx, args):
        st = self.agent.stats
        key = effect_key(name, args)
        prev = self.entries.get(key)
        if prev and prev["status"] == "confirmed":
            st["effect_dedup"] = st.get("effect_dedup", 0) + 1
            return (f"[harness] {name} already ran with these exact arguments earlier in this task, and it "
                    f"is not safe to repeat, so it was not run again. Earlier result:\n{prev.get('result', '')}")
        if prev and prev["status"] == "requested" and key not in self.warned:
            self.warned.add(key)
            st["effect_unknown"] = st.get("effect_unknown", 0) + 1
            raise ToolError(f"{name} was started with these exact arguments before an interruption, and "
                            "whether it took effect is unknown.",
                            "Check whether it already happened (look the record up) before calling it again. "
                            "Calling it again with the same arguments will run it.")
        rec = {"key": key, "scope": self.scope, "tool": name, "t": time.time()}
        self._append({**rec, "status": "requested"})
        self.entries[key] = {**rec, "status": "requested"}
        try:
            out = orig(ctx, args)
        except ToolError:
            self._append({**rec, "status": "failed"})
            self.entries.pop(key, None)
            raise
        res = out if isinstance(out, str) else json.dumps(out, default=str)
        done = {**rec, "status": "confirmed", "result": res[:4000]}
        self._append(done)
        self.entries[key] = done
        return out

    def on_finish(self, agent, summary):
        if self.entries:
            self._append({"status": "finished", "scope": self.scope, "t": time.time()})
        return None

    def state(self) -> dict[str, Any]:
        return {"guarded_calls": sum(1 for e in self.entries.values() if e["status"] == "confirmed")}
