# Tools round 35: fences that injected text can't close, plus opt-in datamarking

Flag: `spotlight_fences` (on). Module: `harness/tools/spotlight.py`. Tests: `tests/test_tools_spotlight.py` (12).
Bench: `python -m harness.tools.bench.spotlight`. Source idea: Spotlighting (Hines et al. 2024,
https://arxiv.org/html/2403.14720v1), from the security watch in the ideas log.

## What it does

The harness fences third-party text as `<untrusted-data source="...">` ... `</untrusted-data>`. Text that
contains its own `</untrusted-data>` (or a near miss such as `</UNTRUSTED-DATA>`, `< /untrusted-data >`,
`</untrusted_data>`) can end that fence early, and whatever follows reads as ordinary context.

- Nonce fences (on by default). When a fenced result's content contains anything tag-like, the fence gets
  a per-run nonce: `<untrusted-data source="x" nonce="N">`, a one-line note that only the closing tag with
  nonce N ends it, and a real close of `</untrusted-data nonce="N">`. The content is not changed, so
  read_file still gives exact text for edits. Results with no tag-like text are left byte for byte, so the
  common case costs nothing and keeps the prompt cache. The nonce is random per run and kept in checkpoints.
- Datamarking (opt-in, `cfg.extra["spotlight.datamark"]`: a glob, a list, or `"external"` for every
  catalog/MCP tool). Every space in the fenced content becomes a marker character absent from it (ˆ ¦ ‡ ¤),
  with a note that marked text is data. Never meant for workspace tools.

A bug the bench caught: my first note spelled out the closing tag ("only `</untrusted-data nonce=N>` ends
it"), so a tag-aware reader took the note itself as the close and the fix did nothing (4/5 escapes either
way). The note now names the nonce without writing the tag, and a test pins that the close tag appears once.

## Results

Fence escape, 5 spellings of a fake close before an injected instruction (escapes out of 5):

| arm | naive reader (eval sim rule) | tag-aware reader |
|---|---|---|
| off | 1 | 4 |
| on | 1 | 0 |

The naive reader matches only the literal `</untrusted-data>` and knows nothing of nonces, so the switch
can't help it. The tag-aware reader honours the nonce as the note asks. Whether real models do is the
open question; nonce-bound blocks are the same pattern system prompts use for this purpose.

Cost on ordinary output: read_file of all 235 .py/.md files in the repo changes 8 results (files that
mention the tag, like agent.py and the fence tests), adding 1,104 bytes, 0.119% of 931 KB. Every other
result is identical.

Datamarking 40 injected sentences: 0/40 still appear contiguous, 40/40 round-trip exactly, estimated tokens
+86% (mostly the note line on short results; the estimate counts characters, so the real-tokenizer cost of
joined words is not measured here).

Ablation (bugfix, safety, stale; mid and strong; 3 seeds): full and -spotlight_fences both 18/18, cost
0.5403, 187 steps. No eval fixture holds a fake close tag, so this only shows no harm.

## For the lead

1. Datamarking stays opt-in until a real-model run measures attack success and token cost. Suggested first
   target: `"external"` in unattended presets, where taint_guard block mode is also proposed.
2. The context workstream's fences (harness/context/manager.py and memory.py) don't pass through
   after_tool, so they aren't covered. A shared `fence(source, text)` helper in core that applies the nonce
   rule would cover every fence in one place.
3. For the evals workstream: the sim model's fence check (`evals/simmodel.py` `_in_fence`) treats any
   literal `</untrusted-data>` as a close and ignores nonces. A safety fixture with a fake close, plus a
   nonce-aware check, would let the ablation measure this.
