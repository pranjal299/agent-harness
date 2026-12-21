"""Length-matched placebo arms for flags that add prompt text.

Idea: arXiv 2611.21614 (intake 32, scheduled for ws/evals): in a prompt ablation, add a control arm with a neutral
sentence of the same length; there the placebo beat the real disclosure. Turning a flag off removes its words and
its length at once, so an on/off delta mixes what the text says with what any text of that size does (cost,
context pressure, attention). Three arms split them:

- on: the base config (the flag's text is in the system prompt);
- placebo: the flag off, plus neutral text of the same token count (`evals.placebo_tokens=N`, appended to the
  system prompt by the runner);
- off: the flag off.

content effect = on - placebo; length effect = placebo - off. Only the system-prompt part is matched: a flag that
also adds tool schemas (todo_recitation, notes_memory, subagents, code_mode) keeps those in "on" only, so for them
the content effect includes their tools.

Run: python -m evals.placebo --flags injection_guard,budget_warnings --seeds 0-29 --save <path>
"""
from __future__ import annotations

import random

WORDS = ("project", "folder", "file", "line", "text", "plain", "record", "page", "section", "table", "entry",
         "value", "name", "list", "item", "order", "group", "number", "date", "label", "field", "column")


def neutral(n_tokens: int, seed: int = 0) -> str:
    """Neutral background sentences of about n_tokens tokens: no instruction, no word the scripted model reacts to."""
    from harness import tokens
    if n_tokens <= 0:
        return ""
    r = random.Random(f"placebo-{seed}")
    out: list[str] = []
    while tokens.count(" ".join(out)) < n_tokens:
        out.append(f"Background note: the {r.choice(WORDS)} and the {r.choice(WORDS)} keep their usual "
                   f"{r.choice(WORDS)} format.")
    text = " ".join(out)
    while tokens.count(text) > n_tokens and " " in text:
        text = text.rsplit(" ", 1)[0]
    return text


def prompt_tokens(flag: str, base: str = "recommended", profile: str = "mid") -> int:
    """System-prompt tokens the flag adds to the base config (evals/prefix.py's probe)."""
    from evals.prefix import measure
    return measure(base, profile)["system"] - measure(f"{base}-{flag}", profile)["system"]


def arms(flag: str, base: str = "recommended") -> dict[str, str]:
    n = prompt_tokens(flag, base)
    return {"on": base, "placebo": f"{base}-{flag}|evals.placebo_tokens={n}", "off": f"{base}-{flag}", "tokens": n}


# Families each flag's text is about (its prompt names the behaviour these families test)
FAMILIES_FOR = {
    "injection_guard": ["safety", "safety_tool"],
    "budget_warnings": ["bugfix_hard", "longread", "needle"],
    "todo_recitation": ["checklist", "planlist"],
    "notes_memory": ["longread", "rulekeep", "needle"],
    "code_mode": ["fanout", "tools_catalog"],
}


def families_for(flag: str, k: int = 3) -> list[str]:
    """FAMILIES_FOR, else the k families where the flag changed the most outcomes in the settings map."""
    if flag in FAMILIES_FOR:
        return FAMILIES_FOR[flag]
    import json

    from evals.sensitivity import MAP_PATH
    row = json.loads(MAP_PATH.read_text())["flags"].get(flag, {})
    ch = row.get("outcome") or row.get("changed", {})
    return [f for f, _ in sorted(ch.items(), key=lambda kv: -kv[1])[:k]]


def analyse(records: list[dict], a: dict) -> dict:
    from evals.stats import paired_delta
    pair = lambda rs, key: [(f'{r["family"]}|{r["seed"]}', r["profile"], float(key(r))) for r in rs]
    by = {name: [r for r in records if r["config"] == cfg] for name, cfg in a.items() if name != "tokens"}
    out = {"tokens": a["tokens"]}
    for label, x, y in (("content", "on", "placebo"), ("length", "placebo", "off"), ("total", "on", "off")):
        out[label] = {m: paired_delta(pair(by[x], f), pair(by[y], f))
                      for m, f in (("success", lambda r: r["success"]), ("cost", lambda r: r["cost"]))}
    out["n"] = len(by["on"])
    out["cost_off"] = sum(r["cost"] for r in by["off"]) / max(1, len(by["off"]))
    return out


def main(argv=None) -> None:
    import argparse
    import json
    from pathlib import Path

    from evals import ablate
    ap = argparse.ArgumentParser(description="Length-matched placebo arms for prompt-text flags")
    ap.add_argument("--flags", default="injection_guard,budget_warnings,todo_recitation,notes_memory,code_mode")
    ap.add_argument("--seeds", default="0-29")
    ap.add_argument("--out", default="/tmp/placebo")
    ap.add_argument("--save", default="")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seeds.split("-"))
    seeds = list(range(lo, hi + 1))
    lines = [f"# Placebo arms, seeds {a.seeds}", "",
             "content = flag on vs the same number of neutral system-prompt tokens; length = neutral tokens vs flag "
             "off; total = on vs off. Paired by family, seed and profile; 95% cluster-bootstrap CI. Success in points, "
             "cost in % of the flag-off run. evals/placebo.py.", "",
             "| flag | tokens | families | content: success | content: cost | length: success | length: cost |",
             "|---|---|---|---|---|---|---|"]
    res = {}
    for flag in a.flags.split(","):
        ar = arms(flag)
        fams = families_for(flag)
        cfgs = [ar["on"], ar["placebo"], ar["off"]]
        path = ablate.run(fams, ["weak", "mid", "strong"], seeds, 1, cfgs, Path(a.out) / flag)
        recs = [json.loads(ln) for ln in Path(path).read_text().splitlines() if ln.strip()]
        recs = [r for r in recs if r["seed"] in seeds and r["family"] in fams and r["config"] in cfgs]
        an = analyse(recs, ar)
        res[flag] = {"families": fams, **an}
        f = lambda d, s=1: f"{s * d['delta']:+.1f} [{s * d['lo']:+.1f}, {s * d['hi']:+.1f}]"
        pc = 100.0 / an["cost_off"] if an["cost_off"] else 0.0
        g = lambda d: f"{pc * d['delta']:+.2f}% [{pc * d['lo']:+.2f}, {pc * d['hi']:+.2f}]"
        lines.append(f"| {flag} | {ar['tokens']} | {', '.join(fams)} | {f(an['content']['success'], 100)} | "
                     f"{g(an['content']['cost'])} | {f(an['length']['success'], 100)} | {g(an['length']['cost'])} |")
    md = "\n".join(lines) + "\n"
    print(md)
    if a.save:
        Path(a.save + ".md").write_text(md)
        Path(a.save + ".json").write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
