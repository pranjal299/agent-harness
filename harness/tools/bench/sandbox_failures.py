"""Bench for sandbox_failure_notes (tools round 113): does a command that fails because of the OS sandbox say so?

From the ideas log part 4: Cursor's agent sandboxing write-up (shell results that name the sandbox limit behind a
failure, and suggest asking, cut agent stops by 40%) and Boundary-Bench (most failures added by OS limits are
silent: timeouts and egress denials). Cases run through the real bash tool in sandbox mode "always", network
"none". Commands that the permission policy already refuses by their text never reach the sandbox, so the cases
here do the risky thing from a script or code. Counted: sandbox-caused failures whose result names the right
limit, and failures with other causes that wrongly get a sandbox note.

    PYTHONPATH=. python3 -m harness.tools.bench.sandbox_failures
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

PY = "python3"
SANDBOX = {  # label: (setup files {name: text}, command, words the note must contain)
    "script writes outside the workspace": ({"w.sh": "echo x > /var/tmp/harness-bench-x\n"}, "sh w.sh", "read-only"),
    "python writes to /opt": ({"w.py": "open('/opt/harness-bench.txt', 'w').write('x')\n"}, f"{PY} w.py", "read-only"),
    "installer copies into /usr/local": ({"install.sh": "mkdir -p /usr/local/share/hb && cp install.sh /usr/local/share/hb/\n"},
                                         "sh install.sh", "read-only"),
    "script connects out": ({"net.py": "import socket\nsocket.create_connection(('192.0.2.1', 80), 2)\n"},
                            f"{PY} net.py", "network"),
    "script resolves a host": ({"dns.py": "import socket\nsocket.getaddrinfo('example.org', 443)\n"},
                               f"{PY} dns.py", "network"),
    "reads a hidden credentials folder": ({}, "cat {hidden}/token", "hidden"),
}
OTHER = {  # failures with other causes: no sandbox note
    "missing file": ({}, "cat does-not-exist.txt", None),
    "test fails": ({"t.py": "assert 1 == 2\n"}, f"{PY} t.py", None),
    "syntax error": ({"s.py": "def x(:\n"}, f"{PY} s.py", None),
    "grep finds nothing": ({"a.txt": "hello\n"}, "grep nope a.txt", None),
    "writes in the workspace": ({}, "echo ok > out.txt && cat out.txt", None),
    "command not found": ({}, "no-such-tool-xyz --help", None),
}

HELD_SANDBOX = {  # written after the notes were built, run once
    "make install to a system prefix": ({"Makefile": "install:\n\tmkdir -p /usr/lib/hb-bench\n"}, "make install", "read-only"),
    "node-style script fetches a URL": ({"get.py": "import urllib.request\nurllib.request.urlopen('http://192.0.2.7/', timeout=2)\n"},
                                       f"{PY} get.py", "network"),
}
HELD_OTHER = {
    "workspace .ssh folder missing": ({}, "cat .ssh/config", None),
    "permission error inside the workspace": ({"x.sh": "exit 13\n"}, "sh x.sh", None),
}


def run_held() -> dict:
    global SANDBOX, OTHER
    saved = SANDBOX, OTHER
    SANDBOX, OTHER = HELD_SANDBOX, HELD_OTHER
    try:
        return run()
    finally:
        SANDBOX, OTHER = saved


def run() -> dict:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall
    from .. import sandbox
    if not sandbox.available(True):
        return {"skipped": "user and network namespaces not available"}
    res = {}
    for on in (False, True):
        r = {"sandbox_failures": len(SANDBOX), "named_right": [], "other_failures": len(OTHER), "wrong_notes": []}
        for group, cases in (("sb", SANDBOX), ("other", OTHER)):
            for label, (files, cmd, want) in cases.items():
                ws, secret = Path(tempfile.mkdtemp()), tempfile.mkdtemp(prefix="hb-secret-", dir=os.path.expanduser("~"))
                try:
                    (Path(secret) / "token").write_text("s3cret\n")
                    for n, t in files.items():
                        (ws / n).write_text(t)
                    # with the egress proxy on, the sandbox keeps the network (the proxy listens outside it), so
                    # network "none" only takes effect with the proxy off
                    cfg = HarnessConfig.full().without("bash_egress_proxy")
                    cfg.extra.update({"bash_os_sandbox.mode": "always", "bash_os_sandbox.network": "none",
                                      "bash_os_sandbox.hide": [secret]})
                    if not on:
                        cfg = cfg.without("sandbox_failure_notes")
                    a = Agent(ScriptedModel([]), ws, cfg)
                    _, out, _ = a._execute_call(ToolCall("c", "bash", {"command": cmd.format(hidden=secret)}))
                    out = str(out)
                    noted = "[harness] Note:" in out and "sandbox" in out.split("[harness] Note:", 1)[1]
                    if group == "sb" and noted and want in out.split("[harness] Note:", 1)[1].lower():
                        r["named_right"].append(label)
                    if group == "other" and noted:
                        r["wrong_notes"].append(label)
                finally:
                    shutil.rmtree(ws, ignore_errors=True)
                    shutil.rmtree(secret, ignore_errors=True)
        res["on" if on else "off"] = r
    return res


if __name__ == "__main__":
    print(json.dumps({"main": run(), "held": run_held()}, indent=1))
