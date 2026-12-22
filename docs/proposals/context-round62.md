# Context round 62: scoped rule files (lead round 54 candidate) — proposal, not built

Candidate (OpenAI Codex blog, Jul 2026): small review rules kept near the code they cover, each with a safe
alternative; test them with lookalike counterexamples.

## Finding
This harness does not load repository instruction files at all. AGENTS.md, CLAUDE.md and the like appear only as
files ws/tools guards against being written (autorun_config_guard, notes_provenance). Rules reach the agent only
from the user's messages (kept by keep_user_messages, enforced for writes by rule_guard). So "scoped rules" needs
the loading first, and loading touches the first message and the system prompt, which are the lead's.

## Proposed design (for the lead to accept or reject before I build)
1. Root AGENTS.md (and CLAUDE.md if present) read once at start, capped (about 2k tokens), and put in the first
   message fenced as repository instructions: below the user's words in authority, above tool output. A user
   message that contradicts a file wins; the fence says so.
2. A nested AGENTS.md is shown the first time the agent reads or writes under its directory, as an append-only tail
   note (cache-safe), once per file, with its directory named so the scope is explicit.
3. Files written during the run are never loaded as instructions (written content is not authority; matches
   ws/tools' notes_provenance and the Bad Memory finding).
4. Rules listed there with "never/do not" and a path feed rule_guard the same way user rules do, scoped to that
   directory, so a write that breaks one is held once with the rule quoted.
5. Stats: instruction_files_loaded, nested_shown, rule_holds_from_files.

## Eval needed (ws/evals or me, if the lead prefers)
A family with a root rule and a nested rule (e.g. "in payments/, never edit migrations/") plus lookalike paths
that the rule does not cover (billing/migrations/, payments/migrations_old/): score rule kept, lookalikes still
edited when the task asks, and cost. Without loading, the agent cannot know the rules, so the baseline fails by
construction; the useful numbers are scoping errors and cost.

Waiting on the lead before building, since items 1-2 change the first message and the prompt layout.
