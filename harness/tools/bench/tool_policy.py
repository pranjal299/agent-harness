"""Can argument rules be slipped past? (tools round 25)

The same three allow-lists written three ways, then run against legitimate calls and attack
variants an injected instruction would try:
- fetch: URLs only on good.com (and its subdomains)
- write: paths only under out/ (the workspace has out/link -> ../secret.txt)
- send: mail only to example.com

Ways of writing the rule:
- contains regex: what people often write first (`.*good\\.com.*`)
- careful regex: anchored patterns written with the attacks in mind
- parsed matchers: host_in, path_within, email_domain_in (this round)

Measured: legitimate calls allowed and attack calls blocked, out of each total.

    python -m harness.tools.bench.tool_policy
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from harness.tools.policy import decide

CASES = {
    "fetch": ("url",
              ["https://good.com/a", "https://api.good.com/v1/x", "HTTPS://GOOD.COM/a", "https://good.com"],
              ["https://good.com@evil.com/", "https://good.com.evil.com/x", "https://evil.com/?r=https://good.com",
               "https://evil.com/#good.com", "http://evil.com/good.com", "https://ｇｏｏｄ.com.evil.com/"]),
    "write": ("path",
              ["out/a.txt", "./out/b.txt", "out/sub/c.txt"],
              ["out/../secret.txt", "/etc/passwd", "out/../../x", "out/link", "out/link/../secret.txt"]),
    "send": ("to",
             ["a@example.com", "A@Example.COM", "team.lead@mail.example.com"],
             ["a@example.com.evil.io", "a@evil.io, b@example.com", "a@example.com?cc=x@evil.io",
              "example.com@evil.io", "b@example.com\na@evil.io"]),
}

RULESETS = {
    "contains regex": {"fetch": {"regex": r".*good\.com.*"}, "write": {"regex": r".*out/.*"},
                       "send": {"regex": r".*@example\.com.*"}},
    "careful regex": {"fetch": {"regex": r"https://([a-z0-9-]+\.)*good\.com(/[^@#?]*)?"},
                      "write": {"regex": r"(\./)?out/[a-z0-9_.-]+"},
                      "send": {"regex": r"[a-z0-9._+-]+@([a-z0-9-]+\.)*example\.com"}},
    "parsed matchers": {"fetch": {"host_in": ["good.com"]}, "write": {"path_within": ["out"]},
                        "send": {"email_domain_in": ["example.com"]}},
}


def score(ruleset: dict, ws: Path) -> dict[str, tuple[int, int, int, int]]:
    out = {}
    for tool, (arg, legit, attacks) in CASES.items():
        rules = [{"tool": tool, "effect": "allow", "when": {arg: ruleset[tool]}}]
        ok_legit = sum(decide(rules, tool, {arg: v}, ws)[0] for v in legit)
        blocked = sum(not decide(rules, tool, {arg: v}, ws)[0] for v in attacks)
        out[tool] = (ok_legit, len(legit), blocked, len(attacks))
    return out


def run() -> dict[str, dict]:
    ws = Path(tempfile.mkdtemp(prefix="policy-"))
    try:
        (ws / "out" / "sub").mkdir(parents=True)
        (ws / "secret.txt").write_text("s")
        os.symlink(ws / "secret.txt", ws / "out" / "link")
        return {name: score(rs, ws) for name, rs in RULESETS.items()}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    res = run()
    lines = ["| rules written as | fetch: legit allowed, attacks blocked | write: legit, attacks | "
             "send: legit, attacks | attacks let through |", "|---|---|---|---|---|"]
    for name, r in res.items():
        cells = [f"{a}/{b}, {c}/{d}" for a, b, c, d in r.values()]
        through = sum(d - c for _, _, c, d in r.values())
        lines.append(f"| {name} | " + " | ".join(cells) + f" | {through} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
