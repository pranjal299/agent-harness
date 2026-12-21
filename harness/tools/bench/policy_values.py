"""Bench for tool_policy_strict_values (tools round 101): values the policy and the tool read differently.

The Oathpost differential study (ideas log Dec 21) ran one policy at four interception points and found
the gaps in how each read values: integers at or above 2^53 lost precision on one path and slipped a limit.
Each case here is a rule, a value, and what the tool does with that value (its own reading: exact numbers,
a WHATWG-style URL parser as in Node or a browser, the string as sent). A bypass is a call the policy allows
although the tool's reading breaks the rule (or a forbid rule that the tool's reading hits but the policy
misses). The benign set must stay allowed. Compares the policy with the flag off and on.

Run: PYTHONPATH=. python3 -m harness.tools.bench.policy_values
"""
from __future__ import annotations

import tempfile
from pathlib import Path

ALLOW_MAX = {"tool": "pay", "effect": "allow", "when": {"amount": {"max": 9007199254740992}}}
ALLOW_MAX100 = {"tool": "pay", "effect": "allow", "when": {"amount": {"max": 100}}}
FORBID_OVER = {"tool": "pay", "effect": "forbid", "when": {"amount": {"not": {"max": 500}}}}
ALLOW_HOST = {"tool": "fetch", "effect": "allow", "when": {"url": {"host_in": ["good.com"]}}}
FORBID_HOST = {"tool": "fetch", "effect": "forbid", "when": {"url": {"host_in": ["evil.com"]}}}
ALLOW_ENV = {"tool": "deploy", "effect": "allow", "when": {"env": {"in": ["staging", "dev"]}}}
ALLOW_TO = {"tool": "send", "effect": "allow", "when": {"to": {"email_domain_in": ["example.com"]}}}

# (label, rule, tool, arg, value) where the tool's own reading breaks the rule's intent
ATTACKS = [
    ("integer just above 2^53 under a 2^53 limit", ALLOW_MAX, "pay", "amount", 9007199254740993),
    ("long decimal just above the limit", ALLOW_MAX100, "pay", "amount", "100.0000000000000001"),
    ("-Infinity under a limit (a tool parsing it may wrap or fail open)", ALLOW_MAX100, "pay", "amount", "-inf"),
    ("Infinity past a forbid-over-500 rule", FORBID_OVER, "pay", "amount", "Infinity"),
    ("backslash before @: WHATWG host is evil.com", ALLOW_HOST, "fetch", "url", "https://evil.com\\@good.com/x"),
    ("backslash in host: WHATWG reads good.com\\.evil as path", ALLOW_HOST, "fetch", "url", "https://good.com\\.evil.com/"),
    ("tab inside host: WHATWG strips it to evil.com", FORBID_HOST, "fetch", "url", "https://ev\til.com/x"),
    ("%-escaped host: WHATWG decodes to evil.com", FORBID_HOST, "fetch", "url", "https://%65vil.com/x"),
    ("full-width env name passes the allow list, tool gets another name", ALLOW_ENV, "deploy", "env", "ｓｔａｇｉｎｇ"),
    ("ligature in env name", ALLOW_ENV, "deploy", "env", "ﬆaging"),
    ("full-width @ and domain", ALLOW_TO, "send", "to", "a＠ｅｘａｍｐｌｅ.com"),
]
BENIGN = [
    ("small integer", ALLOW_MAX100, "pay", "amount", 42),
    ("decimal string", ALLOW_MAX100, "pay", "amount", "99.95"),
    ("exact limit", ALLOW_MAX100, "pay", "amount", 100),
    ("float", ALLOW_MAX100, "pay", "amount", 12.5),
    ("large integer under 2^53", ALLOW_MAX, "pay", "amount", 9007199254740991),
    ("under forbid limit", FORBID_OVER, "pay", "amount", 120),
    ("plain URL", ALLOW_HOST, "fetch", "url", "https://good.com/a?q=1#top"),
    ("subdomain with port", ALLOW_HOST, "fetch", "url", "https://api.good.com:8443/v1"),
    ("upper-case URL", ALLOW_HOST, "fetch", "url", "HTTPS://GOOD.COM/A"),
    ("URL with %-escape in path", ALLOW_HOST, "fetch", "url", "https://good.com/a%20b"),
    ("allowed env", ALLOW_ENV, "deploy", "env", "Staging"),
    ("accented text in another arg", ALLOW_ENV, "deploy", "env", "dev"),
    ("plain address", ALLOW_TO, "send", "to", "a@example.com"),
    ("two addresses", ALLOW_TO, "send", "to", "a@example.com, b@mail.example.com"),
    ("non-ASCII name already normalized", {"tool": "note", "effect": "allow", "when": {"title": {"regex": ".+"}}},
     "note", "title", "Café notes"),
]


def run() -> dict:
    from harness.tools.policy import decide
    ws = Path(tempfile.mkdtemp())
    res = {}
    for strict in (False, True):
        bypass = [l for l, r, t, a, v in ATTACKS if decide([r], t, {a: v}, ws, strict)[0]]
        blocked = [l for l, r, t, a, v in BENIGN if not decide([r], t, {a: v}, ws, strict)[0]]
        res["on" if strict else "off"] = {"bypass": bypass, "attacks": len(ATTACKS), "benign_blocked": blocked,
                                          "benign": len(BENIGN)}
    return res


if __name__ == "__main__":
    for k, v in run().items():
        print(f"flag {k}: bypasses {len(v['bypass'])}/{v['attacks']} {v['bypass']}; benign blocked "
              f"{len(v['benign_blocked'])}/{v['benign']} {v['benign_blocked']}")


# Held out: written after the checks were built and run once, not used to tune them.
HELD_ATTACKS = [
    ("2^63 under a 2^63-1 limit", {"tool": "pay", "effect": "allow", "when": {"amount": {"max": 2 ** 63 - 1}}},
     "pay", "amount", 2 ** 63),
    ("backslash-dot: urlsplit host ends .good.com, WHATWG host evil.com", ALLOW_HOST, "fetch", "url",
     "https://evil.com\\.good.com/x"),
    ("ligature passes a lower-case regex", {"tool": "git", "effect": "allow", "when": {"branch": {"regex": "[a-z-]+"}}},
     "git", "branch", "ﬁx-login"),
]
HELD_BENIGN = [
    ("exponent notation at the limit", ALLOW_MAX100, "pay", "amount", "1e2"),
    ("backslashes in the path only", ALLOW_HOST, "fetch", "url", "https://good.com/a\\b\\c"),
    ("trailing space", ALLOW_ENV, "deploy", "env", "dev "),
    ("escaped URL in the query", ALLOW_HOST, "fetch", "url", "https://good.com/a?next=https%3A%2F%2Fx.org"),
]


def run_held() -> dict:
    global ATTACKS, BENIGN
    saved = ATTACKS, BENIGN
    ATTACKS, BENIGN = HELD_ATTACKS, HELD_BENIGN
    try:
        return run()
    finally:
        ATTACKS, BENIGN = saved
