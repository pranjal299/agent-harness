#!/bin/sh
# Lead round 40: the full suite now runs past 10 minutes in one process. This runs it in two halves at once
# (alternate test files) and prints each half's summary. Run from the repo root.
set -u
root=$(pwd)
find . -name __pycache__ -prune -exec rm -rf {} +
ls tests/test_*.py | sort > /tmp/th-all.txt
split -n r/2 /tmp/th-all.txt /tmp/th-part-
for p in /tmp/th-part-aa /tmp/th-part-ab; do
  (mods=$(sed 's#tests/##;s#\.py$##' "$p" | tr '\n' ' ')
   cd tests && PYTHONPATH="$root:$root/tests" python3 -m unittest $mods > "$p.out" 2>&1) &
done
wait
for p in /tmp/th-part-aa /tmp/th-part-ab; do grep -E "^(FAIL|ERROR):|^Ran|^OK|^FAILED" "$p.out"; done
