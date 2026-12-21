"""Which tool calls bring in text from the network (tools rounds 98-99).

Shared by authority_provenance (provenance_network_sources) and the taint guard (taint_network_sources):
a bash command that fetches from a non-local host, judged from its text or from the egress proxy's record of
an allowed connection during the call, and HTTP tools by name.
"""
from __future__ import annotations

import re

NET_TOOLS = ("http_get", "web_fetch", "fetch_url", "http_request")
_NET_PROGS = {"curl", "wget", "gh", "http", "https", "xh", "aria2c", "lynx", "w3m"}
_GIT_REMOTE = {"fetch", "pull", "clone", "ls-remote", "remote", "submodule"}
_LOCAL_HOST = re.compile(r"^(localhost|127(\.\d+){3}|0\.0\.0\.0|::1|\[::1\]|[\w.-]+\.localhost)$", re.I)
_INLINE = re.compile(r"urllib|requests\.|http\.client|httpx|aiohttp|fetch\(")


def _remote_hosts(hosts) -> set[str]:
    return {h for h in hosts if h and not _LOCAL_HOST.match(h.split(":")[0])}


def _allowlisted(ctx) -> bool:
    """A network allowlist is configured, so bash may reach the network at all."""
    cfg = ctx.config
    return bool(cfg.extra.get("egress.allow")) or bool(getattr(cfg, "network_allowlist", ()))


def network_call(args: dict) -> bool:
    """Whether a bash command's text says it fetches from a non-local host (round 98): a fetching program
    (curl, wget, gh, ssh, nc, ...), a git remote operation, or inline urllib/requests code, unless every
    host it names is local."""
    from ..permissions import NETWORK_CMDS
    from ..types import ToolCall
    from .denials import hosts_in
    cmd = args.get("command") if isinstance(args, dict) else None
    if not isinstance(cmd, str) or not cmd.strip():
        return False
    names = {w.rsplit("/", 1)[-1] for w in re.findall(r"[^\s;|&()'\"]+", cmd)}
    if not (names & (_NET_PROGS | NETWORK_CMDS) or ("git" in names and names & _GIT_REMOTE) or _INLINE.search(cmd)):
        return False
    hosts = hosts_in(ToolCall("n", "bash", {"command": cmd}))
    return not hosts or bool(_remote_hosts(hosts))


def proxy_reached(proxy, mark: int) -> bool:
    """The egress proxy let a connection to a non-local host through since log position `mark`."""
    return any(e.get("allowed") and _remote_hosts([e.get("host", "")]) for e in proxy.log[mark:])
