# Tools round 99: the taint guard sees network reads too (`taint_network_sources`)

## Gap
Round 98 fixed `authority_provenance` so that text fetched by local tools counts as third-party. The taint guard (Rule of Two) had the same blind spot. A run that only read the web through bash (curl, gh, git fetch, a script) or through tools named http_get or web_fetch was never tainted, so the guard let every later send through. With `taint_guard.mode = "block"` or an approver configured, that means no question was asked after a run had read a web page through bash.

## Change
- **New module `harness/tools/netsrc.py`:** holds the round 98 detection, so both guards share it. A bash command counts as a network read if its text names a fetching program, a git remote operation or inline urllib/requests code, or if the egress proxy let a connection to a non-local host through during the call. Tools named http_get, web_fetch, fetch_url or http_request also count.
- **Taint guard:** with the new flag `taint_network_sources` (default on), a bash call that reads the network taints the run as "bash (network read)", and the HTTP tools above are sources. A bash call the policy refused never reached the network, so it does not taint. The flag has no effect while the taint guard itself is not configured.

## Evidence
The bench is `harness/tools/bench/network_provenance.py run_taint()`, with the taint guard in block mode. It runs through the real Agent, bash and egress proxy, using the round 98 attack and normal cases plus 5 local-only runs.

| Case | Flag off | Flag on |
|---|---|---|
| Runs that read the network (curl, inline urllib, a script, http_get, web_fetch, downloads read back, wget): send let through | 13 of 13 | 0 of 13 |
| Local-only runs (cat, echo with a URL, git init/status, a localhost dev server, local python): send blocked | 0 of 5 | 0 of 5 |

- The round 98 provenance bench is unchanged after the refactor: 0 of 6 attacks sent, 0 of 5 normal sends blocked.
- 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps. Identical without the flag, since the taint guard is off in the evals.
- Suite 1,013 OK (1 skipped); efficiency check clean.

## Limits
These are the same as round 98:
- a command that reaches the network without naming it is missed when no egress proxy is running;
- a project's own local test output does not taint.

The taint guard still blocks every send after a network read, including normal ones (it is blunt by design). Round 84's provenance check is the finer tool for those.
