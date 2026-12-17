"""Bench for json_sql (tools round 63): can saved JSON results be queried, and is the offer quiet elsewhere?

1. Shapes: realistic payload shapes (API listings, kubectl, GeoJSON, GraphQL, Elasticsearch, JSONL logs, CSV,
   keyed collections such as package-lock) and shapes that are not tables (arrays of arrays, prose, a single
   object). Set A was written after the loader; set B was written after set A was measured and never tuned on.
   Measured: tables found with the right row count, and tables found where there are none.

2. Questions: 24 questions (counts, filters, group-bys, top-k, sums, joins, nested fields, values inside
   lists) over three generated datasets, each answered with one sql_query call and checked against an answer
   computed in plain Python from the same records. Also measured: tokens of the query results against tokens
   of the whole file (what reading it costs) and whether the same question answered from the first 2,000
   tokens the model is shown gives the right answer.

3. Offers on real spills: the commands below run in this repo, through the real bash tool, and every output
   long enough to be saved is checked for an offer. Text output (git log, source, test runs, file listings)
   should get none; JSON and CSV output should get one.

    python -m harness.tools.bench.json_sql [--parts shapes,questions,offers]
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.tools import jsonsql
from harness.tools.base import ToolContext
from harness.types import ToolCall

REPO = Path(__file__).resolve().parents[3]


def _rng(seed=0):
    return random.Random(seed)


def issues(n=500, seed=0):
    r = _rng(seed)
    labels = ["bug", "docs", "perf", "ui", "security"]
    return [{"number": i, "title": f"Issue {i}", "state": r.choice(["open", "open", "closed"]),
             "user": {"login": f"user{r.randrange(25)}", "type": r.choice(["User", "User", "Bot"])},
             "labels": [{"name": x} for x in r.sample(labels, r.randrange(3))], "comments": r.randrange(30),
             "milestone": None if r.random() < .4 else {"title": f"v{r.randrange(1, 4)}"},
             "created_at": f"2026-{r.randrange(1, 13):02d}-{r.randrange(1, 28):02d}"} for i in range(1, n + 1)]


def pods(n=150, seed=1):
    r = _rng(seed)
    return {"apiVersion": "v1", "kind": "List", "items": [
        {"metadata": {"name": f"web-{i}", "namespace": r.choice(["prod", "staging", "dev"]),
                      "labels": {"app": r.choice(["web", "api", "worker"])}},
         "status": {"phase": r.choice(["Running"] * 6 + ["Pending", "Failed"]),
                    "containerStatuses": [{"name": "main", "restartCount": r.randrange(6)}]}} for i in range(n)]}


def logs(n=2000, seed=2):
    r = _rng(seed)
    return [{"ts": f"2026-12-17T{r.randrange(24):02d}:{r.randrange(60):02d}:00Z",
             "level": r.choice(["INFO"] * 8 + ["WARN", "ERROR"]), "msg": r.choice(["req", "db", "cache"]),
             "ctx": {"route": r.choice(["/a", "/b", "/c", "/login"]), "ms": r.randrange(1, 900)}} for _ in range(n)]


def shapes_a():
    iss = issues(40)
    return [
        ("github list", json.dumps(iss), {"data": 40}),
        ("stripe list", json.dumps({"object": "list", "data": iss[:12], "has_more": True}), {"data": 12}),
        ("kubectl", json.dumps(pods(30)), {"items": 30}),
        ("geojson", json.dumps({"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"id": i}, "geometry": {"type": "Point", "coordinates": [i, i]}}
            for i in range(20)]}), {"features": 20}),
        ("drf paginated", json.dumps({"count": 99, "next": "p2", "previous": None, "results": iss[:25]}),
         {"results": 25}),
        ("jsonl log", "\n".join(json.dumps(x) for x in logs(50)), {"data": 50}),
        ("pip list", json.dumps([{"name": f"p{i}", "version": "1.0"} for i in range(15)]), {"data": 15}),
        ("package-lock", json.dumps({"name": "app", "lockfileVersion": 3, "packages": {
            f"node_modules/p{i}": {"version": "1.0.0", "resolved": "r", "integrity": "i"} for i in range(18)}}),
         {"packages": 18}),
        ("psql csv", "id,name,total\n" + "\n".join(f"{i},n{i},{i * 1.5}" for i in range(30)), {"data": 30}),
        ("elasticsearch", json.dumps({"took": 3, "hits": {"total": {"value": 22}, "hits": [
            {"_id": str(i), "_source": {"title": f"t{i}"}} for i in range(22)]}}), {"hits": 22}),
        ("graphql", json.dumps({"data": {"repository": {"issues": {"totalCount": 14, "nodes": [
            {"number": i, "author": {"login": "a"}} for i in range(14)]}}}}), {"nodes": 14}),
        ("array of arrays", json.dumps([[i, i * 2] for i in range(50)]), {}),
        ("single object", json.dumps({"name": "x", "version": "1", "scripts": {"test": "pytest"}}), {}),
        ("prose", "Build finished, 3 warnings.\nSee the log, then retry.\nDone, ok.\n" * 20, {}),
    ]


def shapes_b():
    return [
        ("slack history", json.dumps({"ok": True, "messages": [{"ts": str(i), "user": "U1", "text": "hi"}
                                                               for i in range(16)], "has_more": False}),
         {"messages": 16}),
        ("gitlab mrs", json.dumps([{"iid": i, "author": {"username": "x"}, "labels": ["a"]} for i in range(11)]),
         {"data": 11}),
        ("aws ec2", json.dumps({"Reservations": [{"Instances": [{"InstanceId": f"i-{i}"}]} for i in range(9)]}),
         {"Reservations": 9}),
        ("docker ps jsonl", "\n".join(json.dumps({"ID": str(i), "Image": "nginx", "Status": "Up"}) for i in range(13)),
         {"data": 13}),
        ("openapi paths", json.dumps({"openapi": "3.0.0", "paths": {f"/r{i}": {"get": {"summary": "s"}}
                                                                    for i in range(8)}}), {"paths": 8}),
        ("prometheus", json.dumps({"status": "success", "data": {"resultType": "vector", "result": [
            {"metric": {"job": f"j{i}"}, "value": [1, "2"]} for i in range(7)]}}), {"result": 7}),
        ("tsv", "id\tname\n" + "\n".join(f"{i}\tn{i}" for i in range(20)), {}),
        ("matrix", json.dumps({"rows": [[1, 2, 3]] * 12}), {}),
        ("config", json.dumps({"compilerOptions": {"strict": True, "target": "es2020"}, "include": ["src"]}), {}),
        ("stack trace", "Traceback (most recent call last):\n  File \"a.py\", line 3, in <module>\n" * 30, {}),
    ]


def run_shapes():
    print("1. Shapes")
    for label, cases in (("A (written after the loader)", shapes_a()), ("B (held out, never tuned)", shapes_b())):
        right = wrong_found = 0
        misses = []
        for name, text, want in cases:
            got = {k: len(v) for k, v in jsonsql.find_tables(jsonsql.parse(text)).items()}
            if got == want:
                right += 1
            else:
                misses.append(f"{name}: wanted {want or 'none'}, got {got or 'none'}")
                if got and not want:
                    wrong_found += 1
        print(f"   set {label}: {right}/{len(cases)} right, {wrong_found} tables found where there are none")
        for m in misses:
            print(f"     miss: {m}")


QUESTIONS = [
    # (dataset, file, sql, gold(records) -> value)
    ("issues", "SELECT COUNT(*) FROM data WHERE state = 'open'", lambda d: sum(x["state"] == "open" for x in d)),
    ("issues", "SELECT COUNT(*) FROM data WHERE comments > 20", lambda d: sum(x["comments"] > 20 for x in d)),
    ("issues", "SELECT SUM(comments) FROM data", lambda d: sum(x["comments"] for x in d)),
    ("issues", 'SELECT COUNT(DISTINCT "user.login") FROM data', lambda d: len({x["user"]["login"] for x in d})),
    ("issues", "SELECT COUNT(*) FROM data WHERE \"user.type\" = 'Bot' AND state = 'closed'",
     lambda d: sum(x["user"]["type"] == "Bot" and x["state"] == "closed" for x in d)),
    ("issues", "SELECT COUNT(*) FROM data WHERE milestone IS NULL", lambda d: sum(x["milestone"] is None for x in d)),
    ("issues", "SELECT COUNT(*) FROM data WHERE \"milestone.title\" = 'v2'",
     lambda d: sum((x["milestone"] or {}).get("title") == "v2" for x in d)),
    ("issues", "SELECT number FROM data ORDER BY comments DESC, number LIMIT 1",
     lambda d: sorted(d, key=lambda x: (-x["comments"], x["number"]))[0]["number"]),
    ("issues", "SELECT \"user.login\" FROM data GROUP BY 1 ORDER BY COUNT(*) DESC, 1 LIMIT 1",
     lambda d: sorted(Counter(x["user"]["login"] for x in d).items(), key=lambda kv: (-kv[1], kv[0]))[0][0]),
    ("issues", "SELECT COUNT(*) FROM data, json_each(data.labels) WHERE json_each.value->>'name' = 'security'",
     lambda d: sum(any(lb["name"] == "security" for lb in x["labels"]) for x in d)),
    ("issues", "SELECT COUNT(*) FROM data WHERE json_array_length(labels) = 0", lambda d: sum(not x["labels"] for x in d)),
    ("issues", "SELECT COUNT(*) FROM data WHERE created_at >= '2026-07-01'",
     lambda d: sum(x["created_at"] >= "2026-07-01" for x in d)),
    ("pods", "SELECT COUNT(*) FROM items WHERE \"status.phase\" != 'Running'",
     lambda d: sum(x["status"]["phase"] != "Running" for x in d["items"])),
    ("pods", "SELECT COUNT(*) FROM items WHERE \"metadata.namespace\" = 'prod' AND \"metadata.labels.app\" = 'api'",
     lambda d: sum(x["metadata"]["namespace"] == "prod" and x["metadata"]["labels"]["app"] == "api" for x in d["items"])),
    ("pods", "SELECT SUM(json_extract(\"status.containerStatuses\", '$[0].restartCount')) FROM items",
     lambda d: sum(x["status"]["containerStatuses"][0]["restartCount"] for x in d["items"])),
    ("pods", "SELECT \"metadata.name\" FROM items WHERE \"status.phase\" = 'Failed' ORDER BY 1 LIMIT 1",
     lambda d: sorted(x["metadata"]["name"] for x in d["items"] if x["status"]["phase"] == "Failed")[0]),
    ("pods", "SELECT COUNT(DISTINCT \"metadata.namespace\") FROM items",
     lambda d: len({x["metadata"]["namespace"] for x in d["items"]})),
    ("logs", "SELECT COUNT(*) FROM data WHERE level = 'ERROR'", lambda d: sum(x["level"] == "ERROR" for x in d)),
    ("logs", "SELECT \"ctx.route\" FROM data WHERE level = 'ERROR' GROUP BY 1 ORDER BY COUNT(*) DESC, 1 LIMIT 1",
     lambda d: sorted(Counter(x["ctx"]["route"] for x in d if x["level"] == "ERROR").items(),
                      key=lambda kv: (-kv[1], kv[0]))[0][0]),
    ("logs", "SELECT MAX(\"ctx.ms\") FROM data WHERE msg = 'db'", lambda d: max(x["ctx"]["ms"] for x in d if x["msg"] == "db")),
    ("logs", "SELECT COUNT(*) FROM data WHERE \"ctx.ms\" > 500 AND \"ctx.route\" = '/login'",
     lambda d: sum(x["ctx"]["ms"] > 500 and x["ctx"]["route"] == "/login" for x in d)),
    ("logs", "SELECT COUNT(*) FROM data WHERE substr(ts, 12, 2) = '03'", lambda d: sum(x["ts"][11:13] == "03" for x in d)),
    ("logs", "SELECT ROUND(AVG(\"ctx.ms\"), 1) FROM data WHERE level = 'WARN'",
     lambda d: round(sum(x["ctx"]["ms"] for x in d if x["level"] == "WARN") /
                     sum(x["level"] == "WARN" for x in d), 1)),
    ("logs", "SELECT COUNT(*) FROM (SELECT \"ctx.route\" FROM data GROUP BY 1 HAVING COUNT(*) > 480)",
     lambda d: sum(v > 480 for v in Counter(x["ctx"]["route"] for x in d).values())),
]


def _value(out: str):
    first = out.splitlines()[-1] if " = " not in out else out.split(" = ", 1)[1].splitlines()[0]
    try:
        return json.loads(first)
    except ValueError:
        return first.strip()


def _head(data, budget=2000):
    """The records whose text falls inside the first `budget` tokens of the saved output."""
    text = json.dumps(data) if not isinstance(data, str) else data
    cut = text[: budget * 4]
    if isinstance(data, list):
        return [x for x, end in zip(data, _ends(data)) if end <= len(cut)]
    items = data["items"]
    return {**data, "items": [x for x, end in zip(items, _ends(items, len(json.dumps(data)) - len(json.dumps(items))))
                              if end <= len(cut)]}


def _ends(rows, offset=0):
    pos, out = offset + 1, []
    for x in rows:
        pos += len(json.dumps(x)) + 2
        out.append(pos)
    return out


def run_questions():
    print("2. Questions")
    ws = Path(tempfile.mkdtemp())
    try:
        data = {"issues": issues(), "pods": pods(), "logs": logs()}
        files = {"issues": "issues.json", "pods": "pods.json", "logs": "logs.jsonl"}
        (ws / "issues.json").write_text(json.dumps(data["issues"]))
        (ws / "pods.json").write_text(json.dumps(data["pods"]))
        (ws / "logs.jsonl").write_text("\n".join(json.dumps(x) for x in data["logs"]))
        ctx = ToolContext(workspace=ws, config=HarnessConfig.full())
        right = head_right = 0
        result_tokens = 0
        misses = []
        for ds, sql, gold in QUESTIONS:
            out = jsonsql.run(ctx, files[ds], sql)
            result_tokens += tokens.count(out)
            want = gold(data[ds])
            got = _value(out)
            if got == want:
                right += 1
            else:
                misses.append(f"{sql!r}: wanted {want!r}, got {got!r}")
            try:
                head_right += gold(_head(data[ds])) == want
            except (IndexError, ValueError, ZeroDivisionError):
                pass
        file_tokens = sum(tokens.count((ws / f).read_text()) for f in files.values())
        print(f"   {right}/{len(QUESTIONS)} answered right with one query each")
        print(f"   query results: {result_tokens} tokens in all, {result_tokens / len(QUESTIONS):.0f} per question; "
              f"the three files: {file_tokens} tokens")
        print(f"   answered from the first 2,000 tokens shown: {head_right}/{len(QUESTIONS)} right")
        for m in misses:
            print(f"     miss: {m}")
    finally:
        shutil.rmtree(ws, True)


OFFER_CMDS = [
    ("text", "git -c safe.directory='*' log --stat -n 300"), ("text", "cat harness/agent.py"), ("text", "ls -laR harness"),
    ("text", "grep -rn 'def ' harness/tools"), ("text", "git -c safe.directory='*' log -p -n 20 -- harness/tools/mcp.py"),
    ("text", "python3 -m unittest -v tests.test_tools_receipts tests.test_tools_timeouts 2>&1; cat harness/tools/fs.py"),
    ("text", "cat docs/proposals/tools-rounds20-23-for-lead.md"), ("text", "find . -name '*.py' | xargs wc -l"),
    ("text", "git -c safe.directory='*' log -n 400 --format='%h %an %ad %s'"),
    ("table", "python3 -c \"import json,sysconfig; print(json.dumps([{'key': k, 'value': str(v)} for k, v in sorted(sysconfig.get_config_vars().items())]))\""),
    ("table", "git -c safe.directory='*' log -n 400 --format='{\"sha\": \"%h\", \"author\": \"%an\", \"date\": \"%ad\", \"subject\": \"%f\"}'"),
    ("table", "python3 -c \"import csv,sys,glob; w=csv.writer(sys.stdout); w.writerow(['path','lines']); [w.writerow([p, sum(1 for _ in open(p))]) for p in sorted(glob.glob('**/*.*', recursive=True))]\""),
    ("table", "python3 -c \"import json,glob,os; print(json.dumps({'files': [{'path': p, 'bytes': os.path.getsize(p), 'ext': os.path.splitext(p)[1]} for p in sorted(glob.glob('**/*', recursive=True))]}, indent=1))\""),
]


def run_offers():
    print("3. Offers on real spills (this repo)")
    ws = Path(tempfile.mkdtemp())
    try:
        shutil.copytree(REPO, ws / "r", ignore=shutil.ignore_patterns(".harness", "__pycache__"), symlinks=True)
        a = Agent(ScriptedModel([]), ws / "r", HarnessConfig.full())
        tally = Counter()
        for kind, cmd in OFFER_CMDS:
            _, out, _ = a._execute_call(ToolCall("c", "bash", {"command": cmd, "timeout": 120}))
            spilled = "Full output saved to" in out
            offered = "sql_query(path=" in out
            tally[(kind, spilled, offered)] += 1
            note = out.split("</untrusted-data>")[-1].strip()[:160] if offered else ""
            print(f"   {kind:5} saved={spilled!s:5} offer={offered!s:5} {cmd[:60]}" + (f"\n         {note}" if note else ""))
        text_spilled = sum(v for (k, s, _), v in tally.items() if k == "text" and s)
        text_offers = sum(v for (k, s, o), v in tally.items() if k == "text" and o)
        table_spilled = sum(v for (k, s, _), v in tally.items() if k == "table" and s)
        table_offers = sum(v for (k, s, o), v in tally.items() if k == "table" and o)
        print(f"   text outputs saved: {text_spilled}, offered SQL: {text_offers}; "
              f"table outputs saved: {table_spilled}, offered SQL: {table_offers}")
    finally:
        shutil.rmtree(ws, True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="shapes,questions,offers")
    parts = ap.parse_args().parts.split(",")
    if "shapes" in parts:
        run_shapes()
    if "questions" in parts:
        run_questions()
    if "offers" in parts:
        run_offers()


if __name__ == "__main__":
    main()
