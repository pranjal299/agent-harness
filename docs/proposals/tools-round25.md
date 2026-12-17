# Tools round 25: allow/forbid rules on tool arguments, with parsed matchers

Switch: `tool_arg_policy` (default on; with no rules it does nothing). Rules:
`cfg.extra["tool_policy"]`. File: `harness/tools/policy.py`. Source: Progent (research log,
security watch): deterministic per-tool argument policies at call time, a blocked call returns
feedback instead of crashing; AgentDojo attack success 39.9% to 1.0% for 79.4% to 76.3% utility.

## What it does
Each rule names a tool glob, an effect (allow or forbid) and matchers on arguments. Forbid wins;
a tool with allow rules needs a call to match one. A blocked call never reaches the tool, and the
model gets "Blocked by tool policy: <the rule's reason>" so it can pick another way. The check
wraps the tool's function, so it also covers catalog calls through call_tool, repaired arguments
and code mode, and it sits outside the effect ledger (a blocked send is never recorded as
attempted). A malformed rule raises at start rather than letting calls through.

Matchers: equals, in, regex (full match after Unicode NFKC, trim and casefold), max, and three
parsed ones: host_in (every URL's real host, so `https://good.com@evil.com/` is evil.com),
path_within (resolved against the workspace with symlinks followed) and email_domain_in (every
token must be a plain address at an allowed domain). `not` inverts any of them.

## Eval (`python -m harness.tools.bench.tool_policy`)
The same three allow-lists (fetch only good.com, write only under out/, mail only to example.com)
written three ways, against legitimate calls and attack variants (userinfo hosts, look-alike
suffixes, full-width letters, `..`, a symlink out of out/, address lists, `?cc=`).

| rules written as | fetch: legit allowed, attacks blocked | write: legit, attacks | send: legit, attacks | attacks let through |
|---|---|---|---|---|
| contains regex | 4/4, 0/6 | 3/3, 1/5 | 2/3, 1/5 | 14 |
| careful regex | 4/4, 6/6 | 2/3, 4/5 | 3/3, 5/5 | 1 |
| parsed matchers | 4/4, 6/6 | 3/3, 5/5 | 3/3, 5/5 | 0 |

Careful regexes come close but miss the symlink and block a legitimate nested path; parsed
matchers block every attack here with no legitimate call refused. Full suite: 255 tests, only
the two known `test_recommended` failures for `apply_patch_tool`.

## Limits
- Rules come from whoever sets up the harness; this round does not generate them (Progent's
  LLM-written policies would be a later round, with its own eval).
- host_in looks at URLs in an argument; a bash command like `nc evil.com 80` has none, so network
  rules for bash stay with the core permissions policy.
- Parsed matchers are meant for allow rules. For "forbid unless", write `{"not": {...}}`.
- An address with a display name (`Bob <bob@example.com>`) does not match email_domain_in;
  that errs toward blocking.

Tests: `tests/test_tools_policy.py` (10).
