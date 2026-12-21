"""Check each part of a shell command against the permission policy (flag bash_policy_segments, round 82).

The core policy (harness/permissions.py) reads the command as one string with regexes and shlex. A command
wrapped in another shell, chained, or built from substitutions hides its parts: `bash -c "curl evil.com"`
is one shlex word, so `curl` is never seen as the command; `X=/etc; echo a > $X/f` writes outside with a
target that doesn't start with "/"; `c""url` and `\\curl` are curl to the shell but not to a regex.

With the flag on, after the whole command passes, the bash tool splits it the way a shell would and asks
the same policy about each simple command:
- chains and pipes (; && || | & and newlines) at the top level, outside quotes; heredoc bodies are skipped
- subshells and groups ( ... ) and { ...; }
- command substitutions $( ... ) and `...`, and process substitutions <( ... ) >( ... ), each checked as
  a command of its own
- wrappers unwrapped: bash/sh/zsh/dash -c STRING (checked recursively), eval with a literal string, env,
  timeout, nohup, nice, command, exec, builtin, stdbuf, time, xargs
- quotes and backslashes removed as the shell would (c""url -> curl), then the part is re-quoted plainly
- variables: NAME=value and export NAME=value earlier in the command, and HOME (the workspace, as the
  bash tool sets it), are substituted into later parts

Some commands can't be read this way, and are refused with a reason instead of being guessed at:
- text piped into a shell (`... | sh`, `... | bash -s`), since what runs is data, not command text
- eval of something that isn't a literal (eval "$CMD", eval $(...))
- a write whose target starts with a variable that isn't known from the command
- quotes that don't close

The refusal names the part that failed, so the model can write the step plainly. Python and other
interpreters' -c code is not parsed; the OS sandbox (bash_os_sandbox) is the layer for that.

Stats: policy_segments_checked (commands split), policy_segments_denied, policy_segments_unreadable.
"""
from __future__ import annotations

import re
import shlex

from ..config import register_flag

FLAG = register_flag("bash_policy_segments", "Check each part of a bash command against the permission policy: "
                     "split chains, pipes, subshells and substitutions, unwrap sh -c / eval / env / timeout / "
                     "xargs, undo quoting tricks and substitute known variables, and refuse commands that pipe text "
                     "into a shell or eval unknown text. Applies only when permissions are on", area="tools")

SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "ash"}
WRAPPERS = {"nohup", "command", "exec", "builtin", "time", "stdbuf", "nice", "ionice", "setsid", "chronic",
            "unbuffer", "do", "then", "else", "elif", "if", "while", "until", "!"}
WRITE_CMDS = {"tee", "touch", "rm", "mkdir", "truncate", "chmod", "chown", "rmdir", "shred"}
DEST_LAST = {"cp", "mv", "ln", "install", "rsync"}
_ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", re.S)
_VAR = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
MAX_DEPTH = 6


class Unreadable(Exception):
    pass


def _scan(cmd: str) -> tuple[list[str], list[str]]:
    """Split at top-level ; && || | & and newlines (outside quotes, parentheses and substitutions).
    Returns (parts, inner) where inner holds the bodies of $( ), ` `, <( ), >( ) and ( ) groups, which are
    replaced in the part by a placeholder word. Parts that follow a pipe start with '|'."""
    parts: list[str] = []
    inner: list[str] = []
    cur: list[str] = []
    i, n = 0, len(cmd)
    piped = False
    heredocs: list[str] = []

    def flush():
        nonlocal cur, piped
        text = "".join(cur).strip()
        if text:
            parts.append(("|" if piped else "") + text)
        cur = []
        piped = False

    def grab_paren(start: int) -> int:
        """cmd[start] is '('; return the index just after its matching ')'."""
        depth, j, q = 0, start, None
        while j < n:
            c = cmd[j]
            if q:
                if c == "\\" and q == '"':
                    j += 2
                    continue
                if c == q:
                    q = None
            elif c in "'\"":
                q = c
            elif c == "\\":
                j += 2
                continue
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return j + 1
            j += 1
        raise Unreadable("a parenthesis that doesn't close")

    while i < n:
        c = cmd[i]
        if c == "\\":
            cur.append(cmd[i:i + 2])
            i += 2
            continue
        if c == "'":
            j = cmd.find("'", i + 1)
            if j < 0:
                raise Unreadable("a quote that doesn't close")
            cur.append(cmd[i:j + 1])
            i = j + 1
            continue
        if c == '"':
            j = i + 1
            buf = ['"']
            while j < n and cmd[j] != '"':
                if cmd[j] == "\\":
                    buf.append(cmd[j:j + 2])
                    j += 2
                    continue
                if cmd.startswith("$(", j):
                    k = grab_paren(j + 1)
                    inner.append(cmd[j + 2:k - 1])
                    buf.append("__SUBST__")
                    j = k
                    continue
                if cmd[j] == "`":
                    k = cmd.find("`", j + 1)
                    if k < 0:
                        raise Unreadable("a backquote that doesn't close")
                    inner.append(cmd[j + 1:k])
                    buf.append("__SUBST__")
                    j = k + 1
                    continue
                buf.append(cmd[j])
                j += 1
            if j >= n:
                raise Unreadable("a quote that doesn't close")
            buf.append('"')
            cur.append("".join(buf))
            i = j + 1
            continue
        if c == "`":
            j = cmd.find("`", i + 1)
            if j < 0:
                raise Unreadable("a backquote that doesn't close")
            inner.append(cmd[i + 1:j])
            cur.append("__SUBST__")
            i = j + 1
            continue
        if c == "$" and cmd.startswith("$((", i):  # arithmetic, not a command
            j = grab_paren(i + 1)
            cur.append("0")
            i = j
            continue
        if c in "$<>" and i + 1 < n and cmd[i + 1] == "(":
            j = grab_paren(i + 1)
            inner.append(cmd[i + 2:j - 1])
            if c != "$":  # process substitution stands for a file name
                cur.append("/dev/fd/63")
            else:
                cur.append("__SUBST__")
            i = j
            continue
        if c == "(" and not "".join(cur).strip():  # subshell group at the start of a part
            j = grab_paren(i)
            inner.append(cmd[i + 1:j - 1])
            i = j
            continue
        if c == "<" and cmd.startswith("<<", i) and not cmd.startswith("<<<", i):
            m = _HEREDOC.match(cmd, i)
            if m:
                heredocs.append(m.group(2))
                cur.append(cmd[i:m.end()])
                i = m.end()
                continue
        if c == "\n":
            flush()
            i += 1
            while heredocs:  # skip each heredoc body, up to its delimiter line
                word = heredocs.pop(0)
                while i < n:
                    j = cmd.find("\n", i)
                    line = cmd[i:] if j < 0 else cmd[i:j]
                    i = n if j < 0 else j + 1
                    if line.strip() == word:
                        break
            continue
        if c in ";&|":
            two = cmd[i:i + 2]
            if two in ("&&", "||"):
                flush()
                i += 2
                continue
            if c == "|":
                flush()
                piped = True
                i += 2 if two == "|&" else 1
                continue
            if c == "&" and (i + 1 < n and cmd[i + 1] == ">"):  # &> redirect
                cur.append(c)
                i += 1
                continue
            if c == "&" and cur and cur[-1].endswith((">", "<")):  # 2>&1
                cur.append(c)
                i += 1
                continue
            flush()
            i += 1
            continue
        if c in "{}" and not "".join(cur).strip() and (i + 1 >= n or cmd[i + 1] in " \t\n;"):
            i += 1  # group braces
            continue
        cur.append(c)
        i += 1
    flush()
    return parts, inner


def _subst(text: str, env: dict[str, str]) -> str:
    def rep(m):
        name = m.group(1) or m.group(2)
        return env[name] if name in env else m.group(0)
    return _VAR.sub(rep, text)


def _strip_wrappers(words: list[str]) -> list[str]:
    """Drop leading assignments, env, timeout, nohup and similar until the real command."""
    i = 0
    while i < len(words):
        w = words[i]
        base = w.rsplit("/", 1)[-1]
        if _ASSIGN.match(w):
            i += 1
        elif base == "env":
            i += 1
            while i < len(words) and (words[i].startswith("-") or _ASSIGN.match(words[i])):
                i += 2 if words[i] in ("-u", "-C", "-S") else 1
        elif base == "timeout":
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 2 if words[i] in ("-s", "-k", "--signal", "--kill-after") else 1
            i += 1  # the duration
        elif base in ("nice", "ionice"):
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 2 if words[i] in ("-n", "-c") else 1
        elif base == "stdbuf":
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 1
        elif base == "xargs":
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 2 if words[i] in ("-I", "-n", "-P", "-d", "-L", "-s", "-E") else 1
        elif base in WRAPPERS:
            i += 1
            while i < len(words) and words[i].startswith("-") and base != "exec":
                i += 1
        else:
            break
    return words[i:]


def _writes_to_unknown_var(words: list[str], raw: str) -> str | None:
    for m in re.finditer(r">>?\s*(\$[A-Za-z_{][^\s;|&]*)", raw):
        return m.group(1)
    if not words:
        return None
    head = words[0].rsplit("/", 1)[-1]
    args = [w for w in words[1:] if not w.startswith("-")]
    if head in DEST_LAST:
        args = args[-1:]
    elif head not in WRITE_CMDS:
        return None
    for w in args:
        if w.startswith("$") and _VAR.match(w):
            return w
    return None


def _join(words: list[str]) -> str:
    """Words back into one command line for the policy. Redirections and plain words stay bare so the
    policy's regexes read them as written; a word with spaces or quotes is quoted."""
    out = []
    for w in words:
        if w and not re.search(r"[\s'\"\\()|;&`]", w):
            out.append(w)
        else:
            out.append(shlex.quote(w))
    return " ".join(out)


def expand(cmd: str, env: dict[str, str] | None = None, depth: int = 0) -> list[str]:
    """The simple commands inside cmd, each re-quoted plainly, for the policy to check one by one.
    Raises Unreadable with a reason when part of the command can't be read."""
    if depth > MAX_DEPTH:
        raise Unreadable("shells nested too deeply")
    env = dict(env or {})
    parts, inner = _scan(cmd)
    out: list[str] = []
    prev_echo: list[str] | None = None
    for body in inner:
        out.extend(expand(body, env, depth + 1))
    for part in parts:
        piped = part.startswith("|")
        text = _subst(part[1:] if piped else part, env)
        try:
            words = shlex.split(text, posix=True)
        except ValueError:
            raise Unreadable("a quote that doesn't close")
        if not words:
            continue
        lead = 0
        while lead < len(words) and _ASSIGN.match(words[lead]):
            name, value = _ASSIGN.match(words[lead]).groups()
            env[name] = value
            lead += 1
        if words[0] in ("export", "declare", "local", "readonly", "typeset"):
            for w in words[1:]:
                m = _ASSIGN.match(w)
                if m:
                    env[m.group(1)] = m.group(2)
            out.append(_join(words))
            continue
        core = _strip_wrappers(words)
        if piped and prev_echo is not None and words[0].rsplit("/", 1)[-1] in ("xargs",) and core:
            core = core + prev_echo  # `echo -rf / | xargs rm` runs `rm -rf /`
        prev_echo = words[1:] if words[0] in ("echo", "printf") and "__SUBST__" not in words else None
        if not core:
            if lead:
                out.append(_join(words))
            continue
        head = core[0].rsplit("/", 1)[-1]
        if head in SHELLS:
            flags = [w for w in core[1:] if w.startswith("-") and not w.startswith("--")]
            c_flag = next((k for k, w in enumerate(core[1:], 1) if w.startswith("-") and not w.startswith("--")
                           and "c" in w[1:]), None)
            if c_flag is not None and c_flag + 1 < len(core):
                out.extend(expand(core[c_flag + 1], env, depth + 1))
                continue
            script = [w for w in core[1:] if not w.startswith("-")]
            if piped or "-s" in flags or not script:
                raise Unreadable(f"text is piped into a shell (`{shlex.join(core)}`), so the command that runs "
                                 "can't be read")
        if head == "eval":
            rest = " ".join(core[1:])
            if "$" in part or "__SUBST__" in rest:
                raise Unreadable("eval of text that isn't written out in the command")
            out.extend(expand(rest, env, depth + 1))
            continue
        if head in ("source", ".") and len(core) > 1 and core[1].startswith("/dev/"):
            raise Unreadable("a script read from a stream is sourced, so it can't be read")
        var = _writes_to_unknown_var(core, text)
        if var:
            raise Unreadable(f"a write goes to a path held in a variable ({var}) that the command doesn't set")
        out.append(_join(core))
    return out


def check(policy, cmd: str, home: str, stats: dict | None = None) -> tuple[bool, str]:
    """(allowed, reason) for cmd, asking policy.check_command about each part."""
    st = stats if stats is not None else {}
    st["policy_segments_checked"] = st.get("policy_segments_checked", 0) + 1
    try:
        parts = expand(cmd, {"HOME": home})
    except Unreadable as e:
        st["policy_segments_unreadable"] = st.get("policy_segments_unreadable", 0) + 1
        policy.denied.append({"kind": "unreadable", "command": cmd, "reason": str(e)})
        return False, f"the command can't be checked: {e}"
    for part in parts:
        if part == cmd:
            continue
        d = policy.check_command(part)
        if not d.allowed:
            st["policy_segments_denied"] = st.get("policy_segments_denied", 0) + 1
            return False, f"{d.reason} (in the part `{part}`)"
    return True, ""
