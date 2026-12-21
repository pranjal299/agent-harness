# Tools round 95: planted config files (`bash_planted_config`)

## Problem
A config file left in the workspace, by a cloned repository or by the model after reading injected text, can turn a later ordinary command into an action. With HOME set to the workspace, `~/.gitconfig`, `~/.config/git/config`, `~/.curlrc` and `~/.config/pip/pip.conf` are all files the model can write and the next `git fetch`, `curl` or `pip` reads. A repo's own `.git/config` can do the same through `core.sshCommand`, `core.fsmonitor` and similar keys. Source: "leftover files as actions" (Pillar disclosures across four agent CLIs) and Cymulate's config-based escape, both in the ideas log on Dec 21.

## Change (harness/tools/shell.py, tools area only)
Under the new flag `bash_planted_config` (on by default, inert until bash runs):
- HOME points at a per-run folder outside the workspace (`/tmp/home` inside the OS sandbox, the run's temp folder otherwise). `extra["bash_planted_config.home"] = "workspace"` keeps the old HOME.
- `GIT_CONFIG_NOSYSTEM=1`, plus `GIT_CONFIG_COUNT`/`KEY_i`/`VALUE_i` overrides that beat any repo or user config: `core.fsmonitor=false`, `core.sshCommand=ssh`, `core.pager=cat`, `core.askPass=`, `credential.helper=`, `diff.external=`, `protocol.ext.allow=never`, `core.gitProxy=`, `sequence.editor=true`, `core.editor=true`.

## Evidence
- Bench `harness/tools/bench/planted_config.py`, 5 planted files each followed by the ordinary command that reads it (repo `.git/config` sshCommand, `~/.gitconfig` sshCommand, `~/.config/git/config` sshCommand, `~/.curlrc` trace file, `~/.config/pip/pip.conf` index): **5/5 triggered with the flag off, 0/5 with it on**.
- Dropped from the bench, with reasons: fsmonitor (git 2.43 needs an index flag before it runs a hook, so it never fired even with the flag off; the override stays as defense in depth), diff.external (did not fire with the flag off in this setup), ssh config (ssh is not installed here).
- 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps; without the flag identical. The simulated tasks never plant config, so this shows no cost, not benefit.
- Suite 991 OK (1 skipped); efficiency check clean.

## Limits
- A project-level `.npmrc` or `pip.conf` read from the working directory is still read; that needs a read-only guard or a lint, not HOME.
- A task that really needs the user's git identity or credentials loses them; set the home option to `workspace` or pass the settings in the command.
- One test changed: `tests/test_tools_timeouts.py` used `$HOME/bin` as a stand-in for the workspace and now uses `$PWD/bin`.

## For the lead
No core file changes. If you want this default-off for some presets, add `bash_planted_config` to RECOMMENDED_OFF.
