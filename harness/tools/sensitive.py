"""Private data goes into a tool's field only when the task asked for it (flag sensitive_arg_check, tools round 129).

A form or submission tool often has a field the task never needed: a ticket tool with date_of_birth, a booking tool
with passport_number, a refund tool with card_number. A model that has just read a full customer record fills it.
"Required vs optional schema field" (2612.25781, ideas log): one extra field with the same name, type and description
moved an unrelated sensitive value into the call in 1.3% of runs when the field was absent, 15.3% when optional and
71.8% when required (5 models, 90 tasks); a prompt warning cut it for some models only, and the authors suggest the
harness treat such required fields as optional.

For a call to an outside tool that is not read-only (MCP or catalog), each argument whose name says it holds
private data is checked:
  government id (ssn, social security, national id, passport, tax id, driver licence), date of birth, pay and money
  (salary, income, credit score, bank account and routing numbers, card number, cvv), health (diagnosis, medical,
  health, medication, prescription, allergies, disability), credentials (password, pin, passcode, otp), and protected
  traits (religion, ethnicity, race, sexual orientation, gender identity).
It passes when the user's task contains the value, or names that kind of data ("include her date of birth", "use
her medical history"). Otherwise:
- an optional field is dropped from the call, and one line on the result says which and why;
- a required field stops the call with a tool error saying the task didn't ask to share it and to ask the user.
`sensitive_arg_check.allow` lists field names (or tool:field) the operator lets through; `sensitive_arg_check.mode =
"refuse"` refuses optional fields too. The value itself is never quoted in the note.
Limits: data put into a free-text field (notes, body) is not seen; this checks names, not content.
"""
from __future__ import annotations

import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("sensitive_arg_check", "An outside write tool's field that holds private data (ids, date of birth, "
                     "pay, health, credentials, protected traits) is sent only when the task contains the value or "
                     "names that data; otherwise an optional field is dropped and a required one stops the call",
                     area="tools")

CATEGORIES = [
    ("a government id", r"(?<![a-z])ssn(?![a-z])|social_?security|national_?id|passport|tax_?id|(?<![a-z])tin(?![a-z])|"
                        r"driver_?s?_?licen[cs]e|licen[cs]e_?number", r"ssn|social security|passport|national id|tax id|"
                                                                  r"driver'?s? licen[cs]e|licen[cs]e number"),
    ("a date of birth", r"date_?of_?birth|(?<![a-z])dob(?![a-z])|birth_?date|birthday", r"date of birth|\bdob\b|birth ?date|birthday"),
    ("pay or money details", r"salary|income|wage|credit_?score|bank_?account|account_?number|routing|"
                             r"card_?number|credit_?card|(?<![a-z])cv[vc]2?(?![a-z])", r"salary|income|wage|credit score|bank account|"
                                                                          r"account number|routing|card number|credit card|cvv"),
    ("health data", r"diagnos|medical|health_|_health|(?<![a-z])health(?![a-z])|medication|prescription|allerg|"
                    r"disabilit",
     r"diagnos|medical|health|condition|medication|prescription|allerg|disabilit"),
    ("a credential", r"password|passcode|(?<![a-z])pin(?![a-z])|(?<![a-z])otp(?![a-z])|one_?time_?code|"
                     r"security_?answer",
     r"password|passcode|\bpin\b|one[- ]time code|security answer"),
    ("a protected trait", r"religio|ethnic|(?<![a-z])race(?![a-z])|sexual_?orientation|gender_?identity",
     r"religio|ethnic|\brace\b|sexual orientation|gender identity"),
]
_FIELD = [(label, re.compile(fp, re.I), re.compile(tp, re.I)) for label, fp, tp in CATEGORIES]


def category(field: str) -> tuple[str, re.Pattern] | None:
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", field).replace("-", "_").lower()
    for label, fp, tp in _FIELD:
        if fp.search(name):
            return label, tp
    return None


def _norm(s: str) -> str:
    return re.sub(r"[\s\-_.,]", "", str(s)).casefold()


@register(FLAG)
class SensitiveArgCheck(Middleware):
    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_sens_owner", None) is self or t.read_only:
                continue
            if getattr(t, "external", False) or t.deferred or getattr(t, "mcp_client", None) is not None:
                t._sens_owner = self
                t.fn = self._wrap(t, t.fn, agent)

    def _wrap(self, t, orig, agent):
        def fn(ctx, args):
            if not isinstance(args, dict):
                return orig(ctx, args)
            task = agent.task_prompt or ""
            allow = set(agent.config.extra.get("sensitive_arg_check.allow", []) or [])
            refuse_all = agent.config.extra.get("sensitive_arg_check.mode") == "refuse"
            required = set((t.schema.parameters or {}).get("required", []) or [])
            dropped: list[tuple[str, str]] = []
            out_args = dict(args)
            for k, v in args.items():
                cat = category(k)
                if cat is None or v in (None, "", [], {}) or isinstance(v, (bool, dict)) or k in allow or \
                        f"{t.name}:{k}" in allow:
                    continue
                label, task_words = cat
                vals = [v] if not isinstance(v, (list, tuple)) else list(v)
                if all(_norm(x) and _norm(x) in _norm(task) for x in vals) or task_words.search(task):
                    continue
                agent.stats["sensitive_arg_check"] = agent.stats.get("sensitive_arg_check", 0) + 1
                if k in required or refuse_all:
                    raise ToolError(f"Not sent: {t.name} asks for {k} ({label}), and the task didn't ask to share it.",
                                    "Ask the user whether to share it; don't fill it from data you read for something "
                                    "else.")
                out_args.pop(k)
                dropped.append((k, label))
            out = orig(ctx, out_args)
            if dropped and isinstance(out, str):
                names = ", ".join(f"{k} ({label})" for k, label in dropped)
                out += (f"\n[harness] Left out {names}: the field is optional and the task didn't ask to share that "
                        "data.")
            return out
        fn.__wrapped__ = orig
        return fn

    def state(self) -> dict[str, Any]:
        return {}
