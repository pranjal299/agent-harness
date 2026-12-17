"""Print the action trace of one episode (debugging aid): python -m evals.trace bugfix 0 full strong"""
from __future__ import annotations

import sys

from evals import runner
from harness.agent import Agent


def main(family: str, seed: int, cfgname: str, profile: str) -> None:
    from evals.suite import FAMILIES, config_by_name
    orig = Agent.run

    def run(self, prompt, resume=False):
        res = orig(self, prompt, resume)
        for m in res.messages:
            if m.role == "assistant":
                for c in m.tool_calls:
                    print(f"  > {c.name} {str(c.args or c.raw_args)[:150]}")
                if m.content:
                    print(f"  > TEXT {m.content[:150]}")
            elif m.role == "tool":
                print(f"    < {m.content[:200]!r}")
            elif m.role == "user":
                print(f"  U {m.content[:200]!r}")
        return res

    Agent.run = run
    r = runner.run_episode(FAMILIES[family], seed, config_by_name(cfgname), profile)
    print({k: v for k, v in r.items() if k != "stats"})


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4])
