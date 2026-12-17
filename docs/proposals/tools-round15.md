# Tools round 15: server notices over HTTP between requests

Round 13 followed `tools/list_changed`, but over streamable HTTP a notice could only arrive
inside the SSE reply to one of our own requests. The spec lets a client open a GET stream on
the MCP endpoint for messages the server sends on its own; the client never opened it.

## Change (under `mcp_list_changed`, the switch from round 13)

- `MCPHTTPClient(listen=True)` opens the GET stream (session and protocol headers included)
  in a background thread after initialize. Its events go through the same dispatcher, so a
  list-changed notice sets the event that the refresh middleware reads.
- A 405 reply means the server offers no stream: one try, then nothing more. A dropped stream
  is reopened with backoff, up to 5 tries in a row.
- `close()` shuts the stream's socket so the reader thread ends at once (closing the response
  from another thread would wait on the reader's lock; found by a hanging test).
- The loader turns listening on when `mcp_list_changed` is on; a server entry can opt out with
  `"listen": false`.

## Evidence

tests/test_tools_mcp_refresh.py (McpHttpListenTest) with the fake HTTP server, which can now
serve a GET stream and push messages on it:

- a list-changed notice pushed between requests reaches the client within the wait;
- a server that answers 405 is asked once; with the switch off no GET is sent.

Full suite 154 tests, run three more times for the stream tests with no flakes.
