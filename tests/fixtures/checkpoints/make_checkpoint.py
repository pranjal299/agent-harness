"""Run in an OLD checkout: write a mid-run checkpoint with the harness of that version."""
import json, os, shutil, sys, tempfile
from pathlib import Path
from harness.agent import Agent
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
ws = Path(tempfile.mkdtemp(prefix="ck_"))
(ws / "notes.txt").write_text("alpha\nbeta\n")
cfg = HarnessConfig.full()
cfg.checkpointing = True
cfg.max_steps = 3
script = [[call("read_file", path="notes.txt")],
          [call("write_file", path="out.txt", content="ALPHA\n")],
          [call("bash", command="echo gamma >> notes.txt && cat notes.txt")],
          "done"]
a = Agent(ScriptedModel(script), ws, cfg)
r = a.run("Uppercase the first line of notes.txt into out.txt, then append gamma to notes.txt.")
print("steps", r.steps, "error", r.error)
ck = ws / ".harness" / "checkpoint.json"
shutil.copy(ck, out / "checkpoint.json")
for f in ("notes.txt", "out.txt"):
    shutil.copy(ws / f, out / f)
print(len(json.loads(ck.read_text())["messages"]), "messages")
