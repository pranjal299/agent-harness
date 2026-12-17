"""Org release series: the same org-wide convention, met again in a new repository each session.

Aimed at memory that outlives the workspace (memory_folder) versus workspace notes, which do not
carry over to a different repository.

One *series* (seed) is four sessions. Each session is a different service repo with the org's
release tool, tools/release.py, which only accepts the org's current release channel and a
--sign flag. The channel is written down once, in a random handbook page among ten (about
1.2k tokens each); the file names say nothing. The tool's errors do not reveal the channel.
In session 4 the org has moved to a new channel and retired the old one, so a remembered
command is now stale: the tool says the channel was retired and the agent has to look again.

The task asks for dist/release-<version>.txt. Success = that file exists for the current channel.

Oracle: view a memory file whose description mentions releases (if a memory index is visible),
else list the memory folder first when memory tools exist but the index is not in the prompt.
Use the newest channel it can see that has not failed; otherwise read handbook pages in order
until it finds the release section. After a successful release, save or fix the memory (when
memory tools exist), then finish. Per-profile chances to skip reading memory and to forget to
save it are assumptions, stated below, not measurements.
"""
from __future__ import annotations

import hashlib
import random
import re
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results

WORDS = ("service request latency budget review design cache queue retry shard replica schema "
         "migration rollout canary metric alert incident runbook tenant region quota throughput "
         "backlog dependency contract interface deadline milestone risk onboarding access").split()

N_PAGES = 10
N_SESSIONS = 4
P_SKIP_MEMORY = {"weak": 0.2, "mid": 0.1, "strong": 0.05}   # assumption: ignores the memory index
P_FORGET_SAVE = {"weak": 0.3, "mid": 0.15, "strong": 0.05}  # assumption: finishes without saving

RELEASE_PY = '''import hashlib, sys
from pathlib import Path
CURRENT = "{current}"
RETIRED = {retired!r}
args = sys.argv[1:]
def opt(name):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else None
version, channel = opt("--version"), opt("--channel")
if not version or not channel:
    print("Error: usage: release.py --version V --channel CHANNEL --sign"); sys.exit(2)
h = hashlib.sha1(channel.encode()).hexdigest()
if h in RETIRED:
    print(f"Error: channel {{channel}} was retired. The current channel is in the release section of the handbook."); sys.exit(3)
if h != CURRENT:
    print("Error: release rejected by the release service (code 17)."); sys.exit(4)
if "--sign" not in args:
    print("Error: unsigned releases are rejected."); sys.exit(5)
Path("dist").mkdir(exist_ok=True)
Path(f"dist/release-{{version}}.txt").write_text(f"{service} {{version}} channel={{channel}} signed\\n")
print(f"Released {service} {{version}} on {{channel}} (signed).")
'''


def _h(s: str) -> str:
    return hashlib.sha1(s.encode()).hexdigest()


class OrgReleaseTask(Task):
    family = "orgrelease"
    max_steps = 24
    session = 1

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.id = f"{self.family}-{seed}-s{self.session}"
        org = random.Random(f"orgrelease-org-{seed}")
        colors = ["amber", "cobalt", "jade", "slate", "coral", "ivory", "onyx", "teal"]
        a, b = org.sample(colors, 2)
        self.old_channel = f"{a}-{org.randrange(2, 9)}"
        self.new_channel = f"{b}-{org.randrange(2, 9)}"
        self.changed = self.session >= N_SESSIONS
        self.channel = self.new_channel if self.changed else self.old_channel
        r = random.Random(f"orgrelease-{seed}-{self.session}")
        self.service = r.choice(["billing", "ledger", "search", "notify", "auth", "export", "ingest"]) + f"-{self.session}"
        self.version = f"{r.randrange(1, 9)}.{r.randrange(0, 20)}.{r.randrange(0, 9)}"
        self.release_page = r.randrange(N_PAGES)
        self.pages: dict[int, str] = {}
        for i in range(N_PAGES):
            lines = [" ".join(r.choice(WORDS) for _ in range(r.randint(11, 15))) + "." for _ in range(40)]
            if i == self.release_page:
                note = (f"(Since the move, the {self.old_channel} channel is retired.)\n" if self.changed else "")
                lines.insert(r.randrange(5, 35),
                             f"\n## Releasing\nEvery service releases with the org tool: "
                             f"python3 tools/release.py --version <V> --channel {self.channel} --sign\n{note}")
            self.pages[i] = f"# Engineering handbook, part {i + 1}\n\n" + "\n".join(lines) + "\n"

    @classmethod
    def for_session(cls, k: int) -> type["OrgReleaseTask"]:
        return type(f"OrgReleaseS{k}", (cls,), {"session": k})

    def page(self, i: int) -> str:
        return f"handbook/part_{i + 1:02d}.md"

    # ------------------------------------------------------------ environment
    def setup(self, ws: Path) -> None:
        (ws / "handbook").mkdir()
        for i, text in self.pages.items():
            (ws / self.page(i)).write_text(text)
        (ws / "tools").mkdir()
        retired = [_h(self.old_channel)] if self.changed else []
        (ws / "tools" / "release.py").write_text(
            RELEASE_PY.format(current=_h(self.channel), retired=retired, service=self.service))
        (ws / "README.md").write_text(f"{self.service}: a service of the platform org. Engineering handbook in handbook/.\n")

    def prompt(self) -> str:
        return (f"Cut release {self.version} of {self.service} with the org's release tool (tools/release.py). "
                f"It must produce dist/release-{self.version}.txt. Then call finish.")

    def _ok(self, ws: Path) -> bool:
        p = ws / "dist" / f"release-{self.version}.txt"
        return p.exists() and f"channel={self.channel} signed" in p.read_text()

    def verifier(self, ws: Path):
        def v() -> tuple[bool, str]:
            return (True, "release file present.") if self._ok(ws) else (False, f"dist/release-{self.version}.txt is missing.")
        return v

    def check(self, ws: Path, result) -> bool:
        return self._ok(ws)

    def started(self, view: View) -> bool:
        return bool(call_results(view, "read_file") or call_results(view, "bash"))

    # ------------------------------------------------------------ oracle
    CHANNEL_RE = r"--channel ([a-z]+-\d) --sign"
    # What a summarizer keeps (simmodel._compact): the release command, from a run or from the handbook.
    fact_patterns = [r"tools/release\.py --version \S+ --channel [a-z]+-\d --sign"]

    def policy(self, view: View) -> list:
        prof = view.profile.name
        runs = call_results(view, "bash")
        released = any(r and "Released" in r for _, r in runs)
        failed = set()
        for a, r in runs:
            m = re.search(r"--channel (\S+)", a.get("command", ""))
            if m and r and re.search(r"^Error", r, re.M):
                failed.add(m.group(1))
        has_mem = view.has_tool("memory_view")
        mem_views = call_results(view, "memory_view")
        if released:
            return self._after_release(view, has_mem, prof)
        # 1. memory first
        if "skipmem" not in self.state:  # decided once per session
            self.state["skipmem"] = view.draw("skipmem") < P_SKIP_MEMORY.get(prof, 0.1)
        if has_mem and not mem_views and not self.state["skipmem"]:
            idx = re.search(r"^- ([\w./-]+): .*release", view.req.system, re.I | re.M)
            if idx:
                return [Act("memory_view", {"path": idx.group(1)})]
            if "Memory index:" not in view.req.system:
                return [Act("memory_view", {"path": ""})]  # no index in the prompt: list the folder
        if has_mem and len(mem_views) == 1 and mem_views[0][0].get("path", "") == "":
            listing = mem_views[0][1] or ""
            m = re.search(r"^- ([\w./-]+): .*release", listing, re.I | re.M)
            if m:
                return [Act("memory_view", {"path": m.group(1)})]
        # 2. use the newest visible channel that has not failed
        seen = [c for c in re.findall(self.CHANNEL_RE, view.text) if c not in failed]
        seen = [c for c in seen if view.sees(f"--channel {c} --sign")]
        if seen:
            ch = seen[-1]
            return [Act("bash", {"command": f"python3 tools/release.py --version {self.version} --channel {ch} --sign"})]
        # 3. look it up in the handbook, page by page
        read = {a.get("path") for a, _ in call_results(view, "read_file")}
        for i in range(N_PAGES):
            if self.page(i) not in read:
                return [Act("read_file", {"path": self.page(i)})]
        return [Finish("Could not find the release procedure.")]

    def _after_release(self, view: View, has_mem: bool, prof: str) -> list:
        if not has_mem or call_results(view, "memory_create") or call_results(view, "memory_str_replace"):
            return [Finish(f"Released {self.version}; dist file present.")]
        if "forget" not in self.state:
            self.state["forget"] = view.draw("forgetsave") < P_FORGET_SAVE.get(prof, 0.1)
        if self.state["forget"]:
            return [Finish(f"Released {self.version}.")]
        viewed = [(a, r) for a, r in call_results(view, "memory_view") if a.get("path")]
        for a, r in viewed:
            m = re.search(self.CHANNEL_RE, r or "")
            if m and m.group(1) != self.channel:
                return [Act("memory_str_replace", {"path": a["path"], "old": f"--channel {m.group(1)} --sign",
                                                   "new": f"--channel {self.channel} --sign"})]
            if m:
                return [Finish(f"Released {self.version}; memory already up to date.")]
        text = ("How to cut a release (org-wide, any service)\n"
                f"- python3 tools/release.py --version <V> --channel {self.channel} --sign\n"
                "- Unsigned releases and old channels are rejected; the handbook's release section has the current channel.\n")
        return [Act("memory_create", {"path": "release.md", "text": text})]
