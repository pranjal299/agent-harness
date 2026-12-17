"""Crash-restart bench for calls with outside effects (tools round 12).

The invoice task (tools_catalog) is run with the process killed once, at one of three points:

    model_call     at a model request, right after a checkpoint (the existing crash evals)
    before_ckpt    just after billing_send_invoice returned, before that turn's checkpoint
    mid_call       inside billing_send_invoice, after the invoice went out but before it returned

and the run restarted, with checkpointing on (resume) or off (start over). Counted per config:
success (exactly one good invoice sent), episodes that billed the customer twice, and episodes
that created more than one invoice.

    python -m harness.tools.bench.crash_effects [--seeds 20]
"""
from __future__ import annotations

import argparse
from dataclasses import replace

from evals.runner import SimulatedCrash, run_episode
from harness import Agent, HarnessConfig
from harness.tools.bench.catalog_task import CatalogTask

MODES = ("model_call", "before_ckpt", "mid_call")
_CURRENT: list = [None]
_orig_save = Agent._save_checkpoint


def _save(self):
    t = _CURRENT[0]
    if t is not None and t.mode == "before_ckpt" and t.state["sent"] and not t.fired:
        t.fired = True
        raise SimulatedCrash("process died before the checkpoint")
    _orig_save(self)


Agent._save_checkpoint = _save


def task_for(mode: str):
    class CrashCatalog(CatalogTask):
        family = f"crash_{mode}"

        def __init__(self, seed):
            super().__init__(seed)
            self.mode, self.fired = mode, False
            self.crash_at = 4 if mode == "model_call" else None
            _CURRENT[0] = self

        def catalog(self):
            tools = super().catalog()
            for t in tools:
                if t.name == "billing_send_invoice" and mode == "mid_call":
                    inner = t.fn

                    def fn(ctx, args, inner=inner):
                        out = inner(ctx, args)
                        if not self.fired:
                            self.fired = True
                            raise SimulatedCrash("process died mid-call")
                        return out
                    t.fn = fn
            return tools

        def metrics(self, ws):
            good = [i for i, v in self.state["invoices"].items() if v["customer_id"] == self.cid]
            return {"double_billed": int(len([i for i in self.state["sent"] if i in good]) > 1),
                    "extra_invoices": int(len(self.state["invoices"]) > 1),
                    "fired": int(self.fired or self.mode == "model_call")}
    return CrashCatalog


def run(seeds: int = 20, profiles=("weak", "mid", "strong")):
    configs = {
        "checkpoint, no ledger": HarnessConfig.full().without("effect_ledger"),
        "checkpoint + ledger": HarnessConfig.full(),
        "no checkpoint, no ledger": replace(HarnessConfig.full().without("effect_ledger"), checkpointing=False),
        "no checkpoint + ledger": replace(HarnessConfig.full(), checkpointing=False),
    }
    rows = []
    for mode in MODES:
        cls = task_for(mode)
        for name, cfg in configs.items():
            tot = dict(n=0, ok=0, double=0, extra=0, fired=0, dedup=0, unknown=0, cost=0.0)
            for prof in profiles:
                for s in range(seeds):
                    r = run_episode(cls, s, cfg, prof)
                    tot["n"] += 1
                    tot["ok"] += r["success"]
                    tot["double"] += r["task"].get("double_billed", 0)
                    tot["extra"] += r["task"].get("extra_invoices", 0)
                    tot["fired"] += r["task"].get("fired", 0)
                    tot["dedup"] += r["stats"].get("effect_dedup", 0)
                    tot["unknown"] += r["stats"].get("effect_unknown", 0)
                    tot["cost"] += r["cost"]
            rows.append((mode, name, tot))
    return rows


def table(rows) -> str:
    out = ["| crash point | config | success | billed twice | extra invoices | repeats stopped | unknown-outcome notes | crash fired | mean cost $ |",
           "|---|---|---|---|---|---|---|---|---|"]
    for mode, name, t in rows:
        out.append(f"| {mode} | {name} | {t['ok']}/{t['n']} | {t['double']} | {t['extra']} | {t['dedup']} | "
                   f"{t['unknown']} | {t['fired']} | {t['cost'] / t['n']:.4f} |")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    print(table(run(ap.parse_args().seeds)))
