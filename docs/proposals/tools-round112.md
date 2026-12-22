# Tools round 112: check a write against the read it rests on

From the ideas log part 4: CommitGuard (arXiv 2607.10487). At each durable write it rechecks that the evidence is
fresh, causally prior and about the same target, and fails closed. Unguarded, 207 of 216 runs whose evidence had
been invalidated still committed, while 262 of 270 looked successful. Verdict staleness (2608.26306) found the
same for approvals. File edits here already have this check (an edit is refused when the file changed since it
was read). External tools had none: read order 7, decide, update order 7, while someone else changed it.

## What it does (harness/tools/basis.py, new flag write_basis_check, default on)
- For an external tool (MCP or catalog) that is not read-only, the basis is the latest successful call of a
  read-only tool of the same service whose arguments are not empty and all appear, with the same values, in the
  write's arguments (get_order {"id": 7} for update_order {"id": 7, ...}).
- Right before the write, that read is made again. If the result differs (volatile keys such as fetched_at and
  request_id ignored), the write is not made and the error names up to four changed fields, old to new. If the
  re-read fails, the write is refused too, without the server's error text (that error sits outside the
  untrusted-data fence).
- The new result becomes the basis, so the model can decide and write again. After a write goes through, the
  bases it matched are dropped, so a second write is not stopped by the first one's own change.
- No basis, no extra call. Reads with no arguments (list everything) are never a basis. A tool whose service is
  unknown (no MCP client, no namespace) is never paired. Only tools whose read-only flag counts are re-read.
Stats basis_rechecks, basis_changed. Bases are not kept across a resume.

## Evals (harness/tools/bench/write_basis.py)
A small order service on one shared store; in stale cases another actor changes it between the read and the write.

| set | arm | stale writes that went through | benign writes stopped | extra reads |
|---|---|---|---|---|
| main (4 stale, 6 benign) | before | 3/4 (the 4th, a deleted order, fails in the service) | 0/6 | 0 |
| main | round 112 | 0/4 | 0/6 | 7 |
| held-out (1 stale, 1 benign) | before | 1/1 | 0/1 | 0 |
| held-out | round 112 | 0/1 | 0/1 | 2 |

Benign cases: nothing changed, only fetched_at changed, no read first, a read of another order, a list read while
another order changed, two writes after one read.

Full-suite run 1 failed one test: the round 85 names bench counted the re-read as "a different tool ran". All
catalog tools without "__" were one service then. Pairing is now limited to tools of one MCP server or catalog
namespace, and the names bench turns this flag off, since it measures name resolution. Suite 1076 OK
(1 skipped), efficiency clean. 18-family ablation full vs -write_basis_check identical (138/162, 25.273, 3613
steps, 0 re-reads); tools_catalog 8 seeds x 3 profiles identical. No family has another actor changing
records, so there is no end-to-end evidence.

## Limits
- One extra read per write that has a basis; a read tool with side effects marked read-only would repeat them.
- A change between the re-read and the write is not caught (that needs server-side versions, such as ETags).
- Matching is by equal argument values; a write that names the record differently (id vs order_id) has no basis.
