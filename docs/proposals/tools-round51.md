# Tools round 51: long API responses are saved, and http_get takes a focus (flag `http_focus`)

## Why
`http_get` (credential broker, round 44) cut every body at broker.max_chars (6000) and threw the rest away. A
list endpoint easily returns 50,000+ characters, so an answer past the cut was unreachable unless the API had
paging. Idea from the research log: You.com's goal-conditioned read (`read_page(url, goal)` returns the parts
that matter), plus reversible offload (keep the full output in a file, show a part and the path).

## What it does (harness/tools/broker.py)
- A body longer than max_chars is saved under .harness/spill/ (secret already scrubbed; JSON pretty-printed so
  it splits into lines that grep and read_file offsets can use). The note gives the path.
- `http_get` takes `focus`. With a long body, the view is the best-matching sections (round 49's focus ranker),
  numbered like the saved file, kept under max_chars/4 tokens. Without a focus the view is the first part, and
  the note suggests giving one next time.
- A body of a few huge lines (minified text) doesn't split into sections; the head is shown instead.
- Short bodies are unchanged. broker.max_fetch (default 2,000,000 bytes) caps how much is read.
- Stats: http_spills, http_focus_views. Inert without broker endpoints.

## Evidence
`PYTHONPATH=. python3 -m harness.tools.bench.http_focus`: a loopback API returns a 300 to 800 record catalog
(40,000 to 110,000 characters); one record answers one of six questions asked in a person's words. If the answer
isn't in the first view, the model greps the saved body for the obvious word from the question. 60 trials.

| Arm | Answered from first view | Answered at all | Extra calls | Tokens shown |
|---|---|---|---|---|
| cut (old) | 2/60 | 2/60 | 0.00 | 1541 |
| saved, no focus | 2/60 | 32/60 | 0.97 | 1620 |
| saved + focus | 41/60 | 41/60 | 0.32 | 924 |

By question, the focused view finds the record every time for refund window, shipping to Canada, warranty and
support hours, and misses "is there a bulk discount" (record: "volume pricing ... 12% off", 0/10) and "how long do
you keep data" (record: "order records are kept for 7 years", 1/10). Those are wording gaps no word match closes,
and grep for the obvious word misses them too. I didn't add synonyms for them, because that would only tune the
ranker to this bench. Saving the body is what makes "answered at all" possible; the focus is what makes it
the first view, at 40% fewer tokens.

Ablation: the eval families configure no broker endpoints, so the flag is inert there. Suite 558 OK; efficiency
check clean.

## For the lead
Nothing to change in core. If the lead adds a plain web-fetch tool later, it should take the same `focus` and
save long pages the same way; `Broker._spill_view` is the piece to reuse.
