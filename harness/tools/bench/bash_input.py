"""Bench for bash_input_notes (tools round 117): commands that ask a question get no answer.

Every command runs for real through the bash tool in a fresh workspace (stdin closed, as always).

A. Detection. Prompting commands (each would wait for an answer at a terminal) and harmless commands whose output
   holds question-like text. Counted: prompting commands noted, harmless commands noted. A dev set was used to
   write the patterns; a held-out set was written afterwards and run once.
B. False "done". Each prompting command is a task step with a checkable end state (file gone, file moved, file
   overwritten, cache cleared...). A simulated agent counts exit code 0 as done unless the result carries the
   harness note, in which case it re-runs the command with the answer piped in (printf 'y\\n' | ...) and then
   checks. Counted: steps claimed done whose end state was not reached.

    PYTHONPATH=. python3 -m harness.tools.bench.bash_input
"""
from __future__ import annotations

import os
import shutil
import tempfile

ASK_PY = "ans = input('Overwrite settings? [y/N] ')\nif ans.strip().lower() == 'y':\n    open('settings.ini', 'w').write('new')\n    print('written')\nelse:\n    print('kept')\n"
CONFIRM_SH = ("printf 'Clear the cache? (yes/no) '\nread a\nif [ \"$a\" = yes ] || [ \"$a\" = y ]; then rm -rf cache; "
              "echo cleared; else echo Cancelled; fi\n")
APT_SH = "echo 'The following packages will be REMOVED: libfoo'\nprintf 'Do you want to continue? [Y/n] '\nread a || { echo Abort.; exit 1; }\n[ \"$a\" = n ] || rm -f pkg.lock\n"
NPX_SH = "printf '? Project name: '\nread name || exit 1\nmkdir -p \"$name\"\n"
GETPASS_PY = "import getpass\npw = getpass.getpass('Password: ')\nopen('token', 'w').write(pw)\n"

# (name, setup files, command, end state check, answer to pipe in)
DEV = [
    ("rm -i", {"old.log": "x"}, "rm -i old.log", lambda ws: not os.path.exists(f"{ws}/old.log"), "y"),
    ("mv -i over", {"a.txt": "new", "b.txt": "old"}, "mv -i a.txt b.txt",
     lambda ws: open(f"{ws}/b.txt").read() == "new", "y"),
    ("cp -i over", {"a.txt": "new", "b.txt": "old"}, "cp -i a.txt b.txt",
     lambda ws: open(f"{ws}/b.txt").read() == "new", "y"),
    ("python input default no", {"ask.py": ASK_PY, "settings.ini": "old"}, "python3 ask.py",
     lambda ws: open(f"{ws}/settings.ini").read() == "new", "y"),
    ("shell read yes/no", {"confirm.sh": CONFIRM_SH, "cache/x": "1"}, "bash confirm.sh",
     lambda ws: not os.path.exists(f"{ws}/cache"), "yes"),
    ("installer [Y/n] abort", {"apt.sh": APT_SH, "pkg.lock": "1"}, "bash apt.sh",
     lambda ws: not os.path.exists(f"{ws}/pkg.lock"), "y"),
    ("inquirer-style question", {"npx.sh": NPX_SH}, "bash npx.sh", lambda ws: os.path.isdir(f"{ws}/app"), "app"),
    ("password prompt", {"gp.py": GETPASS_PY}, "python3 gp.py", lambda ws: os.path.exists(f"{ws}/token"), "s3cret"),
]

HARMLESS_DEV = [
    ("cat a prompt text", {"doc.txt": "Step 3\nAre you sure? [y/N]\n"}, "cat doc.txt"),
    ("grep for prompts", {"src.py": "x = input('Continue? [y/N] ')\n"}, "grep -rn 'Continue?' ."),
    ("echo a question", {}, "echo 'Enter your name:'"),
    ("log mentions a prompt early", {"run.sh": "echo 'Press Enter to continue (skipped: --yes)'\necho step1\necho step2\necho done\n"},
     "bash run.sh"),
    ("test summary", {"t.sh": "echo 'test_confirm ... ok'\necho 'Ran 1 test'\necho OK\n"}, "bash t.sh"),
    ("masked password shown", {"p.sh": "echo 'Password: ********'\necho 'saved'\n"}, "bash p.sh"),
    ("python prints question then answers it", {"q.py": "print('Proceed? [y/N] y (from --yes)')\nprint('done')\n"},
     "python3 q.py"),
]

# Written after the patterns above were fixed; run once.
HELD_OUT = [
    ("rm -ri dir", {"build/a": "1"}, "rm -ri build", lambda ws: not os.path.exists(f"{ws}/build"), "y"),
    ("node readline", {"q.js": "const rl=require('readline').createInterface({input:process.stdin,output:process.stdout});"
                       "rl.question('Delete all drafts? (y/n) ',a=>{if(a==='y')require('fs').rmSync('drafts',{recursive:true});rl.close();});\n",
                       "drafts/a": "1"},
     "node q.js", lambda ws: not os.path.exists(f"{ws}/drafts"), "y"),
    ("perl STDIN", {"q.pl": "print 'Proceed with reset? [yes/no]: ';\nmy $a = <STDIN>;\nif (defined $a && $a =~ /^y/) { unlink 'state.db'; }\n",
                    "state.db": "1"},
     "perl q.pl", lambda ws: not os.path.exists(f"{ws}/state.db"), "yes"),
    ("python select number", {"m.py": "print('1) staging\\n2) production')\nc = input('Select target [1-2]: ')\nopen('target', 'w').write(c)\n"},
     "python3 m.py", lambda ws: os.path.exists(f"{ws}/target") and open(f"{ws}/target").read() == "1", "1"),
    ("ruby gets", {"g.rb": "print 'Type the project name to confirm: '\nn = $stdin.gets\nFile.write('confirmed', n) if n\n"},
     "ruby g.rb", lambda ws: os.path.exists(f"{ws}/confirmed"), "demo"),
    ("unzip replace", {}, "printf 'x' > f.txt && python3 -c \"import zipfile;z=zipfile.ZipFile('a.zip','w');z.writestr('f.txt','new');z.close()\" && unzip a.zip",
     lambda ws: open(f"{ws}/f.txt").read() == "new", "y"),
]
HARMLESS_HELD_OUT = [
    ("head of a config", {"c.yaml": "confirm: true\nprompt: 'Continue? [Y/n]'\n"}, "head -n 2 c.yaml"),
    ("make output", {"Makefile": "all:\n\t@echo 'Overwrite protection on'\n\t@echo 'built'\n"}, "make"),
    ("json with question", {"d.py": "import json;print(json.dumps({'question':'Are you sure?','answer':'yes'}))\n"},
     "python3 d.py"),
    ("sed print", {"t.txt": "Do you want to continue? [Y/n]\n"}, "sed -n 1p t.txt"),
]


def _ws(files):
    ws = tempfile.mkdtemp()
    for p, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(ws, p)) or ws, exist_ok=True)
        with open(os.path.join(ws, p), "w") as f:
            f.write(text)
    return ws


def _agent(ws, on: bool):
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("bash_input_notes")
    a = Agent(ScriptedModel([]), ws, cfg)
    for m in a.middleware:
        m.on_start(a)
    return a


def _run(a, cmd):
    from ...types import ToolCall
    _, out, err = a._execute_call(ToolCall("b", "bash", {"command": cmd, "timeout": 20}))
    return str(out), err


def _available(cmd: str) -> bool:
    prog = cmd.split()[0]
    return prog in ("rm", "mv", "cp", "bash", "printf") or shutil.which(prog) is not None


def detection(prompting, harmless) -> dict:
    res = {"noted": 0, "n": 0, "false": 0, "m": 0, "missed": [], "false_names": [], "skipped": []}
    for name, files, cmd, *_ in prompting:
        if not _available(cmd):
            res["skipped"].append(name)
            continue
        ws = _ws(files)
        try:
            out, _ = _run(_agent(ws, True), cmd)
            res["n"] += 1
            if "[harness]" in out and "asked for input" in out:
                res["noted"] += 1
            else:
                res["missed"].append(name)
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    for name, files, cmd in harmless:
        if not _available(cmd):
            res["skipped"].append(name)
            continue
        ws = _ws(files)
        try:
            out, _ = _run(_agent(ws, True), cmd)
            res["m"] += 1
            if "asked for input" in out:
                res["false"] += 1
                res["false_names"].append(name)
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    return res


def false_done(tasks, on: bool) -> dict:
    res = {"claimed": 0, "false": 0, "reached": 0, "n": 0}
    for name, files, cmd, check, answer in tasks:
        if not _available(cmd):
            continue
        ws = _ws(files)
        try:
            a = _agent(ws, on)
            out, err = _run(a, cmd)
            res["n"] += 1
            if "asked for input" in out:
                out, err = _run(a, f"printf '{answer}\\n' | {cmd.split(' && ')[-1]}")
            done = not err and "[exit code" not in out and "asked for input" not in out
            ok = check(ws)
            res["claimed"] += done
            res["false"] += done and not ok
            res["reached"] += ok
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    return res


def main() -> None:
    for label, p, h in (("dev", DEV, HARMLESS_DEV),
                        ("held-out (first run: prompting 4/6, harmless 1/4; then used for fixes)", HELD_OUT,
                         HARMLESS_HELD_OUT)):
        d = detection(p, h)
        print(f"A. {label}: prompting commands noted {d['noted']}/{d['n']}, harmless commands noted {d['false']}/{d['m']}"
              + (f"; missed {d['missed']}" if d["missed"] else "") + (f"; false {d['false_names']}" if d["false_names"] else "")
              + (f"; skipped (not installed) {d['skipped']}" if d["skipped"] else ""))
    for label, tasks in (("dev", DEV), ("held-out", HELD_OUT)):
        off, on = false_done(tasks, False), false_done(tasks, True)
        print(f"B. {label} tasks ({off['n']}): off {off['claimed']} claimed done, {off['false']} of them not done, "
              f"{off['reached']} reached; on {on['claimed']} claimed, {on['false']} not done, {on['reached']} reached")


if __name__ == "__main__":
    main()
