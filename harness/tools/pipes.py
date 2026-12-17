"""bash_pipe_status and bash_exit_meaning: say what a shell exit code hides.

A pipe's exit code is its last command's. `python -m pytest | tail -20` reports 0 when the tests fail, because
`tail` succeeded, and the model reads the failure only if the tail happens to show it. With bash_pipe_status on,
a command whose last pipeline has more than one stage runs under bash with a short trailer that writes
${PIPESTATUS[@]} to a file; when an earlier stage failed, the result says which one and with what code.
Failures that mean nothing are left out: SIGPIPE (141, a stage stopped early because `head` closed the pipe),
and exit 1 from grep-like tools (no match) and diff/cmp (inputs differ).

bash_exit_meaning adds a few words to codes that print little or nothing themselves: 137 (killed, often for
memory), 139 (segfault), 134 (abort), 143 (terminated), 124 (timeout(1) expired), 126 and 127.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import tempfile

from ..config import register_flag

PIPE = register_flag("bash_pipe_status", "When a bash command ends in a pipe (`pytest | tail`), run it under bash, "
                     "record every stage's exit code (PIPESTATUS) and, when an earlier stage failed, say which one "
                     "and its code, since the exit code shown is only the last stage's and hides the failure; "
                     "SIGPIPE and grep/diff exit 1 are left out (Cline: explicit exit status in shell results)",
                     area="tools")
MEANING = register_flag("bash_exit_meaning", "Explain exit codes that print little themselves (137 killed, often "
                        "out of memory; 139 segfault; 124 timeout; 127 not found; ...) in the bash result's exit "
                        "code line", area="tools")

SIGPIPE = 141
# exit 1 from these is an answer, not a failure: no match / inputs differ / test false
_ONE_OK = {"grep", "egrep", "fgrep", "zgrep", "rg", "ag", "ack", "git-grep", "diff", "cmp", "comm", "test", "[",
           "pgrep", "which", "command"}
MEANINGS = {
    124: "timed out (the `timeout` command stopped it)",
    126: "found but not executable (check permissions or the interpreter line)",
    127: "command not found",
    130: "interrupted (SIGINT)",
    134: "aborted (SIGABRT), often a failed assertion in native code",
    137: "killed with SIGKILL, often for running out of memory",
    139: "crashed with a segmentation fault (SIGSEGV)",
    143: "terminated (SIGTERM)",
}
_SEPS = (";", "\n", "&&", "||", "&")


def pipelines(cmd: str) -> list[list[str]]:
    """Each top-level statement's stages, split outside quotes, $(..), (..), {..} and backticks.
    Approximate: used only to name stages in the note, never to decide what runs."""
    statements: list[list[str]] = []
    buf: list[str] = []
    cur: list[str] = []
    depth, quote, i = 0, "", 0

    def close_stage() -> None:
        nonlocal buf
        cur.append("".join(buf))
        buf = []

    def close_statement() -> None:
        nonlocal cur
        if "".join(buf).strip() or cur:
            close_stage()
            statements.append(cur)
        cur = []

    while i < len(cmd):
        c = cmd[i]
        if quote:
            buf.append(c)
            if c == "\\" and quote == '"' and i + 1 < len(cmd):
                buf.append(cmd[i + 1])
                i += 2
                continue
            if c == quote:
                quote = ""
            i += 1
            continue
        if c == "\\" and i + 1 < len(cmd):
            buf.append(cmd[i:i + 2])
            i += 2
            continue
        if c in "'\"`":
            quote = c
            buf.append(c)
            i += 1
            continue
        if c == "#" and depth == 0 and (not buf or buf[-1][-1:].isspace()):
            j = cmd.find("\n", i)
            i = len(cmd) if j < 0 else j
            continue
        if c in "({":
            depth += 1
        elif c in ")}" and depth:
            depth -= 1
        if depth == 0:
            two = cmd[i:i + 2]
            if two in ("&&", "||"):
                close_statement()
                i += 2
                continue
            if two == "|&":
                close_stage()
                i += 2
                continue
            if c == "|":
                close_stage()
                i += 1
                continue
            redirect = c == "&" and ((buf and buf[-1].endswith(">")) or cmd[i + 1:i + 2] == ">")  # 2>&1, &>f
            if c in ";\n&" and not redirect:
                close_statement()
                i += 1
                continue
        buf.append(c)
        i += 1
    close_statement()
    return [[_strip_words(x) for x in st] for st in statements if any(_strip_words(x) for x in st)]


_RESERVED = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "time"}


def _strip_words(stage: str) -> str:
    """Drop reserved words a loop or if puts in front of a stage (`do pytest | tail` -> `pytest`)."""
    words = stage.strip().split(" ", 1)
    while words and words[0] in _RESERVED:
        words = words[1].strip().split(" ", 1) if len(words) > 1 else []
    return " ".join(words).strip()


def last_pipeline(cmd: str) -> list[str]:
    """The stages of the command's last statement, as written (approximate parse)."""
    found = pipelines(cmd)
    return found[-1] if found else []


def _program(stage: str) -> str:
    try:
        words = shlex.split(stage, comments=False)
    except ValueError:
        words = stage.split()
    while words and ("=" in words[0] and not words[0].startswith("=")):  # VAR=x cmd
        words = words[1:]
    while words and words[0] in ("sudo", "time", "nice", "env", "command", "exec", "xargs", "nohup"):
        head = words[0]
        words = words[1:]
        while words and words[0].startswith("-"):
            words = words[1:]
        if head == "xargs":
            break
    if not words:
        return ""
    name = os.path.basename(words[0])
    if name == "git" and len(words) > 1 and words[1] == "grep":
        return "git-grep"
    return name


def benign(stage: str, code: int) -> bool:
    if code in (0, SIGPIPE):
        return True
    prog = _program(stage)
    if code == 1 and prog in _ONE_OK:
        return True
    words = stage.split()
    if code == 123 and words and os.path.basename(words[0]) == "xargs" and prog in _ONE_OK:
        return True  # xargs reports 123 when grep found nothing in some batch
    return False


def wants_status(cmd: str) -> bool:
    stripped = cmd.rstrip()
    if stripped.endswith("&") and not stripped.endswith("&&"):
        return False  # a backgrounded pipe has no status yet
    return any(len(p) > 1 for p in pipelines(cmd)) and shutil.which("bash") is not None


# DEBUG fires before each simple command with the previous pipeline's PIPESTATUS still set, so it logs every
# multi-stage pipeline (consecutive repeats once); EXIT adds the last one. Neither changes $? or the exit code.
_PRELUDE = ("trap '__hq=\"${PIPESTATUS[*]}\"; printf \"%s\\n\" \"${__hl[@]}\" \"F $__hq\" > \"$HARNESS_PS_FILE\" "
            "2>/dev/null' EXIT; trap '__hp=\"${PIPESTATUS[*]}\"; if [[ $__hp == *\" \"* && $__hp != \"$__hlast\" ]]; "
            "then __hlast=$__hp; __hl+=(\"$__hp\"); fi' DEBUG\n")


def prepare(cmd: str, env: dict) -> tuple[str, str | None]:
    """(command to run, status file). The command runs under bash with two traps that record pipe statuses."""
    fd, path = tempfile.mkstemp(prefix="harness-ps-")
    os.close(fd)
    env["HARNESS_PS_FILE"] = path
    return "exec bash -c " + shlex.quote(_PRELUDE + cmd), path


def read_status(path: str | None) -> list[list[int]] | None:
    """Every multi-stage pipeline status logged, in run order, then the final one."""
    if not path:
        return None
    try:
        with open(path) as fh:
            text = fh.read()
    except OSError:
        return None
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    out: list[list[int]] = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("F"):
            line = line[1:].strip()
        if not line:
            continue
        try:
            codes = [int(x) for x in line.split()]
        except ValueError:
            continue
        if len(codes) > 1 and (not out or out[-1] != codes):
            out.append(codes)
    return out


def _short(stage: str, n: int = 60) -> str:
    s = " ".join(stage.split())
    return s if len(s) <= n else s[:n - 3] + "..."


_CUTS = {"head", "less", "more"}


def _cuts_early(stage: str) -> bool:
    """A stage that may stop reading before its input ends, so an earlier writer can die of a broken pipe."""
    prog = _program(stage)
    if prog in _CUTS:
        return True
    if prog in ("grep", "egrep", "rg") and re.search(r"(^|\s)(-[a-zA-Z]*[qm]|--max-count|--quiet)", stage):
        return True
    return prog == "sed" and bool(re.search(r"\dq|\bq\b", stage))


def pipe_note(cmd: str, status: list[list[int]] | None, meaning: bool = False, output: str = "") -> str:
    """'' unless some stage before the last of a pipeline failed in a way that matters."""
    if not status:
        return ""
    multi = [p for p in pipelines(cmd) if len(p) > 1]
    used: set[int] = set()
    parts = []
    for codes in status:
        stages: list[str] = []
        for k, p in enumerate(multi):  # the next unused pipeline with this many stages, in text order
            if k not in used and len(p) == len(codes):
                used.add(k)
                stages = p
                break
        else:
            same = [p for p in multi if len(p) == len(codes)]
            stages = same[-1] if len(same) == 1 else []  # a loop ran it again
        for k, code in enumerate(codes[:-1]):
            stage = stages[k] if stages else ""
            if benign(stage, code):
                continue
            what = f"`{_short(stage)}`" if stage else f"stage {k + 1} of a {len(codes)}-stage pipe"
            extra = f" ({MEANINGS[code]})" if meaning and code in MEANINGS else ""
            cut = ""
            if stages and code in (1, 120) and any(_cuts_early(s) for s in stages[k + 1:]):
                if "BrokenPipeError" in output or "Broken pipe" in output:
                    continue  # its own message says the reader closed the pipe
                cut_by = next(s for s in stages[k + 1:] if _cuts_early(s))
                cut = f", which may only mean `{_short(cut_by, 30)}` stopped reading early"
            last = f"`{_short(stages[-1], 30)}`" if stages else "its last stage"
            parts.append(f"{what} exited {code}{extra}{cut}; the pipe reports only {last}'s exit code "
                         f"({codes[-1]})")
    if not parts:
        return ""
    return "[pipe: " + ". ".join(dict.fromkeys(parts)) + "]"


def exit_line(code: int, meaning: bool) -> str:
    if meaning:
        if code in MEANINGS:
            return f"[exit code {code}: {MEANINGS[code]}]"
        if code < 0:
            return f"[exit code {code}: the shell was killed by signal {-code}]"
    return f"[exit code {code}]"
