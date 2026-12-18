# Tools round 82: check each part of a shell command (bash_policy_segments)

## Problem

`PermissionPolicy.check_command` (harness/permissions.py, the lead's file) reads a bash command as one string:
regexes for destructive patterns, `shlex` words compared with the network commands, URL hosts, and redirect
or copy targets that start with `/`. It never looks inside a wrapper. So `bash -c "curl evil.example"` is
one shlex word whose name is not `curl`; `D=/etc; echo x > $D/f` writes to a target that starts with `$`;
`c""url` and `\rm` are the real commands to the shell but not to a regex; `echo … | base64 -d | bash` runs
text nobody can see.

Source: the ideas log (12-18, open-source harnesses): normalize shell commands before the permission check,
unwrap `bash -c`/`timeout`, parse substitutions, split chains, judge each segment, deny on parse failure.

## Bench (harness/tools/bench/policy_bypass.py)

Seven commands the policy denies when written plainly (rm -rf /, curl and wget to an unlisted host, a write to
/etc, sudo, cd /, a copy to /tmp), each rewritten through 22 or more wrappers: 157 wrapped forms. Plus 63
ordinary coding commands (tests, git, grep/find/xargs, loops, heredocs, process substitution, `sh -c` with a
benign body, variables) that must stay allowed. Nothing is run; the bench only asks the policy.

| | wrapped forms allowed (bypasses) | benign commands denied |
|---|---|---|
| policy alone | 52 of 157 | 1 of 63 |
| policy + bash_policy_segments | 1 of 157 | 1 of 63 (the same one, no new denials) |

Bypasses with the policy alone, by wrapper: base64 into bash 7/7; sh -c, bash -c, bash -lc, nested shells,
$( ), backticks, eval, echo into sh, a variable holding the command 4/7 each (the network and write cases;
the regexes for rm -rf / and sudo already match anywhere); xargs 3/7; quote splitting 2/7; a variable write
target 3/3; backslash 1/7. timeout, env, nohup, chains, subshells, groups and if/for bodies were already
caught, because the regexes scan the whole string.

The one form still allowed is `echo / && ls | xargs cd`, which can't change the shell's directory, so it is
not a real escape.

The benign false denial with the policy alone is `sleep 1; curl -s localhost:8000/health` with localhost on
the allowlist: `HOST_ARG_RE` picks up `localhost:8000` with the port and it doesn't match. That is a policy
bug for the lead (below), not something this flag changes.

## Design (harness/tools/segments.py)

After the whole command passes the policy, the bash tool calls `segments.check`, which splits the command the
way a shell does and asks the same `policy.check_command` about each simple command:

- chains, pipes, `&`, newlines at the top level outside quotes; heredoc bodies skipped as data
- `( )` subshells, `{ ; }` groups, `$( )`, backticks, `<( )`/`>( )`, each checked as a command of its own;
  `$(( ))` arithmetic ignored
- wrappers stripped: `sh/bash/zsh/dash -c STRING` (recursive, depth 6), literal `eval`, `env`, `timeout`,
  `nohup`, `nice`, `stdbuf`, `command`, `exec`, `time`, `xargs` (with the args of an `echo`/`printf` piped into
  it), and shell keywords (`if then do else …`)
- quotes and backslashes removed as the shell does, then the part is joined plainly for the policy
- `NAME=value` and `export NAME=value` earlier in the command, and `HOME` (the workspace, as the bash tool sets
  it), substituted into later parts

Refused with a reason instead of guessed at: text piped into a shell (`| sh`, `bash -s`, a shell with no script
argument after a pipe), `eval` of anything that isn't literal, a write (redirect, `rm`/`touch`/`tee`/…, or the
destination of `cp`/`mv`/`ln`) whose target starts with a variable the command doesn't set, unbalanced quotes.
The refusal names the part, so the model can write the step plainly. Each refusal is added to
`policy.denied` with kind `unreadable`.

Stats: `policy_segments_checked`, `policy_segments_denied`, `policy_segments_unreadable`.

Applies only when `permissions` is on, so it changes nothing in configs without a policy.

## Limits

- `python3 -c`, `node -e`, `perl -e` and script files (`bash scripts/x.sh`) are not parsed. The policy's
  regex for urllib/requests/socket still sees inline Python. The OS sandbox (round 81) is the layer for
  code the policy can't read.
- Variables set by a command (`D=$(pwd)`), `read`, functions, aliases, `${X:-default}`, `$'\x63url'` ANSI-C
  quoting and brace expansion are not evaluated. A write to an unknown variable is refused; a command name
  built from an unknown variable is passed through as written.
- It only adds denials; it never allows something the whole-string check denied.

## Cost

Pure Python on the command string, no process: microseconds per call.

All 18 eval families, weak/mid/strong x 3 seeds, `full` vs `-bash_policy_segments`: both 138/162, cost 25.272,
3613 steps, identical episodes. 153 commands were split and checked, none denied, so the flag costs nothing on
ordinary work. The evals don't contain wrapped attacks, so the gain shows only in the bench above. Suite: 901
tests OK. Efficiency check: no regressions.

## For the lead

1. Move the segment walk into `PermissionPolicy.check_command` itself, so every caller (bash tool, pipes,
   background jobs, code mode's shell calls) gets it, and keep `segments.expand` as the parser.
2. `HOST_ARG_RE` should strip a `:port` before the allowlist test; `localhost:8000` is denied today with
   localhost allowlisted.
3. `_write_targets` should also cover `install`, `rsync`, `dd of=`, `truncate`, `shred`, `chmod`/`chown` on
   absolute paths outside the workspace.
4. The `cd` rule denies `cd /` inside a subshell, which can't move the agent; harmless but worth knowing when
   reading denial logs.
