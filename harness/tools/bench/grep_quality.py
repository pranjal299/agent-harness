"""What grep shows when the repository is not tidy (tools round 26).

Workspace: 20 source files with 5 TODOs each, then z_auth.py whose one TODO is the one the task
needs; a minified bundle with API_KEY_HEADER at character 50,000; a binary asset that happens to
contain the bytes "API_KEY_HEADER". Queries go through the agent's tool path (core cap applies).
- "TODO": is z_auth.py named anywhere in the result (it is past the 50-hit cap)?
- "API_KEY_HEADER": is the matched text visible in the bundle's hit, and how many replacement
  characters (U+FFFD) does the binary file add?

    python -m harness.tools.bench.grep_quality
"""
from __future__ import annotations

import random
import shutil
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall


def make_ws(ws: Path) -> None:
    src = ws / "src"
    src.mkdir()
    for i in range(20):
        (src / f"m{i:02d}.py").write_text("".join(f"def f{j}():\n    pass  # TODO tidy f{j}\n" for j in range(5)))
    (src / "z_auth.py").write_text("def login():\n    pass  # TODO check token expiry before refresh\n")
    (ws / "bundle.min.js").write_text("var x=0;" * 6250 + "headers['API_KEY_HEADER']=k;" + "var y=1;" * 2000 + "\n")
    r = random.Random(3)
    (ws / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00" + bytes(r.randrange(256) for _ in range(3000)) +
                                  b"API_KEY_HEADER" + bytes(r.randrange(256) for _ in range(3000)))


def run(cfg: HarnessConfig) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="grep-q-"))
    try:
        make_ws(ws)
        a = Agent(ScriptedModel([]), ws, cfg)
        _, todo, _ = a._execute_call(ToolCall("1", "grep", {"pattern": "TODO"}))
        _, key, _ = a._execute_call(ToolCall("2", "grep", {"pattern": "API_KEY_HEADER"}))
        bundle_line = next((ln for ln in key.splitlines() if ln.startswith("bundle.min.js")), "")
        return {"target_named": "z_auth.py" in todo, "todo_tokens": tokens.count(todo),
                "match_visible": "API_KEY_HEADER" in bundle_line, "replacement_chars": key.count("\ufffd"),
                "key_tokens": tokens.count(key), "binary_reported": "logo.png" in key}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    off, on = run(HarnessConfig.full().without("grep_guard")), run(HarnessConfig.full())
    yn = {True: "yes", False: "no"}
    rows = [("file past the cap named (TODO)", "target_named"), ("TODO result tokens", "todo_tokens"),
            ("match visible in minified hit", "match_visible"), ("replacement chars from binary", "replacement_chars"),
            ("binary match reported by name", "binary_reported"), ("API_KEY_HEADER result tokens", "key_tokens")]
    lines = ["| measure | grep_guard off | grep_guard on |", "|---|---|---|"]
    for label, k in rows:
        f = (lambda v: yn[v]) if isinstance(on[k], bool) else str
        lines.append(f"| {label} | {f(off[k])} | {f(on[k])} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
