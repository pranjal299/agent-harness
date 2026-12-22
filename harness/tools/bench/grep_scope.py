"""Bench for grep_scope (tools round 116): name the function or class around each grep hit.

A. Tag accuracy. Dev: the indentation rule against Python's own ast on this repo's .py files (how often the
   fallback used for other languages agrees where the truth is known). Held-out: hand-labelled files in seven
   other languages (JavaScript, TypeScript, Go, Rust, Java, Ruby, C#), each hit line carrying `audit(`, with the
   expected scope written down before the rule was run on them. Counted: right, wrong name, missing tag,
   tag on a top-level hit.
B. A callers task. A generated repo (Python and JavaScript, 40 files, functions 4 to 120 lines long) has 60 call
   sites of `charge_card`; the question is which functions call it. A simulated agent greps once, then for each
   hit either takes the tag or reads the 40 lines above the hit with read_file (and 40 more if the def is not in
   view) and takes the nearest enclosing def. Counted: calls, result tokens, wrong answers.
C. Size added: grep output tokens for 20 patterns over this repo's harness/ folder, flag on vs off.

    PYTHONPATH=. python3 -m harness.tools.bench.grep_scope
"""
from __future__ import annotations

import random
import re
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

# ----------------------------------------------------------------------------------------------- A: held-out files
HELD_OUT = {
    "store.js": ('''import { audit } from "./log";

audit("module load");

export class Store {
  constructor(db) {
    this.db = db;
    audit("store created");
  }

  async get(key) {
    audit("get " + key);
    return this.db[key];
  }
}

const handler = async (req, res) => {
  if (req.ok) {
    audit("handled");
  }
};

function paginate(
  items,
  size,
) {
  audit("page");
  return items.slice(0, size);
}
''', ["", "Store.constructor", "Store.get", "handler", "paginate"]),
    "client.ts": ('''export interface Options {
  retries: number;
}

export class Client<T> {
  private opts: Options;

  public async connect(url: string): Promise<void> {
    audit(url);
    for (let i = 0; i < this.opts.retries; i++) {
      audit("try " + i);
    }
  }

  static create(): Client<string> {
    audit("create");
    return new Client();
  }
}

export function helper(x: number): number {
  return audit(x);
}
''', ["Client.connect", "Client.connect", "Client.create", "helper"]),
    "server.go": ('''package server

func init() {
	audit("init")
}

func (s *Server) Start(ctx context.Context) error {
	go func() {
		audit("bg")
	}()
	if s.ready {
		audit("ready")
	}
	return nil
}

type Server struct {
	ready bool
}

var x = audit("pkg var")
''', ["init", "Start", "Start", ""]),
    "engine.rs": ('''use std::io;

pub struct Engine {
    id: u32,
}

impl Engine {
    pub fn new(id: u32) -> Self {
        audit("new");
        Engine { id }
    }

    pub async fn run(&self) -> io::Result<()> {
        match self.id {
            0 => audit("zero"),
            _ => audit("other"),
        }
        Ok(())
    }
}

fn main() {
    audit("main");
}
''', ["Engine.new", "Engine.run", "Engine.run", "main"]),
    "Billing.java": ('''package billing;

public class Billing {
    private final Repo repo;

    @Override
    public List<Invoice> load(int id) throws IOException {
        audit("load");
        return repo.find(id);
    }

    private static void sweep()
    {
        for (Invoice i : all()) {
            audit("sweep");
        }
    }

    static class Inner {
        void touch() {
            audit("touch");
        }
    }
}
''', ["Billing.load", "Billing.sweep", "Billing.Inner.touch"]),
    "cart.rb": ('''require "audit"

module Shop
  class Cart
    def initialize(items)
      @items = items
      audit("cart")
    end

    def total
      @items.each do |i|
        audit(i)
      end
    end

    endpoint = audit("class body")
  end
end
''', ["Shop.Cart.initialize", "Shop.Cart.total", "Shop.Cart"]),
    "Ledger.cs": ('''namespace Accounts
{
    public sealed class Ledger
    {
        public async Task<decimal> Balance(string id)
        {
            audit("balance");
            return await repo.Sum(id);
        }

        private void Reset() {
            if (dirty) {
                audit("reset");
            }
        }
    }
}
''', ["Accounts.Ledger.Balance", "Accounts.Ledger.Reset"]),
}


# Written after the first held-out set was used to fix the rule, and run once without further changes.
HELD_OUT_2 = {
    "Sync.kt": ("""package sync

class Syncer(private val repo: Repo) {
    fun pull(id: Int): List<Item> {
        audit("pull")
        return repo.all()
    }

    private suspend fun push() {
        items.forEach { audit(it) }
    }

    companion object {
        fun create(): Syncer {
            audit("create")
            return Syncer(Repo())
        }
    }
}
""", ["Syncer.pull", "Syncer.push", "Syncer.companion.create"]),
    "Orders.php": ("""<?php
namespace App;

class Orders
{
    public function list(int $page): array
    {
        audit("list");
        return [];
    }

    private static function purge()
    {
        foreach ($this->all() as $o) {
            audit($o);
        }
    }
}

function helper() {
    audit("helper");
}
""", ["App.Orders.list", "App.Orders.purge", "App.helper"]),
    "Feed.swift": ("""import Foundation

struct Feed {
    var items: [Item]

    func refresh() async throws {
        audit("refresh")
    }

    mutating func clear() {
        audit("clear")
    }
}

func topLevel() {
    audit("top")
}
""", ["Feed.refresh", "Feed.clear", "topLevel"]),
    "cache.cpp": ("""#include "cache.h"

void Cache::evict(int key) {
    audit("evict");
}

int Cache::size() const
{
    for (auto& e : entries) {
        audit("size");
    }
    return n;
}

static int helper(int x) {
    return audit(x);
}
""", ["Cache::evict", "Cache::size", "helper"]),
    "api.js": ("""const api = {
  list() {
    audit("list");
  },
  async remove(id) {
    audit("remove");
  },
};

module.exports = function build() {
  audit("build");
};
""", ["api.list", "api.remove", "build"]),
}


# Written after the rule was last changed and run once, with no change to the rule after it.
HELD_OUT_3 = {
    "Router.scala": ("""package web

object Router {
  def route(req: Request): Response = {
    audit("route")
    Response.ok
  }

  class Inner {
    def handle(x: Int): Unit = {
      audit("handle")
    }
  }
}
""", ["Router.route", "Router.Inner.handle"]),
    "queue.lua": ("""local Queue = {}

function Queue.push(self, item)
  audit("push")
  table.insert(self.items, item)
end

local function drain(q)
  for _, v in ipairs(q.items) do
    audit(v)
  end
end

audit("loaded")
""", ["Queue.push", "drain", ""]),
    "player.dart": ("""class Player {
  final String name;

  Player(this.name) {
    audit("new player");
  }

  Future<void> play(Track t) async {
    audit("play");
  }

  int get score {
    return audit("score");
  }
}
""", ["Player.Player", "Player.play", "Player.score"]),
    "worker.ex": ("""defmodule App.Worker do
  use GenServer

  def start_link(opts) do
    audit("start")
    GenServer.start_link(__MODULE__, opts)
  end

  defp tick(state) do
    Enum.each(state.jobs, fn j ->
      audit(j)
    end)
  end
end
""", ["App.Worker.start_link", "App.Worker.tick"]),
    "report.ts": ("""export class Report {
  private rows: Row[] = [];

  render = (): string => {
    audit("render");
    return "";
  };

  get total(): number {
    return audit("total");
  }

  protected async save(path: string): Promise<void> {
    await fs.write(path, this.render());
    audit("save");
  }
}

export default async function main(): Promise<void> {
  audit("main");
}
""", ["Report.render", "Report.total", "Report.save", "main"]),
    "pool.go": ("""package pool

type Pool struct{ n int }

func New(n int) *Pool {
	audit("new")
	return &Pool{n: n}
}

func (p *Pool) Run(jobs []Job) {
	for _, j := range jobs {
		go func(j Job) {
			audit("job")
		}(j)
	}
	defer audit("done")
}
""", ["New", "Run", "Run"]),
}


def _kind(got: str, want: str) -> str:
    if got == want:
        return "right"
    if not got:
        return "missing"
    if not want:
        return "extra"
    gp, wp = got.split("."), want.split(".")
    it = iter(wp)
    if gp[-1] == wp[-1] and all(x in it for x in gp):
        return "outer_missing"  # innermost name right, an outer name left off
    return "wrong"


def held_out(sets=None) -> dict:
    from ..grepscope import _indent_scopes
    res = {"right": 0, "outer_missing": 0, "wrong": 0, "missing": 0, "extra": 0, "n": 0, "bad": []}
    for name, (src, want) in (sets or HELD_OUT).items():
        sc = _indent_scopes(src)
        got = [sc[i] for i, ln in enumerate(src.split("\n"), 1) if "audit(" in ln and "import" not in ln
               and "require" not in ln]
        assert len(got) == len(want), (name, got, want)
        for g, w in zip(got, want):
            res["n"] += 1
            k = _kind(g, w)
            res[k] += 1
            if k != "right":
                res["bad"].append(f"{name}: {k}: {g or 'none'} for {w or 'top level'}")
    return res


def dev_agreement(root: Path) -> dict:
    """Indentation rule vs ast on Python code lines (blank and comment lines left out, since grep hits code)."""
    from ..grepscope import _indent_scopes, _python_scopes
    res = {"right": 0, "outer_missing": 0, "wrong": 0, "missing": 0, "extra": 0, "n": 0}
    for p in sorted(root.rglob("*.py")):
        if "__pycache__" in p.parts or p.name == "grep_scope.py":
            continue
        text = p.read_text(errors="replace")
        a = _python_scopes(text)
        if a is None:
            continue
        b = _indent_scopes(text)
        for i, ln in enumerate(text.split("\n"), 1):
            if not ln.strip() or ln.strip().startswith("#") or not (a[i] or b[i]):
                continue
            res["n"] += 1
            res[_kind(b[i], a[i])] += 1
    return res


# ----------------------------------------------------------------------------------------------- B: callers task
def make_repo(ws: Path, seed: int = 7) -> dict[tuple[str, int], str]:
    """40 files with 60 charge_card call sites; returns {(path, line): enclosing function}."""
    rng = random.Random(seed)
    truth: dict[tuple[str, int], str] = {}
    sites = 0
    for f in range(40):
        js = f % 3 == 2
        path = f"svc/mod_{f:02d}.{'js' if js else 'py'}"
        lines: list[str] = ["// module" if js else "# module", ""]
        if f % 5 == 0:
            cls = f"Handler{f}"
            lines.append(f"class {cls}{' {' if js else ':'}")
            ind = "  " if js else "    "
        else:
            cls, ind = "", ""
        for k in range(3):
            fname = f"step_{f}_{k}"
            length = rng.choice([4, 8, 15, 30, 60, 120])
            call_at = rng.randrange(1, length) if sites < 60 and rng.random() < 0.55 else -1
            lines.append(f"{ind}{'' if not js else ('' if cls else 'function ')}{'def ' if not js else ''}"
                         f"{fname}({'self' if cls and not js else ''}){' {' if js else ':'}")
            for j in range(length):
                body = ind + ("  " if js else "    ")
                if j == call_at:
                    lines.append(f"{body}charge_card(order_{j}){';' if js else ''}")
                    truth[(path, len(lines))] = f"{cls}.{fname}" if cls else fname
                    sites += 1
                else:
                    lines.append(f"{body}{'let' if js else ''} v{j} = compute({j}){';' if js else ''}")
            if js:
                lines.append(f"{ind}}}")
            lines.append("")
        if cls and js:
            lines.append("}")
        if f % 7 == 3 and sites < 60:
            lines.append(f"charge_card(boot){';' if js else ''}")
            truth[(path, len(lines))] = ""
            sites += 1
        (ws / path).parent.mkdir(parents=True, exist_ok=True)
        (ws / path).write_text("\n".join(lines) + "\n")
    return truth


_DEF = re.compile(r"^(\s*)(?:def|function|class)?\s*(\w+)\(.*[:{]\s*$|^(\s*)class\s+(\w+)")


def _enclosing_from_view(view_lines: list[tuple[int, str]], hit_line: int, hit_indent: int) -> tuple[bool, str]:
    """What a careful reader concludes from numbered lines above the hit: (found the def, scope)."""
    names: list[str] = []
    need = hit_indent
    for n, text in reversed(view_lines):
        if n >= hit_line or not text.strip():
            continue
        ind = len(text) - len(text.lstrip())
        m = _DEF.match(text)
        if ind < need and m:
            names.append(m.group(2) or m.group(4))
            need = ind
            if ind == 0:
                return True, ".".join(reversed(names))
        elif ind == 0:
            return True, ".".join(reversed(names))
    return False, ""


def callers_task(flag_on: bool) -> dict:
    from ... import Agent, HarnessConfig, tokens
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall
    ws = Path(tempfile.mkdtemp())
    try:
        truth = make_repo(ws)
        cfg = HarnessConfig.full() if flag_on else HarnessConfig.full().without("grep_scope")
        cfg = replace(cfg, extra={**cfg.extra})
        a = Agent(ScriptedModel([]), str(ws), cfg)
        for m in a.middleware:
            m.on_start(a)
        calls = toks = 0

        def run(name, args):
            nonlocal calls, toks
            _, out, _ = a._execute_call(ToolCall(f"c{calls}", name, args))
            calls += 1
            toks += tokens.count(str(out))
            return str(out)
        out = run("grep", {"pattern": r"charge_card\(", "path": "svc", "max_results": 200})
        wrong = 0
        answered = 0
        for ln in out.split("\n"):
            m = re.match(r"^(\S+?):(\d+): (.*?)(?:  \[in ([^\]]+)\])?$", ln)
            if not m:
                continue
            path, line, text, tag = m.group(1), int(m.group(2)), m.group(3), m.group(4)
            key = ("svc/" + path if not path.startswith("svc/") else path, line)
            if key not in truth:
                continue
            answered += 1
            if tag is not None:
                got = tag
            else:
                # no tag: a hit at column 0 is top level by sight; otherwise read upward
                raw = (ws / key[0]).read_text().split("\n")[line - 1]
                indent = len(raw) - len(raw.lstrip())
                got = ""
                if indent:
                    found, start = False, line
                    view: list[tuple[int, str]] = []
                    while not found and start > 1:
                        off = max(1, start - 40)
                        r = run("read_file", {"path": key[0], "offset": off, "limit": start - off})
                        for vl in r.split("\n"):
                            vm = re.match(r"^\s*(\d+)[\t|:→ ]\s?(.*)$", vl)
                            if vm:
                                view.append((int(vm.group(1)), vm.group(2)))
                        found, got = _enclosing_from_view(sorted(set(view)), line, indent)
                        start = off
            wrong += got != truth[key]
        return {"calls": calls, "tokens": toks, "wrong": wrong, "sites": len(truth), "answered": answered}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


# ----------------------------------------------------------------------------------------------- C: size added
PATTERNS = ["def _wrap", "registry_unchanged", "ToolError\\(", "agent.stats", "register_flag", "return None",
            "self.cache", "ctx.resolve", "raise ", "import re", "class .*Middleware", "on_start", "json.dumps",
            "tokens.count", "\\.extra\\.get", "isinstance\\(out, str\\)", "def fn", "TODO", "is_file\\(\\)",
            "lambda ctx"]


def size_added(root: Path) -> dict:
    from ... import Agent, HarnessConfig, tokens
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall
    res = {}
    for on in (False, True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("grep_scope")
        a = Agent(ScriptedModel([]), str(root), cfg)
        for m in a.middleware:
            m.on_start(a)
        t = 0
        for i, p in enumerate(PATTERNS):
            _, out, _ = a._execute_call(ToolCall(f"g{i}", "grep", {"pattern": p, "path": "harness"}))
            t += tokens.count(str(out))
        res["on" if on else "off"] = t
    return res


def main() -> None:
    repo = Path(__file__).resolve().parents[3]
    ho = held_out()
    def line(r):
        return (f"{r['right']}/{r['n']} right, {r['outer_missing']} innermost right with an outer name left off, "
                f"{r['wrong']} wrong, {r['missing']} no tag, {r['extra']} tag on a top-level line")
    print(f"A. held-out set 1, 7 languages (used to fix the rule): {line(ho)}")
    for b in ho["bad"]:
        print("   ", b)
    h2 = held_out(HELD_OUT_2)
    print(f"   held-out set 2, 5 more languages (also used to fix the rule): {line(h2)}")
    for b in h2["bad"]:
        print("   ", b)
    h3 = held_out(HELD_OUT_3)
    print(f"   held-out set 3, 6 more files (first run: 11/17 right, 2 tags named only the class; then used for two fixes): {line(h3)}")
    for b in h3["bad"]:
        print("   ", b)
    dv = dev_agreement(repo / "harness")
    print(f"   dev, indentation rule vs ast on this repo's Python code lines: {line(dv)}")
    off, on = callers_task(False), callers_task(True)
    print(f"B. callers task ({off['sites']} call sites): off {off['calls']} calls, {off['tokens']:,} tokens, "
          f"{off['wrong']} wrong; on {on['calls']} calls, {on['tokens']:,} tokens, {on['wrong']} wrong "
          f"(tokens {100 * (on['tokens'] - off['tokens']) / off['tokens']:+.0f}%)")
    sz = size_added(repo)
    print(f"C. 20 greps over harness/: {sz['off']:,} tokens off, {sz['on']:,} on "
          f"({100 * (sz['on'] - sz['off']) / sz['off']:+.1f}%)")


if __name__ == "__main__":
    main()
