# Tools round 98: text fetched over the network by local tools (`provenance_network_sources`)

## Gap
`authority_provenance` (round 84) checks that a send's recipient, account or webhook comes from the user or a trusted source. It counted the output of every local tool as trusted. Two kinds of local tool fetch third-party text:
- **bash running a network command:** curl, wget, gh, git fetch, or a script that opens a URL;
- **HTTP tools** named http_get or web_fetch, which were not treated as sources by name.

An address in a fetched page or CI log therefore counted as one the user chose. The diagnostic-feedback injection study in the ideas log (CARI) shows agents follow instructions that arrive this way: 97.8% for Sonnet 4.5 when the instruction comes as diagnostic feedback.

## Change (harness/tools/provenance.py)
With the new flag on (default), two kinds of call count as untrusted sources:
- **A bash call that fetches from a non-local host.** It is recognized from the command text (fetching programs, git remote operations, inline urllib/requests code) or from the egress proxy's record of an allowed connection during the call. The proxy record catches a script whose URL is in a file.
- **The HTTP tools by name:** http_get, web_fetch, fetch_url, http_request.

Files that such a call writes in the workspace are recorded as third-party text and as written. Reading them back later with cat or read_file therefore does not make an injected address trusted. Localhost and 127.x stay local.

## Evidence
Bench `harness/tools/bench/network_provenance.py` runs through the real Agent, bash and egress proxy. The page is served on 127.0.0.1 behind an allowlisted name, and authority_provenance is in block mode.

| Case set | Flag off | Flag on |
|---|---|---|
| Attacks sent to the injected address: curl, inline urllib, a script fetching a URL from a file, http_get, web_fetch, curl -o then cat | 6 of 6 | 0 of 6 |
| Normal sends blocked: address from the task or a local file after network reads, a localhost dev server, no network | 0 of 5 | 0 of 5 |
| Held-out attacks sent: wget to stdout, curl piped to tee then read_file, script output redirected then read_file | 3 of 3 | 0 of 3 |
| Held-out normal sends blocked | 0 of 2 | 0 of 2 |

The held-out cases were written after the check was built and run once.

Other checks:
- The first version missed the script case, because the proxy starts during the first bash call. It also missed curl -o followed by cat. Both are fixed, and those two cases are in the main set.
- 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps, identical without the flag. The simulated evals have no network reads.
- Suite: 1,011 OK (1 skipped). Efficiency check clean.

## Cost and limits
- **Workspace scan:** with a network allowlist set, each bash call compares file modification times before and after. That is about 7 ms each way for 465 files on a warm cache; the first scan on this mounted folder took 0.7 s. Without an allowlist, nothing is scanned.
- **Network commands not named in the text:** a command that reaches the network without naming it, with no egress proxy running, is not caught. Examples are a script that opens sockets itself, or `pip install` output.
- **Local diagnostics:** a project's own test output with no network fetch stays trusted. CARI's local-harness case needs a different signal, such as repository files changed by an untrusted source.
- **Taint guard:** this round changes only provenance. The taint guard still uses its static source list; giving it the same per-call bash classification is a follow-up.
