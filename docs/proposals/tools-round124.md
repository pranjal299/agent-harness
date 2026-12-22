# Tools round 124: list_shape_repair

**Problem.** strict_schema turns a plain string sent for an array into a one-item list. "billing, urgent, vip" becomes
["billing, urgent, vip"], one tag, stored without a word. "a@x.com,b@y.org" for an email list and "10.0.0.1, 10.0.0.2"
for an IP list go through the same way. The reverse slip, a list sent for a parameter described as "comma-separated
emails", is refused and costs a turn. Databricks (AI Engineer Sydney, Dec 2026, ideas log) traced about $100k a year of
model spend to one tool that split a comma line and got the wrong input type, and advised tools that accept both shapes.

**Change.** `harness/tools/listshape.py`, flag `list_shape_repair` (on by default), used by strict_schema's coercion
(`schema.validate(..., lists=True)`):
- array wanted, string with commas, semicolons or line breaks sent: split when every part is plainly one item (enum
  members, integers or numbers, matches the items' pattern or format: email, uri, date, date-time, uuid, ipv4), or when
  the parameter's own description says its values are comma-separated. A string that is itself an allowed item stays
  one item. Otherwise the call is refused with a hint to send a JSON array (two example forms). A string without a
  separator is wrapped as before.
- string wanted, list of strings or numbers sent: joined when the description names the separator (comma, space,
  semicolon, newline, pipe). Otherwise refused as before.
Also: result_fields' injected parameter description now says it takes a list or comma-separated paths (its own code
already split them; the new rule would otherwise refuse "a.b, c.d" there).

**Bench** (`python3 -m harness.tools.bench.list_shape`): each case is a parameter schema, what a model sent and what it
meant, run through the agent with strict_schema.

| set | arm | right first time | sent back (one extra turn) | silent wrong |
|---|---|---|---|---|
| dev, 12 cases | off | 3 | 5 | 4 |
| dev | on | 8 | 4 | 0 |
| held-out, 11 cases (run once) | off | 3 | 5 | 3 |
| held-out | on, first run | 7 | 4 | 0 |
| held-out | on, after the description rule | 8 | 3 | 0 |

The description rule (an array whose description says comma-separated) came from the suite failure on result_fields and
fixes one held-out case; it was added after the held-out run. Cost: one dev case that was right before is now sent back
(a single name "Smith, John" for a plain list of strings), since the harness cannot tell it from two items.

**Checks.** Suite 1,137 OK; efficiency clean; 18-family ablation full vs -list_shape_repair identical (138/162, cost
25.273, 3,613 steps); tools_catalog identical.

**Limits.** Real model inputs not sampled; cases are hand-written. Splitting plain strings on line breaks is refused
too, though it is usually safe.
