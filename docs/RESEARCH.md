# Research notes: what the field says about agent harnesses

Collected 2026-12-17. Each idea lists where it comes from, what evidence exists, and the
feature flag in this repo that implements it (see `harness/config.py`). Numbers are as reported
by the source; "not isolated" means the source reports a bundle gain, not a per-idea ablation.

## 0. The harness matters (why bother)

| Claim | Evidence | Source |
|---|---|---|
| Same model, different harness: big swings | Opus 4.6 on Terminal-Bench 2.0: 58.0% (Claude Code) vs 76.4% (Meta-Harness); median best-worst harness gap across 20 models 13.6 pts | [dev.to survey](https://dev.to/gabrielanhaia/stop-comparing-models-same-claude-58-or-76-on-terminal-bench-depending-on-the-harness-16d1) |
| Harness variance > model variance | Factorial study, SWE-bench Verified subset: harness-induced variance 18.48 pp² vs model 2.37 pp² (~7.8x); ranking reversals in 6/9 pairs | [arXiv 2605.23950](https://arxiv.org/html/2605.23950) |
| Harness-only changes move leaderboards | LangChain Deep Agents 52.8% -> 66.5% on Terminal-Bench 2.0 with the model fixed | [LangChain](https://www.langchain.com/blog/improving-deep-agents-with-harness-engineering) |
| Components are not additive | AHE: memory +5.6, tools +3.3, middleware +2.2 alone, but all three only +7.3; a rewritten system prompt alone *hurt* (-2.3) | [arXiv 2604.25850](https://arxiv.org/pdf/2604.25850) |
| Every component encodes an assumption that goes stale | Sprint construct and context resets removed once Opus 4.5/4.6 stopped needing them; remove one component at a time | [Anthropic, harness design for long-running apps](https://anthropic.com/engineering/harness-design-long-running-apps), [Harnessing Claude's intelligence](https://claude.com/resources/articles/harnessing-claudes-intelligence) |

Take-away for this repo: every idea must be a **flag**, must be **ablatable**, and the eval report
must show the effect under **more than one model profile** (weak vs strong), because the value
of scaffolding shrinks as models improve.

## 1. Agent loop & tool interface (ACI)

| Idea | Evidence | Source | Flag |
|---|---|---|---|
| Few, general tools (bash + editor) beat many narrow ones | Claude 3.5 Sonnet 49% SWE-bench Verified with two tools | [Harnessing Claude's intelligence](https://claude.com/resources/articles/harnessing-claudes-intelligence) | (core design) |
| Lint on edit, reject syntax-breaking edits | SWE-agent ablation: 18.0% with linter vs 15.0% without; no edit cmd 10.3% | [SWE-agent paper](https://arxiv.org/pdf/2405.15793) | `edit_lint` |
| Windowed file viewer, not whole files | 100-line window 18.0% vs full file 12.7% vs 30 lines 14.3% | SWE-agent | `read_window` |
| Summarized search results, capped | summarized 18.0% vs iterative 12.0% | SWE-agent | `tool_output_cap` |
| Collapse old observations | last-5 observations 18.0% vs full history 15.0% | SWE-agent | `clear_old_tool_results` |
| Flexible patching of imperfect edits | disabling flexible patching -> 9x more edit errors | [aider unified diffs](https://aider.chat/docs/unified-diffs.html) | `fuzzy_edit` |
| Concise vs detailed response formats; truncation + pagination with steering hints; 25k token default cap | Slack example: concise ~1/3 tokens | [Writing tools for agents](https://anthropic.com/engineering/writing-tools-for-agents) | `tool_output_cap` |
| Actionable error messages, not tracebacks | qualitative | Writing tools for agents | `actionable_errors` |
| Keep failed actions/errors in context | qualitative (Manus) | [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus) | `keep_errors` |
| Staleness check on edits (file changed since read) | recommended | Harnessing Claude's intelligence | `stale_edit_check` |
| Native tool-calling over parsing JSON/XML from text | Terminus-KIRA vs Terminus 2 (confounded) | dev.to survey | adapter default |
| Repair malformed tool-call arguments | common practice; malformed calls are a top failure symptom | [Harness-Bench](https://huggingface.co/papers/2605.27922.md) | `repair_tool_args` |
| Tool use examples in schemas | 72% -> 90% on complex params | [Advanced tool use](https://anthropic.com/engineering/advanced-tool-use) | `tool_examples` |

## 2. Context management

| Idea | Evidence | Source | Flag |
|---|---|---|---|
| Context rot: recall degrades as tokens grow; keep the smallest high-signal set | qualitative, all models | [Effective context engineering](https://anthropic.com/engineering/effective-context-engineering-for-ai-agents) | (motivates all below) |
| Tool-result clearing (lightest compaction) | shipped as platform feature | Effective context engineering | `clear_old_tool_results` |
| Compaction: summarize near limit, keep decisions + recent files | Opus 4.6 84% on BrowseComp with compaction (Sonnet 4.5 flat at 43%) | Effective context engineering; Harnessing Claude's intelligence; [Codex agent loop](https://openai.com/index/unrolling-the-codex-agent-loop) | `compaction` |
| Restorable compression: spill big outputs to files, keep the path | qualitative | Manus | `spill_to_file` |
| Recitation: rewrite todo list so plan sits at the end of context | ~50 tool calls per task -> drift | Manus; Claude Code TodoWrite | `todo_recitation` |
| Structured notes / memory outside the window | memory folder: Sonnet 4.5 60.4% -> 67.2% BrowseComp-Plus; AHE: memory strongest single component (+5.6) | Harnessing Claude's intelligence; AHE | `notes_memory` |
| Environment snapshot injected at start | saves 2-5 exploration turns (Meta-Harness README); LangChain LocalContext | dev.to survey; LangChain | `env_bootstrap` |
| Sub-agents with clean context returning 1-2k token summaries | multi-agent +90.2% on internal research eval, ~15x tokens; subagents +2.8% BrowseComp | [Multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system); Harnessing | `subagents` |
| Just-in-time retrieval (paths, grep, head/tail) over up-front stuffing | qualitative | Effective context engineering | (core tools) |

## 3. Cost & latency

| Idea | Evidence | Source | Flag |
|---|---|---|---|
| Prompt-cache-friendly context: stable prefix, append-only, deterministic serialization, stable tool order, no timestamps up top | cached input 10% of base price; ~100:1 input:output in agents | Manus; Codex agent loop; Harnessing | `cache_friendly` |
| Mask, don't remove, tools mid-task | removal invalidates cache and confuses model | Manus; Codex | `cache_friendly` |
| Tool search / deferred tool loading | 77K -> 8.7K tokens; Opus 4 49% -> 74% on MCP evals; crossover ~7-17 tools | Advanced tool use; [TDS benchmark](https://towardsdatascience.com/code-mode-vs-tool-calling-benchmarks-find-a-16-tool-crossover/) | `tool_search` |
| Code mode / programmatic tool calling | 37% fewer tokens, accuracy up; fan-out 120x fewer tokens at 100 items; but worse on simple lookups and on small models | Advanced tool use; [Cloudflare](https://blog.cloudflare.com/code-mode-mcp/); TDS benchmark | `code_mode` |
| Parallel tool calls | up to 90% less research time | Multi-agent research system | `parallel_tools` |
| Retry with backoff on transient errors | part of H2 in factorial study | arXiv 2605.23950 | `retry_backoff` |

## 4. Reliability & verification

| Idea | Evidence | Source | Flag |
|---|---|---|---|
| Agents declare victory early; gate completion on verification | top failure mode; PreCompletionChecklist | [Effective harnesses](https://anthropic.com/engineering/effective-harnesses-for-long-running-agents); LangChain | `verify_before_finish` |
| Separate skeptical evaluator beats self-critique | qualitative; QA caught real gaps | Harness design for long-running apps | `verify_before_finish` (check-based) |
| Loop / stuck detection (same action+obs 4x, same error 3x, ping-pong 6x, per-file edit count) | not isolated | [OpenHands stuck detector](https://docs.openhands.dev/sdk/guides/agent-stuck-detector); LangChain | `loop_detection` |
| Step/time budget warnings so agent shifts to verify | not isolated | LangChain | `budget_warnings` |
| Checkpoint & resume instead of restart | qualitative | Multi-agent research system; Effective harnesses (git, progress file) | `checkpointing` |
| One feature at a time; JSON feature list agent may only flip `passes` | qualitative | Effective harnesses | `todo_recitation` (todo tool semantics) |

## 5. Safety & governance

| Idea | Evidence | Source | Flag |
|---|---|---|---|
| Filesystem + network boundaries, both needed | sandboxing cut permission prompts 84% | [Claude Code sandboxing](https://anthropic.com/engineering/claude-code-sandboxing) | `sandbox_paths`, `permissions` |
| Dedicated typed tools so actions can be gated/audited; confirm hard-to-reverse actions | recommended | Harnessing Claude's intelligence | `permissions` |
| Tool output is data, not instructions (prompt-injection) | general | Manus/Anthropic practice | `injection_guard` |

## 6. Skills & progressive disclosure

| Idea | Evidence | Source | Flag |
|---|---|---|---|
| Load a short skill description up front, full body on demand | qualitative | Harnessing Claude's intelligence | `skills` |

## Ideas considered and *not* built (and why)

- **Logit masking state machine (Manus)**: needs control over decoding; not available on hosted APIs. Approximated by `cache_friendly` (keep tool list fixed, reject disallowed tools at execution).
- **Few-shot variation / noise in serialization (Manus)**: conflicts with deterministic serialization needed for caching and for reproducible evals; not testable without a real model.
- **Reasoning-budget sandwich (LangChain)**: provider-specific knob; exposed as a pass-through option on adapters, not as a harness feature.
- **Planner/generator/evaluator 3-agent pipeline**: subsumed by `subagents` + `verify_before_finish`; the source itself removed parts of it as models improved.
