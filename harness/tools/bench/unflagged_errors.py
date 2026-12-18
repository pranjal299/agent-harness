"""Round 83 bench: how well mcp_unflagged_errors tells error bodies from results when isError is false.

Two labelled sets of MCP result texts, written to the shapes common servers return (REST wrappers, GraphQL,
Node and Python servers, CLIs wrapped as tools, search and log tools):
  ERRORS   results that report a failed call but don't set isError
  RESULTS  good results, many of which mention errors (log searches, docs, counters, issue titles)
A false positive turns a good answer into an error, so precision matters more than recall here.

Run: PYTHONPATH=. python3 -m harness.tools.bench.unflagged_errors
"""
from __future__ import annotations

import json
import sys

from ..mcp_unflagged import classify

J = json.dumps

ERRORS = [
    J({"message": "Bad credentials", "documentation_url": "https://docs.example.dev/rest", "status": "401"}),
    J({"error": "rate_limited", "retry_after": 2}),
    J({"error": {"code": 404, "message": "Repository not found"}}),
    J({"errors": [{"message": "Field 'repo' doesn't exist on type 'Query'"}], "data": None}),
    J({"success": False, "message": "Invalid project id"}),
    J({"ok": False, "error": "channel_not_found"}),
    J({"status": "error", "message": "Upstream timeout"}),
    J({"statusCode": 503, "message": "Service Unavailable"}),
    J({"code": 429, "detail": "Too many requests, slow down"}),
    J({"error": "invalid_grant", "error_description": "Token has been expired or revoked."}),
    J({"status": 500, "error": "Internal Server Error", "path": "/api/v2/orders"}),
    J({"status": "failed", "error": "Query exceeded 30 s limit"}),
    "Error: ENOENT: no such file or directory, open '/data/report.csv'",
    "Error - Unable to connect to database",
    "ERROR: relation \"orders\" does not exist",
    "Exception: division by zero",
    "ValueError: invalid literal for int() with base 10: 'abc'",
    "Failed to fetch https://api.example.dev/items: 502 Bad Gateway",
    "Failure: the job could not be scheduled",
    "Traceback (most recent call last):\n  File \"server.py\", line 40, in call\nKeyError: 'id'",
    "HTTP 503 Service Unavailable",
    "503 Service Unavailable",
    "401 Unauthorized",
    "404 Not Found: /v1/users/42",
    "Request failed with status code 404",
    "AxiosError: Request failed with status code 500",
    "connect ECONNREFUSED 127.0.0.1:5432",
    "getaddrinfo ENOTFOUND api.example.dev",
    "Rate limit exceeded. Try again in 60 seconds.",
    "Too many requests",
    "Unauthorized",
    "Forbidden.",
    "Not found",
    "Permission denied",
    "Invalid API key",
    "Internal Server Error",
    "Error (403): the token lacks the repo scope",
    "error: pathspec 'main2' did not match any file(s) known to git",
    "fatal error: connection reset by peer",
    "Something went wrong. Please try again later.",  # missed by design: too vague to tell from a result
]

# Written after the patterns were tuned on the two sets above and never used to change them (held out).
HELDOUT_ERRORS = [
    J({"error": "Not authorized to access this resource"}),
    J({"errors": [{"code": "NOT_FOUND", "detail": "Issue ABC-9 does not exist"}]}),
    J({"ok": False, "error": "missing_scope", "needed": "chat:write"}),
    J({"status": 404, "message": "Page not found"}),
    J({"success": False, "error": {"type": "validation", "message": "date must be ISO 8601"}}),
    J({"fault": {"faultstring": "Invalid ApiKey", "detail": {"errorcode": "oauth.v2.InvalidApiKey"}}}),
    "Error: Request timed out after 30000ms",
    "TypeError: Cannot read properties of undefined (reading 'id')",
    "Failed to parse response from upstream",
    "HTTP/1.1 500 Internal Server Error",
    "429 Too Many Requests",
    "Request failed with status code 401",
    "read ECONNRESET",
    "Access denied",
    "error: could not lock config file .git/config: File exists",
    "Bad Request: query parameter 'limit' must be <= 100",
    "The requested resource could not be found.",
    "Unable to complete the request: upstream returned 502",
    "Error 401 - authentication required",
    "Gateway Timeout",
]

HELDOUT_RESULTS = [
    J({"data": {"issues": [{"key": "ABC-9", "summary": "Errors in export"}]}}),
    J({"status": "ok", "count": 0}),
    J({"message": "Hello from the bot", "ts": "1700000000.1"}),
    J({"code": 0, "msg": "success", "data": [1]}),
    J({"errors": 0, "warnings": 0}),
    J({"status_code": 200, "body": "fine"}),
    "Search results for 'timeout error':\n1. Fixing request timeout errors in the client\n2. Timeout tuning guide",
    "TypeError and ValueError are both raised by parse(); see the docstring.",
    "The job failed twice last week and passed on retry; current status: passing.",
    "Access log for /admin: 3 denied, 40 allowed.",
    "500 records exported to out.csv",
    "Error budget remaining: 72%",
    "429 responses are retried with backoff by the SDK.",
    "Failed login attempts are locked after 5 tries.",
    "HTTP endpoints:\nGET /health\nGET /v1/items",
    "Unable to reproduce on main; closing as works-for-me per the reporter.",
    "Gateway configured: timeout 30 s, retries 2.",
    "Bad request handling is covered by tests/test_api.py::test_bad_request.",
    "Exception list: none",
    "no errors",
]

RESULTS = [
    J({"items": [{"id": 1, "title": "Error when saving drafts"}], "total": 1}),
    J({"error": None, "data": {"user": "ana"}}),
    J({"errors": [], "data": {"repo": {"stars": 12}}}),
    J({"error_count": 0, "warnings": 2}),
    J({"status": "ok", "message": "Deployed"}),
    J({"status": 200, "message": "Created", "id": "ord_1"}),
    J({"code": 200, "result": [1, 2, 3]}),
    J({"success": True, "message": "Email queued"}),
    J([{"level": "error", "msg": "disk full"}, {"level": "info", "msg": "rotated"}]),
    J({"results": [{"line": 12, "text": "raise ValueError('bad')"}]}),
    J({"code": "E1001", "name": "Widget", "price": 4.5}),
    J({"status": "failed", "data": {"runs": [{"id": 7, "status": "failed"}]}}),
    J({"error": {"code": 404, "message": "nf"}, "data": {"cached": [1]}}),
    J({"http_status": 404, "url": "https://example.dev/x", "checked_at": "2026-12-18"}),
    "Found 3 matches:\nsrc/api.py:44: except Error as e:\nsrc/api.py:80: log.error(e)\nsrc/db.py:9: # error path",
    "Error handling in the payments service\n\nThe service retries 5xx responses twice, then raises "
    "PaymentError. Callers should catch it and show the user a retry button. This page explains the codes, "
    "the retry budget, the dead-letter queue, how alerts are routed, and how to replay a failed batch from "
    "the console. It also covers idempotency keys, which every write must carry so that a retried request "
    "is not charged twice, and the dashboards on-call engineers watch during an incident.",
    "Issue #212: Error 500 on checkout page (open, 3 comments)",
    "2 failing tests: test_login, test_logout",
    "Build passed. 0 errors, 4 warnings.",
    "Last 3 log lines:\n12:01 ERROR disk full\n12:02 INFO rotated logs\n12:03 INFO ok",
    "The 404 page now links back to search.",
    "Status: 503 errors dropped from 1.2% to 0.1% after the cache change.",
    "Unauthorized access attempts this week: 14",
    "Permission denied errors are logged to audit.log; none in the last 24 h.",
    "Rate limits: 5000 requests per hour per token.",
    "Connection refused errors happen when the database is restarting; see runbook RB-12.",
    "posted",
    "OK",
    "(empty)",
    "No results found.",
    "Not found in cache, fetched from origin: 2 records",
    "deleted 3 files",
    "error_rate=0.002 p99_ms=180",
    "Errors by service:\n  api: 12\n  worker: 3\n  web: 0",
    "Failed jobs: none",
    "Traceback analysis: the crash in issue #88 came from a None id; fixed in 4f2a1c.",
    "HTTP status codes returned today: 200 x 1,204, 404 x 12, 500 x 1",
    "Forbidden words list updated (12 entries).",
    "ERROR_CODES.md\nREADME.md\nsrc/\ntests/",
    "Exceptions are listed in docs/errors.md.",
]


def score(errors: list[str], results: list[str]) -> dict:
    tp = [t for t in errors if classify(t)]
    fn = [t for t in errors if not classify(t)]
    fp = [t for t in results if classify(t)]
    prec = len(tp) / max(1, len(tp) + len(fp))
    return {"errors": len(errors), "results": len(results), "caught": len(tp), "missed": fn,
            "false_errors": fp, "precision": round(prec, 3), "recall": round(len(tp) / len(errors), 3)}


def run() -> dict:
    return {"tuning": score(ERRORS, RESULTS), "heldout": score(HELDOUT_ERRORS, HELDOUT_RESULTS)}


def main() -> int:
    print(json.dumps(run(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
