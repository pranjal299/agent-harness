"""Operator tool hooks: commands that run before and after tool calls, and that fail closed (flag tool_hooks, round 76).

Claude Code and Codex CLI let the person running the agent attach their own commands to tool calls: a
guard that refuses `git push --force`, a formatter or linter after every edit, a secret scanner on what a
tool returns. The harness had no such seam; every check had to be Python inside the harness. This adds one,
with the failure rule the ideas log points at (Codex hooks, rust-v0.173.0): a guard that crashes, hangs or
prints garbage must not quietly let the call through. In Codex the default for a failing hook is "continue",
which makes every guard fail open on a bug; here a before-hook that fails blocks the call unless its config
says `"on_failure": "continue"`.

Configuration lives only in the harness config, never in the workspace, so the model cannot write itself a
hook or remove one:

    cfg.extra["tool_hooks"] = [
        {"name": "no-force-push", "event": "before", "tools": "bash",
         "command": ["python3", "/etc/agent/guard.py"], "timeout_s": 10},
        {"name": "ruff", "event": "after", "tools": ["edit_file", "write_file", "apply_patch"],
         "command": "ruff check --quiet {path}"},
    ]

`tools` is a glob or list of globs (default "*"). `command` is a list, or a string split like a shell line
(no shell is run); `{path}` in it becomes the call's path argument, and a hook whose command names `{path}`
is skipped for calls that have none. The hook gets one JSON object on stdin:
{"event", "tool", "args", "call_id", "workspace"} and, after a call, "output" and "is_error". It runs in the
workspace, in its own process group, killed with that group at its timeout (default 10 s).

Before a call:
  exit 0, no output                 allow
  exit 0, JSON {"decision": "deny", "reason": ...}   refuse; {"args": {...}} replaces the arguments
                                    (checked against the tool's schema again before the call runs)
  exit 2                            refuse, with stderr as the reason (Claude Code's convention)
  anything else                     the hook failed (other exit code, timeout, unparsable JSON, cannot start):
                                    on_failure "block" (default) refuses the call, "continue" lets it run
A refusal comes back to the model as "Error: Blocked by tool policy: ...", so denial_escalation and the error
classes count it like any other policy refusal. The first refusal ends the chain; a later hook cannot undo it.

After a call:
  exit 0                            stdout, if any, is added under the result as "[hook NAME] ..."
  exit 2                            stderr is added the same way (a linter's complaints, say)
  failure                           on_failure "continue" (default) adds a one-line note that the hook failed;
                                    "block" withholds the result (for a scanner that must see output before
                                    the model does) and says the call ran.

Stats: hook_runs, hook_denied, hook_failures, hook_failed_closed, hook_rewrites, hook_ms.
"""
from __future__ import annotations

import fnmatch
import json
import os
import shlex
import shutil
import signal
import subprocess
import time

from ..config import register_flag
from ..middleware import Middleware, register
from ..repair import parse_args

FLAG = register_flag("tool_hooks", "Run operator-configured commands before and after tool calls; a guard hook "
                     "that crashes, hangs or answers garbage blocks the call (fail closed)", area="tools")
CONFINE = register_flag("tool_hooks_confined", "Run tool hook commands in the OS sandbox used for bash: guard "
                        "(before) hooks see the workspace read-only and every hook gets no network and a private "
                        "/tmp, so a guard cannot deny a call and still act, or be steered by the arguments it "
                        "checks; per-hook \"confine\": \"ro\" | \"rw\" | \"off\" and \"network\": \"host\" "
                        "override", area="tools")

DENY = "Error: Blocked by tool policy:"
_MAX_TEXT = 2000


class HookFailed(Exception):
    pass


def _globs(v) -> list[str]:
    if v is None:
        return ["*"]
    return [v] if isinstance(v, str) else list(v)


def _short(text: str, n: int = 500) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[:n - 1] + "…"


class Hook:
    def __init__(self, spec: dict, index: int):
        self.name = str(spec.get("name") or f"hook{index + 1}")
        self.event = spec.get("event", "before")
        if self.event not in ("before", "after"):
            raise ValueError(f"tool hook {self.name}: event must be 'before' or 'after'")
        self.tools = _globs(spec.get("tools"))
        cmd = spec.get("command")
        if not cmd:
            raise ValueError(f"tool hook {self.name}: no command")
        self.command = shlex.split(cmd) if isinstance(cmd, str) else [str(c) for c in cmd]
        self.timeout = float(spec.get("timeout_s", 10))
        self.on_failure = spec.get("on_failure", "block" if self.event == "before" else "continue")
        if self.on_failure not in ("block", "continue"):
            raise ValueError(f"tool hook {self.name}: on_failure must be 'block' or 'continue'")
        # guards are confined by default; after-hooks (formatters, linters that write caches) only when asked
        self.confine = spec.get("confine", "ro" if self.event == "before" else "off")
        if self.confine not in ("ro", "rw", "off"):
            raise ValueError(f"tool hook {self.name}: confine must be 'ro', 'rw' or 'off'")
        self.network = spec.get("network", "none")
        if self.network not in ("none", "host"):
            raise ValueError(f"tool hook {self.name}: network must be 'none' or 'host'")

    def matches(self, tool: str, args: dict) -> bool:
        if not any(fnmatch.fnmatchcase(tool, g) for g in self.tools):
            return False
        return not any("{path}" in c for c in self.command) or isinstance(args.get("path"), str)

    def argv(self, args: dict) -> list[str]:
        path = args.get("path", "")
        if isinstance(path, str) and path.startswith("-"):
            path = "./" + path  # a path the model chose must not be read as an option of the hook's command
        return [c.replace("{path}", path) for c in self.command]

    def run(self, payload: dict, cwd: str, args: dict, wrap=None) -> tuple[int, str, str]:
        argv = self.argv(args)
        if wrap is not None:
            argv = wrap(self, argv)
        try:
            p = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, start_new_session=True)
        except OSError as e:
            raise HookFailed(f"could not start: {e.strerror or e}")
        try:
            out, err = p.communicate(json.dumps(payload, default=str), timeout=self.timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            p.communicate()
            raise HookFailed(f"did not answer within {self.timeout:g} s")
        return p.returncode, out or "", err or ""


@register(FLAG)
class ToolHooks(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        specs = (agent.config.extra or {}).get("tool_hooks") or []
        self.hooks = [Hook(s, i) for i, s in enumerate(specs)]

    def _confiner(self, agent):
        """A function that wraps a hook's argv in the OS sandbox, or None when confinement is off. When the
        sandbox is not available here the hook runs as before, counted in hook_unconfined."""
        if not agent.config.on(CONFINE):
            return None
        from . import sandbox

        def wrap(hook, argv):
            if hook.confine == "off":
                return argv
            if not (shutil.which(argv[0]) or os.path.exists(argv[0])):
                return argv  # let it fail to start the usual way, with the usual message
            if not sandbox.available(hook.network == "none"):
                self._stat(agent, "hook_unconfined")
                return argv
            self._stat(agent, "hook_confined")
            return sandbox.confine_argv(argv, str(agent.workspace), agent.config, sandbox.run_tmp(agent.ctx),
                                        hook.confine, hook.network)
        return wrap

    def _stat(self, agent, key, n=1):
        agent.stats[key] = agent.stats.get(key, 0) + n

    def _call(self, agent, hook, payload, args):
        t0 = time.monotonic()
        self._stat(agent, "hook_runs")
        try:
            return hook.run(payload, str(agent.workspace), args, wrap=self._confiner(agent))
        finally:
            self._stat(agent, "hook_ms", int((time.monotonic() - t0) * 1000))

    def before_tool(self, agent, call):
        hooks = [h for h in self.hooks if h.event == "before" and h.matches(call.name, call.args)]
        if not hooks:
            return None
        if call.raw_args is not None:
            # the model's raw text is what would run: parse it here, so the hook sees exactly what the tool gets
            try:
                parsed, _ = parse_args(call.raw_args, call.args, agent.config.repair_tool_args)
            except Exception:
                return None  # unparseable: the call fails on its own, nothing runs for a hook to check
            call.args, call.raw_args = parsed, None
        args = dict(call.args)
        for h in hooks:
            payload = {"event": "before_tool", "tool": call.name, "args": args, "call_id": call.id,
                       "workspace": str(agent.workspace)}
            try:
                code, out, err = self._call(agent, h, payload, args)
                if code == 2:
                    self._stat(agent, "hook_denied")
                    return f"{DENY} the {h.name} hook refused this {call.name} call: {_short(err) or 'no reason given'}"
                if code != 0:
                    raise HookFailed(f"exited with code {code}" + (f": {_short(err, 200)}" if err.strip() else ""))
                if out.strip():
                    try:
                        ans = json.loads(out)
                    except ValueError:
                        raise HookFailed("printed something that is not JSON")
                    if not isinstance(ans, dict):
                        raise HookFailed("printed JSON that is not an object")
                    if ans.get("decision") == "deny":
                        self._stat(agent, "hook_denied")
                        return (f"{DENY} the {h.name} hook refused this {call.name} call: "
                                f"{_short(str(ans.get('reason') or '')) or 'no reason given'}")
                    if ans.get("decision") not in (None, "allow"):
                        raise HookFailed(f"answered an unknown decision {ans.get('decision')!r}")
                    if "args" in ans:
                        if not isinstance(ans["args"], dict):
                            raise HookFailed("returned args that are not an object")
                        args = ans["args"]
            except HookFailed as e:
                self._stat(agent, "hook_failures")
                if h.on_failure == "block":
                    self._stat(agent, "hook_failed_closed")
                    return (f"{DENY} the {h.name} hook that checks {call.name} calls failed ({e}), and it is set to "
                            "block calls when it fails, so this call was not run. This is a fault in the hook, not "
                            "in your call; tell the user if the task needs this call.")
        if args != call.args:
            call.args = args
            self._stat(agent, "hook_rewrites")
        return call

    def after_tool(self, agent, call, out, is_error):
        hooks = [h for h in self.hooks if h.event == "after" and h.matches(call.name, call.args)]
        if not hooks:
            return None
        notes = []
        for h in hooks:
            payload = {"event": "after_tool", "tool": call.name, "args": call.args, "call_id": call.id,
                       "workspace": str(agent.workspace), "output": out, "is_error": is_error}
            try:
                code, sout, serr = self._call(agent, h, payload, call.args)
                if code == 0:
                    if sout.strip():
                        notes.append(f"[hook {h.name}] {_short(sout, _MAX_TEXT)}")
                elif code == 2:
                    notes.append(f"[hook {h.name}] {_short(serr, _MAX_TEXT) or '(no message)'}")
                else:
                    raise HookFailed(f"exited with code {code}")
            except HookFailed as e:
                self._stat(agent, "hook_failures")
                if h.on_failure == "block":
                    self._stat(agent, "hook_failed_closed")
                    return (f"Error: the {call.name} call ran, but the {h.name} hook that must check its result "
                            f"failed ({e}), so the result is withheld. Do not run the call again just to see the "
                            "result; tell the user the hook failed.")
                notes.append(f"[hook {h.name} failed: {e}; the result above was not checked by it]")
        if not notes:
            return None
        return out + "\n\n" + "\n".join(notes)
