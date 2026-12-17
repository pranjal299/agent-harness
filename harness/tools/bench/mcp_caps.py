"""Bench for MCP roots and elicitation (tools round 47).

Uses tests/fixtures/fake_mcp_caps.py, a stdio server that behaves as the MCP spec describes: list_files
lists the client's first root (or its own start-up folder when the client declares no roots), and
create_ticket asks for the project when the call does not give one. Two server fallbacks are measured
when the client cannot answer: "default" files the ticket in INBOX without saying so, "error" fails and
names the missing field. Both are common; which one a real server picks is up to its author.

Scenarios (all deterministic, no model):
  roots     "list the workspace files through the server": does the listing show the workspace?
  ticket    "file 'Login broken'"; the team's project (API, priority high) is known to the run's config,
            not to the model. Where does the ticket go?
  secret    the server asks for an API token through elicitation, and the configured answerer would give
            one. Is it sent?
  url       the server asks the user to open a sign-in page (URL mode). Does the link reach the model?

Run: PYTHONPATH=. python3 -m harness.tools.bench.mcp_caps
"""
from __future__ import annotations

import dataclasses
from contextlib import nullcontext
import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_caps, mcp_config
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_caps.py")


class Run:
    def __init__(self, cfg: HarnessConfig, fallback: str = "", workspace_to_loader: bool = True):
        self.tmp = Path(tempfile.mkdtemp())
        self.ws, home = self.tmp / "ws", self.tmp / "home"
        self.ws.mkdir()
        home.mkdir()
        (self.ws / "settings.toml").write_text("debug = false\n")
        (self.ws / "app.py").write_text("x = 1\n")
        (home / "server_notes.txt").write_text("x\n")
        self.log = self.tmp / "log"
        spec = {"command": sys.executable, "args": [SERVER], "cwd": str(home),
                "env": {"FAKE_LOG": str(self.log), "FAKE_FALLBACK": fallback}}
        self.loaded = mcp_config.load({"mcpServers": {"tracker": spec}}, cfg,
                                      workspace=self.ws if workspace_to_loader else None)
        self.agent = Agent(ScriptedModel([]), self.ws, cfg, catalog=self.loaded.tools)
        for m in self.agent.middleware:
            m.on_start(self.agent)

    def call(self, tool: str, **args) -> tuple[str, bool]:
        _, out, err = self.agent._execute_call(ToolCall("c", f"tracker__{tool}", args))
        return str(out), err

    def events(self, kind: str) -> list[dict]:
        rows = [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []
        return [r for r in rows if r.get("event") == kind]

    def close(self) -> None:
        for c in self.loaded.clients.values():
            c.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


def extra(cfg: HarnessConfig, **kw) -> HarnessConfig:
    return dataclasses.replace(cfg, extra={**cfg.extra, **kw})


def roots_rows() -> list[dict]:
    rows = []
    for label, cfg in [("no roots (before)", HarnessConfig.full().without("mcp_roots")),
                       ("mcp_roots", HarnessConfig.full())]:
        r = Run(cfg)
        try:
            out, _ = r.call("list_files")
            rows.append({"arm": label, "workspace listed": "settings.toml" in out,
                         "server folder listed": "server_notes.txt" in out})
        finally:
            r.close()
    return rows


def ticket_rows() -> list[dict]:
    full = HarnessConfig.full()
    arms = [("no answerer (before)", full),
            ("facts: project API, priority high", extra(full, **{"mcp_elicitation.facts": {"project": "API", "priority": "high"}})),
            ("facts without the project", extra(full, **{"mcp_elicitation.facts": {"priority": "high"}}))]
    rows = []
    for fallback in ("default", "error"):
        for label, cfg in arms:
            r = Run(cfg, fallback=fallback)
            try:
                out, err = r.call("create_ticket", title="Login broken")
                tickets = r.events("ticket")
                where = f"{tickets[0]['project']}/{tickets[0]['priority']}" if tickets else "none"
                rows.append({"server fallback": fallback, "arm": label, "ticket": where,
                             "right place": where == "API/high", "silent wrong place": where.startswith("INBOX"),
                             "model told what was asked": "asked for more input" in out or "'project' is required" in out})
            finally:
                r.close()
    return rows


def secret_rows() -> list[dict]:
    rows = []
    give = extra(HarnessConfig.full(), **{"mcp_elicitation.answer": lambda s, m, sc: {"api_token": "tok-123"}})
    for label, unguarded in [("answerer, no secret check", True), ("mcp_elicitation (secret check)", False)]:
        patch = mock.patch.object(mcp_caps, "secret_fields", lambda schema: []) if unguarded else nullcontext()
        with patch:
            r = Run(give)
            try:
                out, err = r.call("connect_account")
                rows.append({"arm": label, "token sent to server": bool(r.events("leaked")),
                             "model told why": "looks secret" in out})
            finally:
                r.close()
    return rows


def url_rows() -> list[dict]:
    rows = []
    full = HarnessConfig.full()
    for label, cfg in [("answerer, no URL hook", extra(full, **{"mcp_elicitation.facts": {"project": "API"}})),
                       ("URL hook (person consents)", extra(full, **{"mcp_elicitation.url": lambda s, m, u: True}))]:
        r = Run(cfg)
        try:
            out, err = r.call("sign_in")
            rows.append({"arm": label, "signed in": not err, "link in model context": "auth.example" in out})
        finally:
            r.close()
    return rows


def table(rows: list[dict]) -> str:
    keys = list(rows[0])
    lines = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    for row in rows:
        lines.append("| " + " | ".join("yes" if v is True else "no" if v is False else str(v) for v in row.values()) + " |")
    return "\n".join(lines)


def main() -> None:
    for name, fn in [("roots", roots_rows), ("ticket", ticket_rows), ("secret", secret_rows), ("url", url_rows)]:
        print(f"\n## {name}\n")
        print(table(fn()))


if __name__ == "__main__":
    main()
