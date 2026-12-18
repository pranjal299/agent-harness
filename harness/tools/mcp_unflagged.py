"""MCP results that are errors without the error flag (flag mcp_unflagged_errors, tools round 83).

Microsoft Research's audit of 1,470 MCP servers ("tool-space interference in the MCP era", ideas log
12-18) found that about 59% of results that carried an error did not set `isError`. Such a result reaches the
harness as a success, so nothing that acts on errors sees it: harness-owned retry of temporary failures
(tool_transient_retry) doesn't retry a rate limit, the effect ledger records a write as confirmed, receipts and
error counts call it a success, and only the model's reading of the text is left.

With this flag on, an MCP result whose isError is false is checked against a short list of shapes that mean
"this call failed", and if one matches the result is treated as an error (is_error true, fenced like any
server error when mcp_error_fence is on) with one line saying why. The shapes are kept narrow on purpose,
because turning a good result into an error costs the model a working answer:

  JSON body (the whole text, or structuredContent):
    * an object whose "error" is a non-empty string or object, or whose "errors" is a non-empty list, and that
      carries no data alongside it (no "data"/"result"/"results"/"items" with content)
    * "success": false, "ok": false or "status": "error"/"fail"/"failed" with a message or error
    * "status"/"statusCode"/"code" an HTTP error code (400 to 599) with a "message"/"error"/"detail"
  Short text (up to 400 characters, so a document that discusses errors is left alone):
    * starts with "Error:", "Error -", "ERROR", "Exception:", "Failed to", "Failure:", "Traceback (most recent"
    * starts with an HTTP status: "HTTP 503", "503 Service Unavailable", "401 Unauthorized", "Request failed
      with status code 404", "status code 500"
    * a well-known transport failure: ECONNREFUSED, ETIMEDOUT, ENOTFOUND, "connection refused",
      "rate limit exceeded", "too many requests", "permission denied", "unauthorized", "forbidden",
      "not found" as the whole message

`mcp_unflagged_errors.mode`: "error" (default) as above; "note" leaves the result a success and only adds the
line, for servers whose quirks a deployment wants to watch first.
`mcp_unflagged_errors.servers`: limit to these server names (default all).
Stats: unflagged_errors on the client's counters.
"""
from __future__ import annotations

import json
import re

from ..config import register_flag

FLAG = register_flag("mcp_unflagged_errors", "Treat MCP results that are plainly errors but don't set isError (an "
                     "error JSON body, an HTTP error status, a short 'Error: ...' text) as errors, so retry, the "
                     "effect ledger and error counts see them", area="tools")

SHORT = 400
_DATA_KEYS = ("data", "result", "results", "items", "content", "records", "rows", "value", "values")
_TEXT_START = re.compile(
    r"^\s*(?:"
    r"error\s*[:\-]|error\s*\(\d{3}\)|error\s+\d{3}\b|(?-i:ERROR\b)|exception\s*:"
    r"|(?-i:[A-Za-z]+(?:Error|Exception))\s*:|failed to\b|failure\s*:|traceback \(most recent"
    r"|http(?:/\d(?:\.\d)?)?\s+[45]\d\d\b|(?-i:[45]\d\d\s+(?:[A-Z][a-z]+\s*){1,4})(?:$|[:.\-])"
    r"|(?:\w+\s+){0,2}request failed with status code [45]\d\d|status code [45]\d\d"
    r")", re.I)
_TRANSPORT = re.compile(r"^\W*(?:\S+\s+){0,2}(?:ECONNREFUSED|ECONNRESET|ETIMEDOUT|ENOTFOUND|EAI_AGAIN\b"
                        r"|connection (?:refused|reset)(?!\s+errors?\b)|rate limit(?:ed| exceeded)(?!\s+errors?\b)"
                        r"|too many requests(?!\s+errors?\b))", re.I)
_WHOLE = re.compile(r"^\s*(?:unauthori[sz]ed|forbidden|not found|permission denied|access denied|bad request"
                    r"|internal server error|service unavailable|gateway time-?out|invalid (?:api key|token))"
                    r"[.!]?\s*$", re.I)


def _nonempty(v) -> bool:
    if v is None or v is False:
        return False
    if isinstance(v, (str, list, dict)):
        return bool(v)
    return True


def _has_data(obj: dict) -> bool:
    return any(_nonempty(obj.get(k)) for k in _DATA_KEYS)


def _http_error(v) -> bool:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return False
    return 400 <= n <= 599


def check_json(obj) -> str | None:
    """A reason when obj is an error body, else None."""
    if not isinstance(obj, dict) or not obj:
        return None
    msg = next((obj[k] for k in ("message", "error", "detail", "error_description", "errorMessage")
                if _nonempty(obj.get(k))), None)
    if _has_data(obj):
        return None
    err = obj.get("error")
    if isinstance(err, (str, dict)) and err:
        return "its JSON body has an \"error\" field"
    errs = obj.get("errors")
    if isinstance(errs, list) and errs:
        return "its JSON body has a non-empty \"errors\" list"
    if (obj.get("success") is False or obj.get("ok") is False) and msg is not None:
        return "its JSON body says success is false"
    st = obj.get("status")
    if isinstance(st, str) and st.lower() in ("error", "fail", "failed", "failure") and msg is not None:
        return f"its JSON body has status \"{st}\""
    for k in ("status", "statusCode", "status_code", "code", "httpStatus"):
        if _http_error(obj.get(k)) and msg is not None:
            return f"its JSON body has {k} {obj.get(k)}"
    return None


def check_text(text: str) -> str | None:
    t = (text or "").strip()
    if not t:
        return None
    if t[0] in "{[":
        try:
            obj = json.loads(t)
        except ValueError:
            obj = None
        if obj is not None:
            return check_json(obj)
    if len(t) > SHORT:
        return None
    first = t.splitlines()[0]
    if _TEXT_START.match(first):
        return "its text starts like an error message"
    if _WHOLE.match(t):
        return "its whole text is an error message"
    if _TRANSPORT.match(t) and len(t) <= 200:
        return "its text names a connection or rate-limit failure"
    return None


def classify(text: str, structured: dict | None = None) -> str | None:
    """Why this unflagged result reads as an error, or None."""
    if structured:
        why = check_json(structured)
        if why:
            return why.replace("JSON body", "structured result")
        if _has_data(structured) or any(k not in ("error", "errors") for k in structured):
            return None  # structured data says it's a result; don't second-guess from the text
    return check_text(text)
