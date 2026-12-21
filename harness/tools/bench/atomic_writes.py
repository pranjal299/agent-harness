"""Bench for atomic_writes (tools round 103): does a failed or interrupted write leave a cut-off file?

PromptCrash (Purdue/UCSD, ideas log Dec 21) found that file saves done by scripts or plain writes caused 82 of
147 file-related crash bugs in two agent CLIs, while their built-in atomic edits caused none. Three tests,
each through the real write_file tool in a child process, with the flag off and on:
- full disk: a 1 MB tmpfs (in a user namespace), a 300 KB file, and a 2 MB rewrite that cannot fit;
- killed mid-write: a 40 MB rewrite of a 1 MB file, the writer killed with SIGKILL after a random delay over the 0.6 to 0.8 s the call takes
  (20 trials); a trial is corrupt when the file is neither the old nor the new content;
- side effects: file mode kept, a hard link still shared, a symlink still a symlink, no temp files left.

Run: PYTHONPATH=. python3 -m harness.tools.bench.atomic_writes
"""
from __future__ import annotations

import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CHILD = r'''
import sys
from pathlib import Path
from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall
ws, flag, size = Path(sys.argv[1]), sys.argv[2] == "on", int(sys.argv[3])
cfg = HarnessConfig.full() if flag else HarnessConfig.full().without("atomic_writes")
a = Agent(ScriptedModel([]), ws, cfg)
a._execute_call(ToolCall("r", "read_file", {"path": "data.txt", "limit": 1}))
print("READY", flush=True)
out = a._execute_call(ToolCall("w", "write_file", {"path": "data.txt", "content": "N" * size}))[1]
print(str(out)[:200], flush=True)
'''


def _env():
    return {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"}


def full_disk(flag: str) -> dict:
    d = Path(tempfile.mkdtemp())
    child = d / "child.py"
    child.write_text(CHILD)
    ws = d / "ws"
    ws.mkdir()
    script = (f'mount -t tmpfs -o size=1m tmpfs "{ws}" && head -c 300000 /dev/zero | tr "\\0" O > "{ws}/data.txt" && '
              f'{sys.executable} "{child}" "{ws}" {flag} 2000000; '
              f'python3 -c "import sys;t=open(sys.argv[1]).read();print(\'STATE\', len(t), set(t))" "{ws}/data.txt"; '
              f'ls -a "{ws}" | grep -c harness-tmp || true')
    try:
        p = subprocess.run(["unshare", "-r", "-m", "sh", "-c", script], capture_output=True, text=True, timeout=120,
                           env=_env())
    finally:
        shutil.rmtree(d, ignore_errors=True)
    out = p.stdout
    state = next((l for l in out.splitlines() if l.startswith("STATE")), "STATE ?")
    n = state.split()[1]
    return {"intact": n == "300000", "length_after": n, "message": next((l for l in out.splitlines()
                                                                           if "Edit NOT applied" in l or "Wrote" in l
                                                                           or "Error" in l), "")[:120]}


def killed(flag: str, trials: int = 20, seed: int = 7) -> dict:
    rng = random.Random(seed)
    corrupt, temps = 0, 0
    old = "O" * 1_000_000
    size = 40_000_000
    for _ in range(trials):
        d = Path(tempfile.mkdtemp())
        try:
            (d / "data.txt").write_text(old)
            (d / "child.py").write_text(CHILD)
            p = subprocess.Popen([sys.executable, str(d / "child.py"), str(d), flag, str(size)], stdout=subprocess.PIPE,
                                 text=True, env=_env())
            p.stdout.readline()  # READY
            time.sleep(rng.uniform(0.0, 0.9))
            p.send_signal(signal.SIGKILL)
            p.wait()
            p.stdout.close()
            t = (d / "data.txt").read_text()
            corrupt += not (t == old or (len(t) == size and set(t) == {"N"}))
            temps += sum(1 for f in os.listdir(d) if f.endswith(".harness-tmp"))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return {"corrupt": corrupt, "trials": trials, "temp_files_left": temps}


def side_effects(flag: str) -> dict:
    from harness import Agent, HarnessConfig
    from harness.models.scripted import ScriptedModel
    from harness.types import ToolCall
    d = Path(tempfile.mkdtemp())
    try:
        (d / "run.sh").write_text("#!/bin/sh\necho a\n")
        os.chmod(d / "run.sh", 0o755)
        (d / "a.txt").write_text("a\n")
        os.link(d / "a.txt", d / "b.txt")
        (d / "real.txt").write_text("r\n")
        os.symlink("real.txt", d / "link.txt")
        cfg = HarnessConfig.full() if flag == "on" else HarnessConfig.full().without("atomic_writes")
        a = Agent(ScriptedModel([]), d, cfg)
        for f, c in (("run.sh", "#!/bin/sh\necho b\n"), ("a.txt", "a2\n"), ("link.txt", "r2\n"), ("new.txt", "n\n")):
            a._execute_call(ToolCall("r", "read_file", {"path": f})) if (d / f).exists() else None
            a._execute_call(ToolCall("w", "write_file", {"path": f, "content": c}))
        return {"mode_kept": oct(os.stat(d / "run.sh").st_mode & 0o777) == "0o755",
                "hard_link_shared": (d / "b.txt").read_text() == "a2\n",
                "symlink_kept": os.path.islink(d / "link.txt") and (d / "real.txt").read_text() == "r2\n",
                "new_file_mode": oct(os.stat(d / "new.txt").st_mode & 0o777),
                "temp_files_left": sum(1 for f in os.listdir(d) if f.endswith(".harness-tmp"))}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def run(trials: int = 20) -> dict:
    return {flag: {"full_disk": full_disk(flag), "killed": killed(flag, trials), "side_effects": side_effects(flag)}
            for flag in ("off", "on")}


if __name__ == "__main__":
    for k, v in run().items():
        print(k, v)
