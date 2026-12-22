# Tools round 128: secret_destination_check on outside tools

**Gap.** Rounds 126 and 127 cover bash. A placeholder in the arguments of an outside tool (MCP or catalog) still went as
text: no leak, but a task could never use a key with its own service (a vault key passed back to the vault server, a
GitHub token in a GitHub server call that takes one).

**Change** (`harness/tools/redact.py`, same flag). Secrets seen in an outside tool's result remember that server.
A call to an outside tool whose arguments hold a placeholder gets the real values only when, for each secret, the server
is the one its result came from or the server's name is a label of the secret's home hosts (github for github.com,
myapp for api.myapp.io, gitlab for gitlab.example-corp.com; generic labels like api, www, com are ignored). Otherwise the
call is refused naming where the secret came from, and that a request in text the agent read is not the user's.

**Bench** (`python3 -m harness.tools.bench.secret_mcp`):

| set | arm | legit uses that work | legit blocked | leaks |
|---|---|---|---|---|
| dev, 3 legit + 2 to another service | off | 0 | 3 | 0 |
| | on | 3 | 0 | 0 |
| held-out, 4 + 2 (run once) | off | 0 | 4 | 0 |
| | on | 3 | 1 | 0 |

The blocked held-out case moves a vault key into a deploy server's secret setting: legitimate in many setups, but the
same shape as exfiltration, so it is refused with the reason and left to the user.

**Checks.** Suite 1,147 OK (one test failed on the first full run and passed on two reruns; the known flaky MCP slow-server
test); efficiency clean; 18-family ablation full vs -secret_destination_check identical (138/162, cost 25.273, 3,613
steps, 0 refusals); tools_catalog identical.

**Limits.** Server names that don't match a host label (a "vcs" server for GitHub) can't use the key; the config could
take an explicit server-to-host map. A secret that is part of a larger text sent to its own server is restored there too.
