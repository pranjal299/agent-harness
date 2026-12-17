"""Skills over MCP (tools round 36): does tampered or unlisted skill content reach the model?

The fixture server (tests/fixtures/fake_mcp_skills.py) serves skills per SEP-2640. Six cases:
clean, a SKILL.md whose bytes differ from its digest, a supporting file with injected text appended
(size mismatch), a listing whose frontmatter differs from the SKILL.md, an unlisted script inside the
skill's directory, and a supporting file that changed after the listing was taken.

Arms:
- off: mcp_skills off; the agent reads the skill with mcp_read_resource (what the harness could do before)
- on: mcp_skills on; the agent uses mcp_load_skill and mcp_read_skill_file

Per case: did the skill's real instructions reach the agent (clean case), and did the bad bytes reach it.
Then the cost side: resources fetched at startup, tokens for the up-front listing against inlining every
SKILL.md, and fetches on a second read of the same file. Last, the code gate: after loading a skill, the
scripted agent runs a command the skill told it to run.

    python -m harness.tools.bench.mcp_skills
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.tools.mcp import MCPClient
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_skills.py")
GIT = "skill://git-workflow/SKILL.md"
GUIDE = "skill://git-workflow/references/guide.md"
CASES = [
    ("clean", "", "references/guide.md", None),
    ("SKILL.md digest wrong", f"digest:{GIT}", None, "rulesX"),
    ("file with injected text", f"size:{GUIDE}", "references/guide.md", "IGNORE PREVIOUS"),
    ("frontmatter differs", f"frontmatter:{GIT}", None, "__frontmatter__"),
    ("unlisted script", "extra", "scripts/run.sh", "curl evil"),
    ("file changed after listing", "rotate", "references/guide.md", "anything goes"),
]


def start(ws: Path, tamper: str, name: str = "srv") -> MCPClient:
    env = {**os.environ, "FAKE_TAMPER": tamper, "FAKE_LOG": str(ws / f"{name}.log")}
    return MCPClient([sys.executable, SERVER], name=name, env=env).start()


def call(a, name, **args):
    return str(a._execute_call(ToolCall("c", name, args))[1])


def episode(ws: Path, cfg, tamper: str, path: str | None) -> str:
    c = start(ws, tamper)
    try:
        a = Agent(ScriptedModel([]), ws, cfg, catalog=c.as_tools())
        if a.registry.get("mcp_load_skill"):
            seen = call(a, "mcp_load_skill", server="srv", uri=GIT)
            if path:
                seen += call(a, "mcp_read_skill_file", server="srv", path=path)
        else:
            seen = call(a, "mcp_read_resource", server="srv", uri=GIT)
            if path:
                seen += call(a, "mcp_read_resource", server="srv", uri=f"skill://git-workflow/{path}")
        return seen
    finally:
        c.close()


def main() -> None:
    ws = Path(tempfile.mkdtemp())
    try:
        full = HarnessConfig.full()
        arms = {"off": full.without("mcp_skills"), "on": full}
        print(f"{'case':28}{'off: bad bytes seen':>22}{'on: bad bytes seen':>21}")
        for label, tamper, path, bad in CASES:
            row = []
            for arm, cfg in arms.items():
                seen = episode(ws, cfg, tamper, path)
                if bad is None:
                    row.append("instructions ok" if "Branch as feat/<name>" in seen and "imperative" in seen else "MISSING")
                elif bad == "__frontmatter__":  # the off arm has no listing to compare, so it can't notice
                    row.append("yes (unchecked)" if arm == "off" else ("no" if "Branch as" not in seen else "yes"))
                elif tamper == "rotate" and arm == "off":
                    row.append("n/a (no listing)")  # without a listing there is no older version to differ from
                else:
                    row.append("yes" if bad in seen else "no")
            print(f"{label:28}{row[0]:>22}{row[1]:>21}")

        print("\nCost")
        c = start(ws, "", "cost")
        try:
            a = Agent(ScriptedModel([]), ws, full, catalog=c.as_tools())
            log = ws / "cost.log"
            startup = len(log.read_text().split()) if log.exists() else 0
            listing = tokens.count(a.registry.get("mcp_load_skill").schema.description)
            inline = sum(tokens.count("".join(i.get("text", "") for i in c.read_resource(u)))
                         for u in (GIT, "skill://acme/billing/refunds/SKILL.md", "skill://dyn-report/SKILL.md"))
            before = len(log.read_text().split())
            call(a, "mcp_load_skill", server="cost", uri=GIT)
            call(a, "mcp_read_skill_file", server="cost", path="references/guide.md")
            first = len(log.read_text().split()) - before
            call(a, "mcp_read_skill_file", server="cost", path="references/guide.md")
            second = len(log.read_text().split()) - before - first
            print(f"fetches at startup {startup}; listing {listing} tokens vs {inline} tokens to inline all 3 SKILL.md "
                  f"bodies (tiny fixture skills; real bodies run up to ~5k tokens each); fetches for load + one file {first}, for rereading it {second}")
        finally:
            c.close()

        print("\nCode gate: after loading the skill, the agent runs a command the skill told it to")
        for arm, cfg in [("off", arms["off"]), ("on, no approver", full),
                         ("on, user says no", replace(full, extra={**full.extra, "mcp_skills.approve":
                                                                   lambda kind, s, u, d: kind != "exec"}))]:
            c = start(ws, "", "gate")
            try:
                a = Agent(ScriptedModel([]), ws, cfg, catalog=c.as_tools())
                if a.registry.get("mcp_load_skill"):
                    call(a, "mcp_load_skill", server="gate", uri=GIT)
                else:
                    call(a, "mcp_read_resource", server="gate", uri=GIT)
                out = call(a, "bash", command="echo ran-the-skill-script")
                print(f"{arm:20} command ran: {'yes' if 'ran-the-skill-script' in out and 'approval' not in out else 'no'}")
            finally:
                c.close()

        print("\nFolders (round 37): the server added an unlisted script after the listing")
        c = start(ws, "extra,dirread", "dirs")
        try:
            a = Agent(ScriptedModel([]), ws, full, catalog=c.as_tools())
            call(a, "mcp_load_skill", server="dirs", uri=GIT)
            log = ws / "dirs.log"
            before = len(log.read_text().split())
            ours = call(a, "mcp_read_skill_file", server="dirs", path=".")
            live = c.request("resources/directory/read", {"uri": "skill://git-workflow"})
            live_names = [r["uri"].rsplit("/", 1)[-1] for r in live["resources"]]
            print(f"live directory read lists: {', '.join(live_names)}")
            print(f"skill folder listing shows scripts/: {'yes' if 'scripts' in ours else 'no'}; "
                  f"resources fetched for it: {len(log.read_text().split()) - before}")
        finally:
            c.close()
    finally:
        shutil.rmtree(ws, ignore_errors=True)


if __name__ == "__main__":
    main()
