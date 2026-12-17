"""bash_timeout_tiers: pick the bash default timeout from what the command runs.

When the model leaves `timeout` out, every command gets the same 60 s. A test suite or a build often needs
longer, and a kill at 60 s throws the run away (or, with bash_timeout_background, moves it to a job the model
then has to poll). Cline gives long-running commands a longer default and builds longer still; Freehand found a
fixed 30 s timeout caused hundreds of polls. This module sorts a command into one of three tiers by the programs
in its statements and pipes, and the bash tool uses that tier's default:

- test: a test runner (pytest, `python -m unittest`, `go test`, `npm test`, `make check` ...): 180 s
- build: an install, build or fetch (`pip install`, `npm ci`, `cargo build`, `make`, `docker build` ...): 300 s
- default: anything else, and any watch, serve or dev mode that would never exit on its own: 60 s

An explicit `timeout` from the model always wins. The tier values can be changed with the extras
bash_timeout_tiers.test, bash_timeout_tiers.build and bash_timeout_tiers.default (each capped at 300).
"""
from __future__ import annotations

import os
import shlex

from ..config import register_flag

TIERS = register_flag("bash_timeout_tiers", "When the model leaves out a bash timeout, use a longer default for test "
                      "runs (180 s) and installs or builds (300 s) than for other commands (60 s), so a slow suite is "
                      "not killed or moved to the background at 60 s; watch, serve and dev modes keep 60 s; an "
                      "explicit timeout always wins (Cline: tiered defaults; Freehand: a fixed 30 s caused 334 polls)",
                      area="tools")

DEFAULTS = {"test": 180, "build": 300, "default": 60}
MAX = 300

_TEST_PROGS = {"pytest", "py.test", "tox", "nox", "jest", "vitest", "mocha", "rspec", "ctest", "phpunit", "ava",
               "karma", "behave", "nosetests", "nose2", "trial", "unittest"}
_TEST_MODULES = {"pytest", "unittest", "nose", "nose2", "tox", "nox"}
# program -> subcommands that run tests
_TEST_SUBS = {"go": {"test"}, "cargo": {"test", "nextest"}, "npm": {"test", "t", "tst"}, "yarn": {"test"},
              "pnpm": {"test", "t"}, "bun": {"test"}, "dotnet": {"test"}, "mvn": {"test", "verify"},
              "gradle": {"test", "check"}, "gradlew": {"test", "check"}, "make": {"test", "check", "tests"},
              "swift": {"test"}, "mix": {"test"}, "deno": {"test"}, "bazel": {"test"}, "rake": {"test", "spec"},
              "playwright": {"test"}, "cypress": {"run"}, "flutter": {"test"}, "sbt": {"test"}}
_BUILD_PROGS = {"tsc", "webpack", "ninja", "cmake", "rustup", "msbuild", "esbuild", "rollup", "parcel"}
_BUILD_SUBS = {"pip": {"install", "download", "wheel"}, "pip3": {"install", "download", "wheel"},
               "uv": {"sync", "add", "lock", "install", "build", "venv"}, "poetry": {"install", "add", "lock", "build"},
               "pipenv": {"install", "sync", "lock"}, "conda": {"install", "create", "update", "env"},
               "mamba": {"install", "create", "update"}, "npm": {"install", "i", "ci", "add", "rebuild"},
               "yarn": {"install", "add", "build"}, "pnpm": {"install", "i", "add", "build"},
               "bun": {"install", "add", "build"}, "cargo": {"build", "install", "fetch", "check"},
               "go": {"build", "install", "get", "mod", "generate"}, "docker": {"build", "pull", "buildx"},
               "podman": {"build", "pull"}, "mvn": {"package", "install", "compile", "dependency:resolve"},
               "gradle": {"build", "assemble"}, "gradlew": {"build", "assemble"},
               "dotnet": {"build", "restore", "publish"}, "bundle": {"install"}, "gem": {"install"},
               "apt-get": {"install", "update"}, "apt": {"install", "update"}, "brew": {"install"},
               "apk": {"add"}, "swift": {"build"}, "bazel": {"build"}, "git": {"clone"},
               "vite": {"build"}, "next": {"build"}, "nuxt": {"build"}, "flutter": {"build", "pub"}}
_WRAPPERS = {"npx", "pnpx", "bunx"}  # npx X: X is the program
_RUNNERS = {"uv": "run", "poetry": "run", "pipenv": "run", "pdm": "run", "hatch": "run", "bundle": "exec",
            "conda": "run", "yarn": "run", "npm": "run", "pnpm": "run", "bun": "run"}
_NEVER_EXIT = {"start", "dev", "serve", "server", "watch", "runserver", "preview", "up"}
_WATCH_FLAGS = {"--watch", "--watchAll", "--watch-all", "-w", "--serve", "--hot", "--follow", "-f"}
_SKIP = {"sudo", "time", "nice", "env", "command", "exec", "nohup", "timeout", "stdbuf", "ionice"}


def _words(stage: str) -> list[str]:
    try:
        words = shlex.split(stage, comments=False)
    except ValueError:
        words = stage.split()
    while words and "=" in words[0] and not words[0].startswith(("=", "-")):  # VAR=x cmd
        words = words[1:]
    while words and os.path.basename(words[0]) in _SKIP:
        head = os.path.basename(words[0])
        words = words[1:]
        while words and words[0].startswith("-"):
            words = words[1:]
        if head == "timeout" and words:  # timeout 600 cmd: drop the duration, sort by cmd
            words = words[1:]
    return words


def _subcommand(words: list[str]) -> str:
    for w in words[1:]:
        if not w.startswith("-"):
            return w
    return ""


def _classify_words(words: list[str], depth: int = 0) -> str:
    if not words or depth > 3:
        return "default"
    prog = os.path.basename(words[0])
    if prog.startswith("python") or prog in ("pypy", "pypy3"):
        if "-m" in words:
            i = words.index("-m")
            mod = words[i + 1] if i + 1 < len(words) else ""
            if mod in _TEST_MODULES:
                return "test"
            if mod == "pip" and len(words) > i + 2 and words[i + 2] in _BUILD_SUBS["pip"]:
                return "build"
            if mod in ("build", "compileall"):
                return "build"
            return "default"
        script = _subcommand(words)
        if os.path.basename(script) == "manage.py":
            sub = _subcommand(words[words.index(script):])
            return "test" if sub == "test" else "default"
        if os.path.basename(script) in ("setup.py",):
            return "build"
        if os.path.basename(script).startswith(("test", "run_tests", "runtests")):
            return "test"
        return "default"
    if prog in _WRAPPERS:
        return _classify_words(words[1:], depth + 1)
    if prog in _RUNNERS:
        sub = _subcommand(words)
        if sub == _RUNNERS[prog]:
            rest = words[words.index(sub) + 1:]
            if prog in ("yarn", "npm", "pnpm", "bun") and rest:  # npm run test:unit / npm run build
                script = rest[0]
                name = script.split(":")[0]
                if name in _NEVER_EXIT:
                    return "default"
                if name in ("test", "tests", "check", "e2e", "spec"):
                    return "test"
                if name in ("build", "compile", "bundle"):
                    return "build"
                return "default"
            return _classify_words(rest, depth + 1)
    if any(w in _WATCH_FLAGS for w in words[1:]):
        return "default"
    sub = _subcommand(words)
    if sub in _NEVER_EXIT:
        return "default"
    if prog in _TEST_PROGS:
        return "test"
    if sub and sub in _TEST_SUBS.get(prog, ()):
        return "test"
    if prog in ("make", "gmake"):  # bare make or any other target builds
        return "build"
    if prog in _BUILD_PROGS:
        return "build"
    if sub and sub in _BUILD_SUBS.get(prog, ()):
        return "build"
    if prog.startswith(("test", "run_tests", "runtests")) or prog.endswith(("_test", "-test")):
        return "test"  # ./run_tests.sh, ./test.sh
    return "default"


def classify(cmd: str) -> str:
    """'test', 'build' or 'default' for a bash command: the longest tier among its statements and stages,
    unless a stage runs in the background (`server &` returns at once) or never exits on its own."""
    from .pipes import pipelines
    if cmd.rstrip().endswith("&") and not cmd.rstrip().endswith("&&"):
        return "default"
    rank = {"default": 0, "test": 1, "build": 2}
    best = "default"
    for statement in pipelines(cmd):
        for stage in statement:
            stage = stage.strip().lstrip("(").rstrip(")").strip()
            if stage.startswith("cd ") or not stage:
                continue
            tier = _classify_words(_words(stage))
            if rank[tier] > rank[best]:
                best = tier
    return best


def tier_values(cfg) -> dict[str, int]:
    out = {}
    for name, default in DEFAULTS.items():
        try:
            value = int(cfg.extra.get(f"bash_timeout_tiers.{name}", default))
        except (TypeError, ValueError):
            value = default
        out[name] = max(1, min(value, MAX))
    return out


def pick(cmd: str, args: dict, cfg) -> tuple[int, str]:
    """The timeout for this call and where it came from ('asked', or a tier name)."""
    if "timeout" in args and args["timeout"] is not None:
        try:
            return min(int(args["timeout"]), MAX), "asked"
        except (TypeError, ValueError):
            pass
    if not cfg.on(TIERS):
        return 60, "default"
    tier = classify(cmd)
    return tier_values(cfg)[tier], tier
