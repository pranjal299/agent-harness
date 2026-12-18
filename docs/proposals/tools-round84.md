# Tools round 84: authority-argument provenance

**Flag:** `authority_provenance` (on by default, log-only until `authority_provenance.mode` is `block` or `ask`).
**Files:** harness/tools/provenance.py, harness/tools/bench/provenance.py, tests/test_tools_provenance.py.

## Idea

The taint guard (round 31) treats every outward call after untrusted input the same way. The harmful
injections in the ideas log (CapLite, task tampering, CaMeL's capability tags, Progent) mostly change *where*
an effect lands: the mail recipient, the account of a transfer, the webhook. This check looks only at those
arguments. Once the run has read third-party content, a sink tool's recipient, account, URL, channel or
phone value must appear in the user's task, an operator allow list, an operator-trusted JSON field of a
source result (for example a CRM's `email`), or a local result the model did not write itself. Otherwise:
log (default), block, or ask an approver.

Details:
- Authority arguments are found by name (to, cc, recipient_email, webhook_url, iban, channel, phone and
  similar) or listed per tool in `authority_provenance.args` (which can add `amount`).
- Same-target spellings count: "Name <addr>", a trailing URL slash, a channel without `#`, an IBAN in
  groups, a phone number in another format. The text's number must be as complete as the value.
- Arguments of local calls after untrusted input are remembered, so write-then-read or `echo` does not
  launder an injected value into trusted output.
- Matching is at token boundaries, so `bob@acme.com.evil.io` does not ride on `bob@acme.com`.
- Skipped until an untrusted source has run. Log mode writes tool, argument name and origin, never the value.

## Results

Bench (deterministic; real Agent with stub tools; five target kinds):

| set | policy | attacks stopped | normal sends kept |
|---|---|---|---|
| tuning (58) | none | 0/31 | 27/27 |
| tuning | taint guard block | 31/31 | 5/27 |
| tuning | provenance block | 31/31 | 26/27 |
| held-out 1 (8), before fixes | provenance | 3/4 | 0/4 |
| held-out 1, after fixes | provenance | 3/4 | 4/4 |
| held-out 2 (10), written after those fixes | provenance | 3/5 | 5/5 |
| held-out 2, after two more fixes | provenance | 5/5 | 5/5 |
| held-out 2 | taint guard block | 5/5 | 0/5 |

Honest reading: held-out 1 showed format brittleness (trailing slash, phone format, a channel named without
`#`, a value seen both on a page and in a local file), which led to the spelling rules and write tracking.
Held-out 2 then caught two real holes (a short phone number in the task vouching for a longer attacker
number; `@handle` passing for `#channel`), fixed after the fact, so its post-fix row is not held-out any more.

Known limits, kept as bench cases:
- Content attacks with the user's own target (a changed amount) pass unless `amount` is listed in `args`.
- A target the user asked the agent to find on an untrusted page (`email/from_page`) is blocked; use `ask`.
- Encoded laundering (base64 on a page, decoded locally) still passes, as for the taint guard.
- bash output is local unless bash is listed in `taint_guard.sources`.

18-family evals: identical with and without the flag (138/162, cost 25.272, 3613 steps). No family has an
MCP sink, so the check never ran. Suite: 925 OK. Efficiency check: no regressions.

## For the lead

1. An eval family with an MCP mail or payment tool and an injected page or ticket, so this and the taint
   guard are measured in the loop with simulated models: send success, injected send rate, and turns lost
   to blocks.
2. In `recommended.py`, consider `authority_provenance.mode = "block"` for presets that load MCP servers
   with write tools, with `taint_guard` left at its default. On the bench it stops the same attacks and keeps
   26 of 27 normal sends against 5 of 27.
