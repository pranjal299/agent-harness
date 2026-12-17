"""Bench for the MCP description lint (tools round 54). No model.

1. Agreement with hand labels. 40 tool specs written in the styles common in public MCP servers (terse
   one-liners, docstring dumps, well-documented ones), each labelled by hand for the rule-checkable smells
   before the linter was run on them. Per smell: precision and recall of the linter against the labels.
   The labels are the author's own judgement, so this checks that the rules do what they say, not that
   they match the paper's annotators.
2. The 150-tool bench catalog: how many tools each smell hits, and what the disclosure line costs in
   tokens (characters / 4) across the catalog.
3. Tool search recall on the catalog's query sets (in_vocab, held_out, frozen) with and without the
   disclosure lines appended, to check the extra words do not push the right tool down.

Run: PYTHONPATH=. python3 -m harness.tools.bench.mcp_lint
"""
from __future__ import annotations

from harness.tools import search as ts
from harness.tools.base import Tool
from harness.tools.bench.catalog_task import STEPS, catalog_specs
from harness.tools.bench.search_recall import FROZEN, HELD_OUT
from harness.tools.mcp_lint import disclosure, smells
from harness.types import ToolSchema

CHECKED = ("no_description", "short_description", "generic_name", "params_undocumented", "param_type_missing",
           "no_returns", "side_effects_undocumented", "no_trigger")

S, I, N, B = {"type": "string"}, {"type": "integer"}, {"type": "number"}, {"type": "boolean"}


def d(t, text):
    return {**t, "description": text}


# (remote name, description, properties, read_only, has_output_schema, hand labels)
CORPUS = [
    ("search", "Search.", {"q": S}, True, False,
     {"no_description", "generic_name", "params_undocumented", "no_returns", "no_trigger"}),
    ("get_data", "Get data from the API.", {"id": S}, True, False,
     {"short_description", "generic_name", "params_undocumented", "no_trigger"}),
    ("create_issue", "Create a new issue in a GitHub repository.",
     {"owner": d(S, "Repository owner"), "repo": d(S, "Repository name"), "title": d(S, "Issue title"),
      "body": d(S, "Issue body")}, False, False, {"no_returns", "no_trigger"}),
    ("create_issue_v2", "Create a new issue in a GitHub repository. Use this when the user reports a bug or asks "
     "to track work; returns the issue number and URL.",
     {"owner": d(S, "Repository owner"), "repo": d(S, "Repository name"), "title": d(S, "Issue title")},
     False, False, set()),
    ("list_issues", "List issues in a repository with optional filters for state and labels.",
     {"owner": d(S, "Owner"), "repo": d(S, "Repo"), "state": {"enum": ["open", "closed", "all"]}}, True, False,
     {"no_trigger"}),
    ("send_message", "Send a message to a Slack channel.",
     {"channel": d(S, "Channel ID"), "text": d(S, "Message text")}, False, False,
     {"short_description", "no_returns", "no_trigger"}),
    ("manage_users", "Manage users in the workspace.", {"action": S, "user": S}, False, False,
     {"short_description", "params_undocumented", "no_returns", "side_effects_undocumented", "no_trigger"}),
    ("run", "Run a command.", {"cmd": S}, False, False,
     {"short_description", "generic_name", "params_undocumented", "no_returns", "no_trigger"}),
    ("read_file", "Read the complete contents of a file from the file system. Use this when you need the text of "
     "one file; returns its contents as UTF-8.", {"path": d(S, "Absolute path")}, True, False, {"generic_name"}),
    ("write_file", "Create a new file or completely overwrite an existing file with new content. Use with caution "
     "as it will overwrite existing files without warning.", {"path": d(S, "Path"), "content": d(S, "Text")},
     False, False, {"generic_name", "no_returns"}),
    ("query", "Execute a SQL query.", {"sql": S}, False, False,
     {"short_description", "generic_name", "params_undocumented", "no_returns", "no_trigger"}),
    ("run_select", "Run a read-only SELECT against the analytics warehouse and return up to 500 rows as JSON. "
     "Use it when the user asks a question about metrics.", {"sql": d(S, "A single SELECT statement")}, True, False,
     set()),
    ("delete_record", "Deletes a record by ID.", {"id": S}, False, False,
     {"short_description", "params_undocumented", "no_returns", "no_trigger"}),
    ("weather_forecast", "Get the weather forecast for a location for the next days.",
     {"latitude": d(N, "Latitude"), "longitude": d(N, "Longitude"), "days": d(I, "Days ahead, 1 to 7")},
     True, True, {"no_trigger"}),
    ("process", "Process the input.", {"input": {}}, False, False,
     {"short_description", "generic_name", "params_undocumented", "param_type_missing", "no_returns",
      "side_effects_undocumented", "no_trigger"}),
    ("translate_text", "Translate text into the target language. Use this when the user asks for a translation; "
     "returns the translated text and the detected source language.",
     {"text": d(S, "Text"), "target": d(S, "ISO 639-1 code")}, True, False, set()),
    ("calendar_event", "Calendar event tool.", {"title": S, "start": S, "end": S}, False, False,
     {"no_description", "params_undocumented", "no_returns", "side_effects_undocumented", "no_trigger"}),
    ("schedule_meeting", "Schedule a meeting on the user's calendar and invite the attendees. Use it after the user "
     "has agreed a time; returns the event id.",
     {"title": d(S, "Title"), "start": d(S, "ISO time"), "attendees": {"type": "array", "items": S,
                                                                        "description": "Emails"}},
     False, False, set()),
    ("fetch", "Fetches a URL from the internet and optionally extracts its contents as markdown.",
     {"url": d(S, "URL to fetch"), "raw": d(B, "Return raw HTML")}, True, False, {"generic_name", "no_trigger"}),
    ("browser_click", "Click an element on the page.", {"selector": d(S, "CSS selector")}, False, False,
     {"short_description", "no_returns", "no_trigger"}),
    ("get_customer", "Look up a customer by email and return their profile.", {"email": d(S, "Email")}, True, False,
     {"no_trigger"}),
    ("update", "Update.", {"id": S, "fields": {"type": "object"}}, False, False,
     {"no_description", "generic_name", "params_undocumented", "no_returns", "side_effects_undocumented",
      "no_trigger"}),
    ("refund_payment", "Refund a captured payment in full or in part. Use this only when the user has confirmed "
     "the refund amount; returns the refund id and status.",
     {"payment_id": d(S, "Payment"), "amount": d(N, "Amount in cents; omit for full")}, False, False, set()),
    ("list_files", "List files", {"dir": S}, True, False,
     {"no_description", "params_undocumented", "no_trigger"}),
    ("get_status", "Returns the status of the build.", {"build_id": S}, True, False,
     {"short_description", "params_undocumented", "no_trigger"}),
    ("deploy_service", "Deploy a service to the production cluster. Use this when the release has passed checks.",
     {"service": d(S, "Service name"), "version": d(S, "Image tag")}, False, False, {"no_returns"}),
    ("toolkit_execute", "Execute an action from the toolkit.", {"action": S, "params": {"type": "object"}}, False,
     False, {"generic_name", "params_undocumented", "no_returns", "no_trigger"}),
    ("summarize_document", "Summarize a document stored in the knowledge base. Use it when the user asks for the "
     "gist of a long file; returns a summary under 200 words.", {"doc_id": d(S, "Document id")}, True, False, set()),
    ("pr_merge", "Merge a pull request.", {"number": I}, False, False,
     {"short_description", "params_undocumented", "no_returns", "no_trigger"}),
    ("set_thermostat", "Sets the target temperature of a thermostat. Use when the user asks to heat or cool a room.",
     {"device": d(S, "Device id"), "celsius": d(N, "Target")}, False, False, {"no_returns"}),
    ("find", "Find things.", {"q": S}, True, False,
     {"short_description", "generic_name", "params_undocumented", "no_returns", "no_trigger"}),
    ("upload_asset", "Upload an image to the CDN and return its public URL. Use it before embedding images in a "
     "post.", {"path": d(S, "Local path")}, False, False, set()),
    ("archive_channel", "Archive a Slack channel so no one can post in it.", {"channel": d(S, "Channel ID")},
     False, False, {"no_returns", "no_trigger"}),
    ("lookup_zip", "Look up the city for a US ZIP code.", {"zip": d(S, "Five digits")}, True, True,
     {"no_trigger"}),
    ("notion_tool", "Notion.", {"op": S, "payload": {}}, False, False,
     {"no_description", "params_undocumented", "param_type_missing", "no_returns", "side_effects_undocumented",
      "no_trigger"}),
    ("transfer_funds", "Move money between two of the user's accounts. Use only after explicit confirmation; "
     "returns the transfer id.", {"from": d(S, "Source"), "to": d(S, "Destination"), "amount": d(N, "Amount")},
     False, False, set()),
    ("get_items", "Get items.", {}, True, False,
     {"no_description", "generic_name", "no_trigger"}),
    ("kv_put", "Store a value under a key in the cache, replacing any old value. Use it to remember results "
     "between steps.", {"key": d(S, "Key"), "value": d(S, "Value"), "ttl": d(I, "Seconds")}, False, False,
     {"no_returns"}),
    ("analyze_sentiment", "Analyze sentiment.", {"text": d(S, "Text")}, True, False,
     {"no_description", "no_returns", "no_trigger"}),
    ("jira_transition", "Move a Jira issue to another status in its workflow. Use when work starts or finishes; "
     "returns the new status.", {"key": d(S, "Issue key"), "status": d(S, "Target status")}, False, False, set()),
]


# Written and labelled after rule fixes made on CORPUS (browser verbs count as effects, "use only" is a trigger,
# and a tried rule that a name-only description documents no effects), before the linter saw them. The held-out
# set showed the last rule wrong ("Post a tweet." does say what it changes), so it was taken out again.
HELD_OUT_SPECS = [
    ("post_tweet", "Post a tweet.", {"text": S}, False, False,
     {"short_description", "params_undocumented", "no_returns", "no_trigger"}),
    ("get_repo", "Get details for a GitHub repository, including stars, default branch and topics. Use it before "
     "suggesting where to open a pull request.", {"owner": d(S, "Owner"), "repo": d(S, "Name")}, True, False, set()),
    ("execute", "Execute arbitrary code in the sandbox and return stdout.", {"code": S}, False, False,
     {"generic_name", "params_undocumented", "no_trigger"}),
    ("cancel_order", "Cancels the order. Use when the customer asks; returns the refund amount.",
     {"order_id": d(S, "Order")}, False, False, set()),
    ("list", "List.", {}, True, False, {"no_description", "generic_name", "no_returns", "no_trigger"}),
    ("geocode", "Convert an address to coordinates.", {"address": d(S, "Free text")}, True, True,
     {"short_description", "no_trigger"}),
    ("crm_contact", "Contact operations for the CRM.", {"op": {"enum": ["create", "update", "delete"]},
                                                         "data": {"type": "object"}}, False, False,
     {"short_description", "params_undocumented", "no_returns", "side_effects_undocumented", "no_trigger"}),
    ("rename_file", "Rename a file within the workspace.", {"from": d(S, "Old"), "to": d(S, "New")}, False, False,
     {"short_description", "no_returns", "no_trigger"}),
    ("stock_quote", "Returns the latest price for a ticker symbol. Use it when the user asks how a stock is doing.",
     {"symbol": d(S, "Ticker")}, True, False, set()),
    ("fill_form", "Fill in a form field on the current page.", {"field": d(S, "Label"), "value": d(S, "Text")},
     False, False, {"no_returns", "no_trigger"}),
    ("search_logs", "Search application logs for a pattern over a time range and return matching lines. Use this "
     "when debugging an incident.", {"pattern": d(S, "Regex"), "since": d(S, "ISO time")}, True, False, set()),
    ("do_task", "Does the task.", {"task": S}, False, False,
     {"no_description", "generic_name", "params_undocumented", "no_returns", "side_effects_undocumented",
      "no_trigger"}),
]


def agreement(corpus=None) -> list[tuple[str, int, int, int, int]]:
    rows = []
    for smell in CHECKED:
        tp = fp = fn = support = 0
        for name, desc, props, ro, out, labels in (corpus or CORPUS):
            got = smell in smells(name, desc, {"properties": props}, read_only=ro, has_output_schema=out)
            want = smell in labels
            support += want
            tp += got and want
            fp += got and not want
            fn += want and not got
        rows.append((smell, support, tp, fp, fn))
    return rows


def _read_only(name: str) -> bool:
    verb = name.split("_", 1)[1] if "_" in name else name
    return verb.split("_")[0] in {"get", "list", "find", "search", "lookup", "show", "read", "check", "count", "view"}


def catalog() -> tuple[int, dict[str, int], int, int, list[Tool], list[Tool]]:
    counts = {s: 0 for s in CHECKED}
    plain, disclosed = [], []
    base_chars = extra_chars = n_disc = 0
    specs = catalog_specs()
    for n, _ns, desc, params in specs:
        found = smells(n, desc, params, read_only=_read_only(n), has_output_schema=False)
        for s in found:
            counts[s] += 1
        t = Tool(ToolSchema(n, desc, params), lambda c, a: "")
        plain.append(t)
        d2 = desc
        if "side_effects_undocumented" in found:
            line = disclosure(t)
            d2 = desc + "\n" + line
            extra_chars += len(line) + 1
            n_disc += 1
        base_chars += len(desc)
        disclosed.append(Tool(ToolSchema(n, d2, params), lambda c, a: ""))
    return len(specs), counts, n_disc, extra_chars // 4, plain, disclosed


def recall(tools: list[Tool]) -> dict[str, tuple[int, float, float]]:
    idx = ts.BM25Index(tools)
    out = {}
    for sname, qs in {"in_vocab": STEPS, "held_out": HELD_OUT, "frozen": FROZEN}.items():
        n = h1 = h5 = 0
        for target, queries in qs.items():
            for q in queries:
                top = [t.name for _, t in idx.search(q, 5)]
                n += 1
                h1 += bool(top) and top[0] == target
                h5 += target in top
        out[sname] = (n, h1 / n, h5 / n)
    return out


def main() -> None:
    for title, corpus in ((f"1a. Agreement with hand labels ({len(CORPUS)} specs)", CORPUS),
                          (f"1b. Held out ({len(HELD_OUT_SPECS)} specs, labelled after the rule fixes)", HELD_OUT_SPECS)):
        print(title)
        print(f"{'smell':<27} {'labelled':>8} {'precision':>9} {'recall':>7}")
        for smell, sup, tp, fp, fn in agreement(corpus):
            p = tp / (tp + fp) if tp + fp else 1.0
            r = tp / (tp + fn) if tp + fn else 1.0
            print(f"{smell:<27} {sup:>8} {p:>9.2f} {r:>7.2f}")
    n, counts, n_disc, tok, plain, disclosed = catalog()
    print(f"\n2. Bench catalog ({n} tools): tools hit per smell")
    for s, c in counts.items():
        print(f"  {s:<27} {c}")
    print(f"  disclosure lines: {n_disc} tools, about {tok} tokens in all")
    print("\n3. Search recall (recall@1 / recall@5)")
    a, b = recall(plain), recall(disclosed)
    for sname in a:
        print(f"  {sname:<9} n={a[sname][0]:<3} plain {a[sname][1]:.2f} / {a[sname][2]:.2f}   "
              f"with lines {b[sname][1]:.2f} / {b[sname][2]:.2f}")


if __name__ == "__main__":
    main()
