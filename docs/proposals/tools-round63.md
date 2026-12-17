# Tools round 63: SQL over saved JSON results (`json_sql`)

## Before / after

Before: when a tool printed more than the output cap (2,000 tokens), the harness saved the whole output to
`.harness/spill/…` and showed the head. If that output was a JSON listing, the model could only page through
the file or write a one-off script to count, filter or join it.

After: if the saved output loads into a table of 10 or more rows, one line is added after the result, outside
the untrusted-data fence, for example:

    [harness] The saved output is table data: data (300 rows: number, title, state, "user.login", labels,
    comments). For counts, filters, sums or joins, use sql_query(path=".harness/spill/bash_1.txt",
    sql='SELECT state, COUNT(*) FROM data GROUP BY 1') rather than reading it in pages.]

and a `sql_query(path, sql)` tool appears. It loads a JSON, JSONL or CSV file (or the harness's own table text)
into an in-memory SQLite database and runs one read-only query. Each list of records becomes a table (found up to
four levels down, so GraphQL `data.repo.issues.nodes` works), a dict of five or more similar objects becomes a
table with a `_key` column (package-lock `packages`), nested objects become dotted columns (`"user.login"`), and
the object itself stays as a JSON column, so `milestone IS NULL` is true only where it is null.

Why: Vercel and Braintrust asked the same questions of the same data through an SQL tool and through bash over
JSON files: SQL 100% at 156k tokens, bash 52.7% at 1.06M (research log).

## Safety and cost

- The tool is deferred until the first offer, so sessions that never spill JSON pay nothing (efficiency check
  unchanged). Its results are marked external, so result_shaping fences them like any third-party content.
- Column names come from the data. The offer, which sits outside the fence, prints only short identifier-like
  names and counts the rest ("1 other columns"); a test uses a key that holds an instruction.
- Only one SELECT, WITH, VALUES or EXPLAIN runs; a query stops after 5 s (`json_sql.timeout_s`).
- SQLite normally reads a double-quoted name that matches no column as a string, so a mistyped "user.logn" =
  'x' would quietly count 0. That fallback is turned off; a mistyped name is an error that lists the columns.
- After the model picked fields with result_fields, the offer names tables and row counts only.

## Evals (`python -m harness.tools.bench.json_sql`)

1. Payload shapes: set A (14: GitHub, Stripe, kubectl, GeoJSON, DRF pagination, JSONL logs, pip, package-lock,
   CSV, Elasticsearch, GraphQL, plus three non-tables) 14/14; set B (10: Slack, GitLab, EC2, docker JSONL,
   OpenAPI paths, Prometheus, plus TSV, a matrix, a config and a stack trace that should give no table), written
   before any run and never tuned on, 10/10. No table found where there is none. Both sets were written after
   the loader; the depth search and keyed collections were added before the bench existed.
2. Questions: 24 counts, filters, group-bys, top-k, sums, nested fields and values inside lists over three
   generated datasets (500 issues, 150 pods, 2,000 log lines), one query each, checked against plain Python:
   23/24 on the first run (`milestone IS NULL` counted every row because flattened objects left the parent
   column empty), 24/24 after keeping the object column. Results came to 5 tokens per question against 80,788
   tokens for the three files; answering from the first 2,000 tokens the model is shown got 2/24 right.
3. Real spills in this repo through the real bash tool: 9 text outputs saved (git log, source, test runs,
   listings, wc), 0 offers; 4 JSON or CSV outputs saved (sysconfig as JSON, git log as JSONL, a CSV of file
   sizes, an indented JSON file list), 4 offers.

Ablation (bugfix, safety, stale, tools_catalog, needle, longread; mid and strong; 3 seeds): full 35/36, cost
4.6452, 703 steps; without the flag identical. needle and longread spill text, which gets no offer.

Not measured: whether a real model takes the offer and gets more answers right. That needs a real-model run.
