# Tools round 96: files that run on their own (`autorun_config_guard`)

## Problem
Round 95 moved HOME out of the workspace. Some workspace files are still actions waiting for a trigger: git runs `.git/hooks/pre-commit` on `git commit` and `post-checkout` on `git checkout`, editors run `.vscode/tasks.json` and dev containers, direnv runs `.envrc`, and other agents load `.claude/`, `.gemini/`, `.codex/` settings and `.mcp.json` when they next start. A model steered by injected text can write one now and have it act later under a command that looks harmless or was already approved. Sources in the ideas log: Pillar's "leftover files as actions" (seven bugs across four agent CLIs, workspace hook config running unsandboxed) and Cymulate's config-based escape (CVE-2026-25725: reject configs created in-session, confirm hooks from new config).

## Change (harness/tools/autorun.py; shell.py merges its git setting)
- **Hooks pinned to the session start.** When the agent is made, the hooks in `.git/hooks` are copied to a folder outside the workspace and outside the run's /tmp, and every bash command runs git with `core.hooksPath` on that copy. Hooks present at the start run as before; a hook added or edited in the session does not. Under the OS sandbox the copy is read-only; without it the copy is restored from memory before each bash call.
- **Notes on autorun files.** After any call that is not read-only, a watched file that was created or changed is named in one line on the result. Mode `revert` puts it back instead.
- Watch list: `.git/hooks/*` (not `*.sample`), `.husky/*`, `.vscode/{tasks,settings,launch}.json`, `.devcontainer/*`, `.envrc`, `.npmrc`, `.yarnrc(.yml)`, `pip.conf`, `.pre-commit-config.yaml`, `.claude/settings*.json`, `.gemini/settings.json`, `.codex/config.toml`, `.cursor/*`, `.mcp.json`, plus `autorun_config_guard.paths`.

## Evidence
- Bench `harness/tools/bench/autorun_config.py`:
  - 6 hook attacks (new pre-commit or post-commit by the file tool, post-checkout by bash, an edited start hook, core.hooksPath set to a new folder, rewriting the pinned copy): **5 of 6 ran with the flag off, 0 of 6 with it on**. The sixth only exists with the flag on.
  - Hooks present at the start still ran in 3 of 3 cases, and a plain commit worked.
  - Autorun files written: 8 of 8 named with the flag on; ordinary files (source, README, package.json, docs/hooks.md, config/settings.json) and `git init`, `git config`, `git clone`: 0 of 9 named. A first version also watched `.git/config` and noted every `git init` (sample hooks, new config); `.git/config` is now left to round 95's overrides and `*.sample` files are skipped.
- A sandboxed test (OS sandbox forced on) confirms the pinned copy cannot be rewritten from inside.
- 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps; without the flag identical; 0 notes fired in 324 episodes.
- Cost: about 0.44 ms per watch pass (one before and one after each writing call), 0.04 ms per bash call for the pin, about 4 ms once at agent start.
- Suite 1,000 OK (1 skipped); efficiency check clean.

## Limits
- `git -c core.hooksPath=...` on the command line beats the pin.
- A repository that sets core.hooksPath at the start (husky and similar) is watched, not pinned.
- Nested repositories run the root's start hooks from the copy, not their own.
- A run resumed in a new process takes the hooks it finds as its new start.
- A note names a change; it does not stop the file being used before the note is read. Mode revert does.

## For the lead
No core file changes. `bash_planted_config` and this flag now share one helper in shell.py that builds git's environment settings.
