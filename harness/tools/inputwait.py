"""Say when a shell command asked for input it never got (flag bash_input_notes, tools round 117).

The bash tool runs commands with stdin closed. A command that asks a question (rm -i, cp -i, an installer's
"Continue? [Y/n]", a script's input(), read -p) reads an empty answer at once. Some stop with an error; many take
the default and exit 0 having done nothing, and the model reads exit 0 as done. RECEIPT (arXiv 2611.01930, in the
ideas log) found 7 of 8 harnesses close input this way and 11.5% of prompting commands exit 0 without acting;
with a notice naming the program, its question and whether it stopped, false successes over 225 runs fell from 34
to 9 against a one-line notice's 20.

After a bash call, this module looks at the end of the output (the last non-empty line before the exit-code line;
a prompt prints no newline, so what the program does next lands on the same line) for a question: a [y/N]-style choice, "(yes/no)", "Are you sure", "Continue?", "remove ... ?", "Overwrite",
"Password:", "Press Enter", "Enter ...:" and the like; anywhere in the output it looks for an end-of-input error
from a read (Python's EOFError on input, "read: EOF", "not a tty", "Inappropriate ioctl for device"). When one
is found it adds one note: the program, the question as printed, the exit code, that the answer was empty, and
how to answer in the command itself, or to ask the user first when the step needs their approval. Nothing is
re-run. Output that merely contains such words earlier (a log, a grep of the source) is not matched, since only
the last line counts, and commands that print text (cat, grep, echo, head, tail, less, sed -n, git log/show/diff)
are skipped.
"""
from __future__ import annotations

import re
import shlex

from ..config import register_flag

FLAG = register_flag("bash_input_notes", "When a bash command's output ends with a question it asked (y/N choices, "
                     "Are you sure, Continue?, Password:, Press Enter) or shows an end-of-input error from a read, "
                     "note the program, the question and the exit code: commands here get no input", area="tools")

_PROMPT = re.compile(
    r"(\[\s*[yY](?:es)?\s*/\s*[nN]o?\s*\]|\(\s*[yY](?:es)?\s*/\s*[nN]o?\s*\)|\[\s*[nN]\s*/\s*[yY]\s*\]|"
    r"\(\s*[yY]/[nN]/[aAqQ].*?\)|\byes/no\b|\[y\]es\b|"
    r"\bare you sure\b.*\?|\b(?:continue|proceed|overwrite|replace|remove|delete|discard|confirm|descend|rename|retry|skip|abort)\b[^\n]{0,80}\?\s*$|"
    r"(?:^|\s)(?:password|passphrase|username|user name|token|otp)(?: for [^:]{1,60})?\s*:\s*$|"
    r"\bpress (?:any key|enter|return)\b|"
    r"\b(?:enter|type|choose|select|pick)\b[^\n]{0,60}[:?]\s*$|\[\d+(?:-\d+)?\]\s*[:?]?\s*$|^[?›✔]\s+\S.*[:?]\s*$)",
    re.I)
_EOF = re.compile(
    r"(EOFError: EOF when reading a line|\bread: EOF\b|\bnot a tty\b|Inappropriate ioctl for device|"
    r"end of file on standard input|\bno input\b.*\bstdin\b|stdin is not a terminal|"
    r"the input device is not a TTY|\(EOF or read error|^Abort(?:ed)?[.!]?$|termios\.error)", re.I | re.M)
_CODE_LINE = re.compile(r"\binput\(|\bread\s+-|\bgetpass\(|^\s*File \"|^\s*[~^]+\s*$|\('|\(\"")
_EXIT = re.compile(r"^\[exit code (-?\d+)[^\]]*\]\s*$")
_PRINTERS = {"cat", "grep", "rg", "echo", "printf", "head", "tail", "less", "more", "sed", "awk", "jq", "ls", "find",
             "wc", "sort", "uniq", "diff", "tree", "nl", "column", "strings"}
_WRAPPERS = {"sudo", "env", "nohup", "time", "timeout", "nice", "command", "exec", "xargs", "stdbuf"}


def program(cmd: str) -> str:
    """The program a command runs, past env assignments and wrappers: in the last step of an && / ; chain, the
    first pipeline stage that is not a printer (cmd | tee log names cmd)."""
    last = re.split(r"\s*(?:&&|\|\||;)\s*", cmd.strip())[-1]
    stages = [st for st in re.split(r"(?<!\|)\|(?!\|)", last) if st.strip()] or [last]
    stage = next((st for st in stages if _name(st) not in _PRINTERS | {"tee"}), stages[-1])
    return _name(stage, full=True)


def _name(stage: str, full: bool = False) -> str:
    try:
        words = shlex.split(stage)
    except ValueError:
        words = stage.split()
    i = 0
    while i < len(words):
        w = words[i]
        if re.fullmatch(r"[A-Za-z_]\w*=.*", w):  # VAR=value
            i += 1
        elif w in _WRAPPERS:
            i += 1
            while i < len(words) and (words[i].startswith("-") or re.fullmatch(r"[\d.]+[smhd]?", words[i])):
                i += 1
        else:
            break
    if i >= len(words):
        return ""
    w = words[i].rsplit("/", 1)[-1]
    if not full:
        return w
    if w in ("python", "python3", "node", "ruby", "perl", "bash", "sh") and i + 1 < len(words) \
            and not words[i + 1].startswith("-"):
        return f"{w} {words[i + 1]}"
    if w == "git" and i + 1 < len(words):
        return f"git {words[i + 1]}"
    return w


def _skip(cmd: str) -> bool:
    stages = re.split(r"\s*(?:&&|\|\||;|\|)\s*", cmd.strip())
    progs = [_name(s) for s in stages if s]
    gitprint = re.search(r"\bgit\s+(?:log|show|diff|grep|blame)\b", cmd)
    return bool(progs) and (all(p in _PRINTERS for p in progs if p) or bool(gitprint))


def find(cmd: str, out: str) -> tuple[str, str, int | None] | None:
    """(program, question, exit code or None) when the output shows an unanswered question."""
    if not out or _skip(cmd):
        return None
    fed = bool(re.search(r"(?<!\|)\|(?!\|)|<<|(?<![<0-9])<(?!\()\s*\S", cmd))  # input piped or redirected in
    lines = [ln.rstrip() for ln in out.split("\n")]
    code = None
    tail: list[str] = []
    for ln in reversed(lines):
        s = ln.strip()
        if not s:
            continue
        m = _EXIT.match(s)
        if m and code is None and not tail:
            code = int(m.group(1))
            continue
        if s.startswith("[harness]") or s.startswith("[") and s.endswith("]") and "exit" in s:
            continue
        tail.append(s)
        if len(tail) == 1:  # the prompt has no newline, so the program's reaction joins its line
            break
    question = ""
    for s in ([] if fed else tail):  # with input given, a prompt left last is usually one that was answered
        # the prompt and the program's reaction can share one line ("Continue? [Y/n] Abort.")
        if _PROMPT.search(s) and not _CODE_LINE.search(s) and not s.startswith(("{", "[", "\"", "<")):
            question = s
            break
    if not question:
        e = _EOF.search(out)
        if not e:
            return None
        # the printed prompt, if any (stdout comes before a traceback on stderr), else the error itself
        asked = [ln.strip() for ln in lines if ln.strip() and _PROMPT.search(ln) and not _CODE_LINE.search(ln)]
        question = asked[-1] if asked else e.group(0)
    if code is None and re.search(r"\[exit code (-?\d+)", out):
        code = int(re.search(r"\[exit code (-?\d+)", out).group(1))
    return program(cmd) or "the command", question[:160], code if code is not None else 0


def note(cmd: str, out: str) -> str:
    hit = find(cmd, out)
    if not hit:
        return ""
    prog, q, code = hit
    if code == 0:
        how = ("It exited with code 0 all the same, so check whether it did the step it asked about before "
               "counting it done.")
    else:
        how = f"It stopped with exit code {code}."
    return (f"[harness] {prog} asked for input: \"{q}\". Commands here get no input, so it read an empty answer. "
            f"{how} To answer, give the answer in the command itself (a flag such as --yes or -y, or pipe it in: "
            "printf 'y\\n' | ...); if the step needs the user's approval, ask them first.")
