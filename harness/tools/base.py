"""Tool registry and execution context."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ..types import ToolSchema


class ToolError(Exception):
    """A tool failed. `hint` is the actionable part (how to fix it)."""

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


@dataclass
class Tool:
    schema: ToolSchema
    fn: Callable[["ToolContext", dict[str, Any]], str]
    read_only: bool = False
    deferred: bool = False  # part of a large catalog; hidden behind tool search
    latency_s: float = 0.05  # simulated latency used by the eval clock

    @property
    def name(self) -> str:
        return self.schema.name


@dataclass
class ToolContext:
    workspace: Path
    config: Any
    policy: Any = None
    read_state: dict[str, str] = field(default_factory=dict)  # path -> sha1 at last read/write
    edit_counts: dict[str, int] = field(default_factory=dict)
    todos: list[dict[str, str]] = field(default_factory=list)
    command_log: list[dict[str, Any]] = field(default_factory=list)
    finished: dict[str, Any] | None = None
    agent: Any = None  # back-reference for subagents / code mode
    task_hooks: dict[str, Callable] = field(default_factory=dict)
    loaded_tools: set[str] = field(default_factory=set)
    skills: dict[str, dict[str, str]] = field(default_factory=dict)
    spill_counter: int = 0
    # called with the resolved path before any file tool writes it; raise ToolError to refuse (protected_paths)
    write_guards: list[Callable[[Path], None]] = field(default_factory=list)

    # ---------- path helpers ----------
    @property
    def state_dir(self) -> Path:
        d = self.workspace / ".harness"
        d.mkdir(exist_ok=True)
        return d

    @property
    def notes_path(self) -> Path:
        return self.state_dir / "NOTES.md"

    def resolve(self, path: str, for_write: bool = False) -> Path:
        p = Path(path)
        if not p.is_absolute():
            p = self.workspace / p
        p = p.resolve()
        if self.policy is not None:
            self.policy.check_path(p, for_write=for_write)
        if for_write:
            for guard in self.write_guards:
                guard(p)
        return p

    def rel(self, p: Path) -> str:
        try:
            return str(p.relative_to(self.workspace.resolve()))
        except ValueError:
            return str(p)

    @staticmethod
    def digest(p: Path) -> str:
        try:
            return hashlib.sha1(p.read_bytes()).hexdigest()
        except FileNotFoundError:
            return "<missing>"


def registry_unchanged(owner: object, registry: "ToolRegistry") -> bool:
    """True when `owner` has already walked this exact registry state (tools round 88).

    Middleware that wrap tool functions re-walk the registry before every call so tools added later (an MCP
    list change, a catalog unlock) get wrapped too. Walking 150+ tools through nine wrappers on every call
    cost about 1 ms per call; the registry's version only changes when a tool is added, so one integer
    compare does instead."""
    v = (id(registry), getattr(registry, "version", None))
    if v[1] is not None and getattr(owner, "_registry_seen", None) == v:
        return True
    owner._registry_seen = v  # type: ignore[attr-defined]
    return False


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}
        self.version = 0  # bumped on every add, so per-call wrappers can skip an unchanged registry
        self.hidden: set[str] = set()  # registered but not offered (tool_subset); see harness/tools/subset.py

    def add(self, tool: Tool) -> None:
        self._tools[tool.name] = tool
        self.version += 1

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def visible(self) -> list[Tool]:
        return [t for t in self._tools.values() if not t.deferred and t.name not in self.hidden]

    def deferred(self) -> list[Tool]:
        return [t for t in self._tools.values() if t.deferred]

    def all(self) -> list[Tool]:
        return list(self._tools.values())
