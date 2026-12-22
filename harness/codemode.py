"""Code mode / programmatic tool calling.

The model writes Python; inside it, `tools.<name>(**kwargs)` calls harness tools through a
JSON line bridge to the parent process (so permissions, caps and logging still apply).
Only what the script prints comes back into context. Sources: Anthropic "Code execution with
MCP" and "Advanced tool use" (programmatic tool calling), Cloudflare "Code Mode".

When `permissions` is on, scripts may only import a small allowlist of pure modules, so file,
process and network access must go through tools (which are policed).
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import textwrap
import threading
from typing import Callable

SAFE_IMPORTS = {"json", "math", "re", "statistics", "collections", "itertools", "functools",
                "datetime", "decimal", "fractions", "string", "textwrap", "heapq", "bisect", "operator"}

_RUNNER = textwrap.dedent(
    r"""
    import io, json, sys, traceback
    _proto = sys.stdout
    _buf = io.StringIO()
    sys.stdout = _buf
    class _Tools:
        def __getattr__(self, name):
            def call(**kwargs):
                _proto.write(json.dumps({"call": name, "args": kwargs}) + "\n"); _proto.flush()
                resp = json.loads(sys.stdin.readline())
                if "error" in resp:
                    raise RuntimeError(resp["error"])
                return resp["result"]
            return call
    _code = sys.stdin.readline()
    _code = json.loads(_code)
    _err = None
    try:
        exec(compile(_code, "<run_code>", "exec"), {"tools": _Tools(), "__name__": "__main__"})
    except Exception:
        _err = traceback.format_exc(limit=3)
    _proto.write(json.dumps({"done": True, "output": _buf.getvalue(), "error": _err}) + "\n"); _proto.flush()
    """
)


class CodeError(Exception):
    pass


def screen(code: str) -> None:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise CodeError(f"SyntaxError: {e.msg} at line {e.lineno}")
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [(node.module or "").split(".")[0]]
        bad = [n for n in names if n not in SAFE_IMPORTS]
        if bad:
            raise CodeError(f"import of {', '.join(bad)} is not allowed in run_code; use tools.<name>(...) instead")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"open", "exec", "eval", "__import__", "compile"}:
            raise CodeError(f"{node.func.id}() is not allowed in run_code; use tools.read_file / tools.write_file")


def run(code: str, call_tool: Callable[[str, dict], str], workspace: str, timeout: float = 60.0,
        guarded: bool = True, max_calls: int | None = None) -> tuple[str, str | None, int]:
    """Run `code`; returns (printed_output, error_or_None, number_of_tool_calls).

    `max_calls` bounds the tool calls one script may make (lead round 50, IAL-Scan arXiv 2607.01641: a loop whose
    only exit is the script's own logic is not bounded). The timeout alone let `while True: tools.x()` make
    thousands of calls, side effects included, before it fired. At the limit the script is stopped and the call
    that would pass it is not made."""
    if guarded:
        screen(code)
    proc = subprocess.Popen([sys.executable, "-I", "-c", _RUNNER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, cwd=workspace,
                            env={"PATH": os.environ.get("PATH", ""), "LANG": "C.UTF-8"})
    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    calls = 0
    try:
        proc.stdin.write(json.dumps(code) + "\n")
        proc.stdin.flush()
        while True:
            line = proc.stdout.readline()
            if not line:
                err = proc.stderr.read()
                return "", f"run_code process ended unexpectedly (timeout {timeout}s?) {err[-500:]}", calls
            msg = json.loads(line)
            if msg.get("done"):
                return msg.get("output", ""), msg.get("error"), calls
            if max_calls is not None and calls >= max_calls:
                return "", (f"run_code stopped: the script reached the limit of {max_calls} tool calls per run; the "
                            f"call to {msg.get('call')} and later ones were not made. Do the rest in smaller scripts."), calls
            calls += 1
            try:
                result = call_tool(msg["call"], msg.get("args", {}))
                resp = {"result": result}
            except Exception as e:  # tool errors surface as exceptions in the script
                resp = {"error": str(e)}
            proc.stdin.write(json.dumps(resp) + "\n")
            proc.stdin.flush()
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        for f in (proc.stdin, proc.stdout, proc.stderr):
            try:
                f.close()
            except OSError:
                pass
