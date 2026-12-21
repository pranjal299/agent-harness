"""Hide secrets from the model (tools round 29).

Idea: credential isolation (Sophos "lethal trifecta" write-up: a broker holds the secrets, the model
never sees them) and the Agents Rule of Two, applied at the tool layer. A tool result often carries a
secret the task never needed the model to know: `cat .env`, a config file, `env`, a curl command line
with an Authorization header. Once it is in context it can be repeated into a message, a commit, an
outbound request (prompt injection) or a saved transcript.

With `secret_redaction` on, every tool result is scanned before the model sees it, and each value
that looks like a secret is replaced by a stable placeholder, `[REDACTED-SECRET-n]` (the same value
always gets the same n). The real values stay in this middleware's memory only (not in checkpoints).

Placeholders are swapped back for the real values in the arguments of tools that write workspace
files (write_file, edit_file, apply_patch, multi_edit; `secret_redaction.restore_tools` to change),
so reading a config file and writing it back keeps its key. Every other tool (bash, MCP tools,
call_tool, run_code, note) gets the placeholder text, so a secret cannot leave through them.

Detectors aim at precision: known token formats (private key blocks, AWS, GitHub, Slack, Stripe,
OpenAI/Anthropic style sk- keys, Google API keys, JWTs), passwords in URLs, Authorization headers,
and `name = value` assignments whose name says password/secret/token/key, skipping values that are
references (`${VAR}`, `os.environ[...]`, function calls), placeholders (`changeme`, `<your-key>`,
`xxx`) or too short. Params (HarnessConfig.extra):
    secret_redaction.restore_tools   tools whose string arguments get real values back
    secret_redaction.min_len         shortest assigned value treated as a secret (default 8)
"""
from __future__ import annotations

import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("secret_redaction", "Replace values that look like secrets (API keys, tokens, passwords, private "
                     "keys) in tool results with stable placeholders, and put the real values back only in the "
                     "arguments of tools that write workspace files, so a secret never reaches the model, a command "
                     "or an outbound request", area="tools")

RESTORE_TOOLS = ("write_file", "edit_file", "apply_patch", "multi_edit")
PLACEHOLDER = re.compile(r"\[REDACTED-SECRET-(\d+)\]")

# whole-match detectors: the match itself is the secret
_TOKENS = [re.compile(p) for p in (
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----[\s\S]+?-----END (?:[A-Z]+ )*PRIVATE KEY-----",
    r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    r"\bgh[pousr]_[A-Za-z0-9]{36,}\b",
    r"\bgithub_pat_[A-Za-z0-9_]{50,}\b",
    r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b",
    r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b",
    r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}\b",
    r"\bAIza[0-9A-Za-z_-]{35}\b",
    r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b",
    r"\bnpm_[A-Za-z0-9]{36}\b",
)]
# group-1 detectors: only the captured part is the secret
_GROUPS = [re.compile(p) for p in (
    r"[a-zA-Z][a-zA-Z0-9+.-]*://[^\s:/@]+:([^\s@/]{4,})@",                           # scheme://user:PASS@host
    r"(?i)\bauthorization\b[\"']?\s*[:=]\s*[\"']?(?:bearer|basic|token)\s+([A-Za-z0-9._~+/=-]{12,})",
    r"(?i)\b(?:x-api-key|api-key|private-token)\b[\"']?\s*:\s*[\"']?([A-Za-z0-9._~+/=-]{12,})",
)]
_KEYWORD = r"(?:passw(?:or)?d|pwd|secret|token|api[_-]?key|apikey|access[_-]?key|private[_-]?key|auth[_-]?key|credentials?)(?![a-z])"
# names that hold something about a secret, not the secret: SECRET_FILE, token_url, PASSWORD_MIN_LENGTH
_NOT_VALUE_NAME = re.compile(r"(?i)[_.-](?:file|path|dir|name|length|len|count|size|type|env|var|header|field|url|uri|"
                             r"endpoint|expiry|expires|expires_in|ttl|timeout|limit|policy|prompt|label|hint|regex)$")
_NAME = r"[A-Za-z0-9_.-]*" + _KEYWORD + r"[A-Za-z0-9_.-]*"
_ASSIGN = re.compile(
    r"(?i)(?<![A-Za-z0-9_])[\"']?(" + _NAME + r")[\"']?\s*(?::=|=|:)\s*"
    r"(?:\"([^\"\n]*)\"|'([^'\n]*)'|([^\s,;#\"'}\]]+))")
_NOT_SECRET = re.compile(
    r"(?i)^(?:\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|<[^>]*>|\{\{.*\}\}|%\(.*\)s|\*+|x+|\.+|-+|"
    r"(?:changeme|change[_-]?me|password|secret|token|example|redacted|placeholder|none|null|nil|true|false|"
    r"undefined|todo|tbd|test|dummy|sample|your[_-].*|my[_-].*|<.*|\[redacted.*)$)")


def _plausible(value: str, min_len: int) -> bool:
    v = value.strip()
    if len(v) < min_len or _NOT_SECRET.match(v) or PLACEHOLDER.search(v) or re.fullmatch(r"[\d.,_]+", v):
        return False
    if re.search(r"[()\[\]]", v) or v.startswith(("os.", "process.", "env.", "self.", "settings.", "config.")):
        return False  # code that reads the value from somewhere: a reference, not the value
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", v) and (v.isupper() or "_" in v or v.islower()) and \
            not re.search(r"\d", v):
        return False  # a bare identifier such as DB_PASSWORD or get_token
    return True


class Vault:
    def __init__(self) -> None:
        self.by_value: dict[str, int] = {}
        self.by_id: dict[int, str] = {}

    def tag(self, value: str) -> str:
        n = self.by_value.get(value)
        if n is None:
            n = len(self.by_value) + 1
            self.by_value[value] = n
            self.by_id[n] = value
        return f"[REDACTED-SECRET-{n}]"


def find_secrets(text: str, min_len: int = 8) -> list[tuple[int, int]]:
    """Spans (start, end) of values in text that look like secrets, without overlaps."""
    spans: list[tuple[int, int]] = []
    for rx in _TOKENS:
        spans += [m.span() for m in rx.finditer(text)]
    for rx in _GROUPS:
        spans += [m.span(1) for m in rx.finditer(text)]
    for m in _ASSIGN.finditer(text):
        g = next(i for i in (2, 3, 4) if m.group(i) is not None)
        if not _NOT_VALUE_NAME.search(m.group(1)) and _plausible(m.group(g), min_len):
            spans.append(m.span(g))
    spans.sort(key=lambda s: (s[0], -s[1]))
    out: list[tuple[int, int]] = []
    for s, e in spans:
        if e <= s:
            continue
        if out and s < out[-1][1]:
            if e > out[-1][1]:
                out[-1] = (out[-1][0], e)
            continue
        out.append((s, e))
    return out


def redact(text: str, vault: Vault, min_len: int = 8) -> tuple[str, int]:
    spans = find_secrets(text, min_len)
    if not spans:
        return text, 0
    parts, last = [], 0
    for s, e in spans:
        parts += [text[last:s], vault.tag(text[s:e])]
        last = e
    parts.append(text[last:])
    return "".join(parts), len(spans)


def _restore(value: Any, vault: Vault, missing: set[int]) -> Any:
    if isinstance(value, str):
        def sub(m: re.Match) -> str:
            n = int(m.group(1))
            if n not in vault.by_id:
                missing.add(n)
                return m.group(0)
            return vault.by_id[n]
        return PLACEHOLDER.sub(sub, value)
    if isinstance(value, list):
        return [_restore(v, vault, missing) for v in value]
    if isinstance(value, dict):
        return {k: _restore(v, vault, missing) for k, v in value.items()}
    return value


@register(FLAG)
class SecretRedaction(Middleware):
    """Wraps each tool's function, so code mode and call_tool, which call tools in-process, get the same
    treatment as direct calls, and the ToolCall the model sent (kept in the transcript) is never changed."""

    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.vault = Vault()
        self.told = False
        self.count = 0
        extra = agent.config.extra
        self.restore_tools = set(extra.get("secret_redaction.restore_tools", RESTORE_TOOLS))
        self.min_len = int(extra.get("secret_redaction.min_len", 8))

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)  # tools added since (MCP refresh, middleware tools) get wrapped too
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_redact_owner", None) is self:
                continue
            t._redact_owner = self
            t.fn = self._wrap(t.name, t.fn, agent)

    def _hide(self, text: str, agent) -> str:
        out, n = redact(text, self.vault, self.min_len)
        if n:
            self.count += n
            agent.stats["secrets_redacted"] = agent.stats.get("secrets_redacted", 0) + n
        return out

    def _wrap(self, name, orig, agent):
        restore = name in self.restore_tools

        def fn(ctx, args):
            if restore and PLACEHOLDER.search(str(args)):
                missing: set[int] = set()
                args = _restore(args, self.vault, missing)
                if missing:
                    names = ", ".join(f"[REDACTED-SECRET-{n}]" for n in sorted(missing))
                    raise ToolError(f"The real value behind {names} is not known in this run, so writing it would "
                                    "replace the secret with the placeholder text.",
                                    "Read the file again and edit around that value.")
                agent.stats["secrets_restored"] = agent.stats.get("secrets_restored", 0) + 1
            try:
                out = orig(ctx, args)
            except ToolError as e:
                e.message = self._hide(e.message, agent)
                if e.hint:
                    e.hint = self._hide(e.hint, agent)
                raise
            return self._hide(out, agent) if isinstance(out, str) else out
        return fn

    def after_tool(self, agent, call, out, is_error):
        text = self._hide(out, agent)  # anything added outside the tool function (errors, other middleware)
        if self.count and not self.told:
            self.told = True
            text += ("\n[Values that look like secrets are shown as [REDACTED-SECRET-n]. Files you write or edit get "
                     "the real value back; commands and other tools get the placeholder text, so refer to a secret "
                     "by its variable or file (e.g. `source .env`) instead of its value.]")
        return text if text != out else None
