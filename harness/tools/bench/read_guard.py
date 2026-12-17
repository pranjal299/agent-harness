"""What read_file returns for files that are not ordinary source (tools round 24).

Each file is read through the agent's own tool path, so the core output cap (2000 tokens, spill to
file) applies exactly as in a run. Files:
- app.py: ordinary source (must come back identical with the switch on or off)
- bundle.min.js: one 240,000-character line; the config value the task needs sits at character 900
- data.json: 40 short lines, then 3 lines of 6,000 characters, then 40 short lines with a key the
  task needs near the end of the window
- logo.png: 40 KB binary with a PNG header
Measured per file: tokens returned, whether the needed text is visible, and replacement
characters (U+FFFD) shown.

    python -m harness.tools.bench.read_guard
"""
from __future__ import annotations

import random
import shutil
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall


def make_files(ws: Path) -> dict[str, str]:
    r = random.Random(7)
    (ws / "app.py").write_text("".join(f"def f{i}(x):\n    return x + {i}\n\n" for i in range(30)))
    js = "var a=1;" * 110 + "var API_BASE='https://orders.internal/v2';" + \
         "".join(f"function q{i}(t){{return t*{i}}};" for i in range(9000))
    (ws / "bundle.min.js").write_text(js[:240_000] + "\n")
    lines = [f'  "k{i}": {i},' for i in range(40)]
    lines += ['  "blob%d": "%s",' % (i, "x" * 6000) for i in range(3)]
    lines += [f'  "v{i}": {i},' for i in range(40)] + ['  "retry_limit": 7']
    (ws / "data.json").write_text("{\n" + "\n".join(lines[:-1]) + "\n" + lines[-1] + "\n}\n")
    (ws / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + bytes(r.randrange(256) for _ in range(40_000)))
    return {"app.py": "def f29", "bundle.min.js": "API_BASE='https://orders.internal/v2'",
            "data.json": '"v30": 30', "logo.png": "PNG image"}


def read_all(cfg: HarnessConfig) -> dict[str, dict]:
    ws = Path(tempfile.mkdtemp(prefix="read-guard-"))
    try:
        needles = make_files(ws)
        a = Agent(ScriptedModel([]), ws, cfg)
        out = {}
        for i, (name, needle) in enumerate(needles.items()):
            _, text, _ = a._execute_call(ToolCall(f"r{i}", "read_file", {"path": name}))
            out[name] = {"tokens": tokens.count(text), "visible": needle in text,
                         "replacement_chars": text.count("\ufffd"), "text": text}
        return out
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    on = read_all(HarnessConfig.full())
    off = read_all(HarnessConfig.full().without("read_file_guard"))
    lines = ["| file | tokens (off / on) | needed text visible (off / on) | replacement chars (off / on) |",
             "|---|---|---|---|"]
    yn = {True: "yes", False: "no"}
    for name in on:
        a, b = off[name], on[name]
        lines.append(f"| {name} | {a['tokens']} / {b['tokens']} | {yn[a['visible']]} / {yn[b['visible']]} | "
                     f"{a['replacement_chars']} / {b['replacement_chars']} |")
    lines.append(f"\napp.py identical with the switch on and off: {yn[on['app.py']['text'] == off['app.py']['text']]}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
