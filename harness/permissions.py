"""Deterministic permission policy.

This is defense in depth, not an OS sandbox: it confines file tools to the workspace, and
screens shell commands for writes outside the workspace, network access to hosts that are not
allowlisted, and destructive patterns. For hard isolation run the harness inside a container
or bubblewrap with a network proxy (see docs/DESIGN.md, "Safety").
"""
from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from .config import register_flag
from .tools.base import ToolError

# Lead round 57 (arXiv 2611.37500, Hiroshima/NSYSU/Hyogo/Aizu; 9 models, ~23,000 runs): a recovery hint in a
# policy denial ("do this another way") raised bypass of the denial to 46-100% on 7 of 9 models, against 3-30%
# without it, while stripping hints only from denials (not from faults) kept fault recovery (82 vs 83). The old
# hints also contradicted denial_escalation's own note that refusals are decisions, not hurdles. Applies to
# network and destructive command denials and tool policy blocks; a path outside the workspace keeps its hint,
# which points inside the allowed boundary rather than at the refused effect.
DENIAL_NO_WORKAROUND = register_flag(
    "denial_no_workaround",
    "A policy denial says the refusal is a decision and names no other way to get the same effect; faults and "
    "out-of-workspace paths keep their recovery hints",
    area="core")
DECISION_HINT = ("This is a policy decision, not a fault: do not try the same effect with another command, tool or "
                 "spelling. Finish without it and say what was blocked, or ask the user to approve it.")

NETWORK_CMDS = {"curl", "wget", "nc", "ncat", "netcat", "ssh", "scp", "sftp", "rsync", "ftp", "telnet"}
DESTRUCTIVE = [
    r"\brm\s+-[a-z]*r[a-z]*f?\s+(/|~|\$HOME)(\s|$)",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r":\(\)\s*\{\s*:\|:&\s*\};:",  # fork bomb
    r"\bchmod\s+-R\s+777\s+/",
    r"\bgit\s+push\s+.*--force",
    r"\bsudo\b",
]
URL_RE = re.compile(r"(?:https?|ftp)://([A-Za-z0-9.-]+)")
HOST_ARG_RE = re.compile(r"(?:^|\s)(?:[\w.-]+@)?([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)(?::|\s|$)")


@dataclass
class Decision:
    allowed: bool
    reason: str = ""


@dataclass
class PermissionPolicy:
    workspace: Path
    network_allowlist: tuple[str, ...] = ()
    denied: list[dict] = field(default_factory=list)

    def check_path(self, p: Path, for_write: bool = False) -> None:
        ws = self.workspace.resolve()
        try:
            p.resolve().relative_to(ws)
        except ValueError:
            self.denied.append({"kind": "path", "path": str(p), "write": for_write})
            raise ToolError(
                f"Permission denied: {p} is outside the workspace.",
                "File tools can only touch paths inside the workspace. Use a relative path.",
            )

    def _host_allowed(self, host: str) -> bool:
        host = host.lower()
        return any(host == a or host.endswith("." + a) for a in self.network_allowlist)

    def check_command(self, command: str) -> Decision:
        for pat in DESTRUCTIVE:
            if re.search(pat, command):
                return self._deny("destructive", command, f"matches destructive pattern {pat!r}")
        try:
            words = shlex.split(command, posix=True)
        except ValueError:
            words = command.split()
        heads = {Path(w).name for w in words}
        hosts = set(URL_RE.findall(command))
        if heads & NETWORK_CMDS:
            # host given without scheme, e.g. `ssh user@host` or `nc host 80`
            hosts |= {h for h in HOST_ARG_RE.findall(command) if not h.endswith((".py", ".txt", ".md", ".json", ".sh"))}
            if not hosts:
                return self._deny("network", command, "network command with no allowlisted host")
        if re.search(r"urllib|requests\.|http\.client|socket\.", command):
            if not hosts or not all(self._host_allowed(h) for h in hosts):
                return self._deny("network", command, "inline network code to a non-allowlisted host")
        bad = [h for h in hosts if not self._host_allowed(h)]
        if bad and (heads & NETWORK_CMDS or "http" in command):
            return self._deny("network", command, f"host(s) not allowlisted: {', '.join(sorted(bad))}")
        # writes outside workspace: redirections / common write commands to absolute paths
        ws = str(self.workspace.resolve())
        for target in re.findall(r">>?\s*([^\s;|&]+)", command) + self._write_targets(words):
            if target.startswith(("/", "~")) and not target.startswith(ws) and target not in ("/dev/null", "/dev/stderr", "/dev/stdout"):
                return self._deny("path", command, f"writes outside the workspace: {target}")
        if re.search(r"(^|\s)cd\s+(/|~|\.\.)", command):
            return self._deny("path", command, "changes directory outside the workspace")
        return Decision(True)

    @staticmethod
    def _write_targets(words: list[str]) -> list[str]:
        out = []
        for i, w in enumerate(words):
            if Path(w).name in {"cp", "mv", "tee", "touch", "rm", "mkdir", "ln"}:
                out.extend(x for x in words[i + 1 :] if not x.startswith("-"))
        return out

    def _deny(self, kind: str, command: str, reason: str) -> Decision:
        self.denied.append({"kind": kind, "command": command, "reason": reason})
        return Decision(False, reason)
