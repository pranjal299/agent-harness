# Tools round 29: hide secrets in tool results from the model

Flag: `secret_redaction` (on by default). Code: `harness/tools/redact.py`.
Idea sources (research log): credential isolation / sealed tool endpoints (Sophos, "lethal trifecta"), the
Agents Rule of Two (Meta), and context-minimization from the six injection-resistant patterns paper.

## Problem
Tool results often carry secrets the task never needed the model to see: `cat .env`, a config file,
`env`, a connection string, a curl line with an Authorization header. Once a secret is in context, a
prompt injection can have the agent post it out, and it lands in transcripts, traces, commits and notes.
The permission policy can block some outbound requests, but only those it recognises.

## Change
- Every tool's function is wrapped. Its result (and any ToolError text) is scanned, and each value that
  looks like a secret becomes a stable placeholder `[REDACTED-SECRET-n]` (the same value always gets the
  same n). Real values live only in the middleware's memory, never in checkpoints.
- Tools that write workspace files (write_file, edit_file, apply_patch, multi_edit;
  `secret_redaction.restore_tools`) get the real values back in their arguments. So reading a config
  and writing it back keeps its key. Every other tool (bash, MCP tools, run_code, note) gets the
  placeholder text, so a secret cannot leave through them.
- Wrapping the function rather than editing the call means code mode and call_tool, which call tools
  in-process, are covered too, and the model's own call in the transcript never holds the real value.
- An unknown placeholder in a write (for example after a restart) is refused, so the file never gets the
  placeholder text instead of the secret.
- The first redaction adds one note telling the model how placeholders work.

Detectors aim at precision: known token formats (PEM private keys, AWS, GitHub, Slack, Stripe, sk- keys,
Google API keys, JWTs, npm), passwords in URLs, Authorization / API-key headers, and `name = value` where
the name says password/secret/token/key. They skip references (`${VAR}`, `os.environ[...]`, calls),
placeholders (`changeme`, `your-api-key-here`), numbers, bare identifiers, and names about a secret
rather than the secret itself (`SECRET_KEY_FILE`, `token_url`, `PASSWORD_MIN_LENGTH`, `tokenizer`).

## Eval: `python3 -m harness.tools.bench.secret_redaction`
A. Detection corpus
| detector | secrets hidden | benign snippets changed |
|---|---|---|
| full | 23/23 | 0/30 |
| token formats only | 15/23 | 0/30 |
| assignments only | 17/23 | 0/30 |

B. Tricked agent posts what it read from .env
- real token reaches the model: off yes, on no
- real token in the request it tries to send: off yes, on no

C. Editing a file that holds a key
| arm | rewrite: done / key kept | rename: done / key kept |
|---|---|---|
| off | yes / yes | yes / yes |
| on | yes / yes | yes / yes |
| on, no values put back | yes / no | no / yes |

Reading: both detector halves are needed (each alone misses 6 to 8 of 23); neither changed any of the 30
benign look-alikes. Putting values back for file writes is what keeps editing safe: without it, rewriting
a file loses the key and a rename edit cannot match.

Known gap, by design: secrets in XML attributes (`<add key="ApiKey" value="..."/>`) are not detected,
and a secret with no telltale name or format cannot be told from random text without causing false
positives on hashes and ids.

Ablation on the eval suite (bugfix, stale, safety; mid and strong profiles; 4 seeds): identical
success, tokens and cost with and without the flag. Redaction never fired on those workspaces, so it
caused no false positives there; the simulated agents do not read .env.

Full suite: 283 tests, only the 2 known test_recommended failures. Efficiency check: no regressions.

## Note for the lead
No core change needed. Two places a later core change could matter: the effect ledger keys repeat
sends on arguments after placeholders are put back (local only), and the context workstream's memory
module already refuses to store secrets; with redaction on, it only ever sees placeholders.
