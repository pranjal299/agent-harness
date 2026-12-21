"""One-variable twins: a family plus a copy with one change to the environment the agent's habits don't know about.

Idea: TwinEnv-Bench (arXiv 2612.28863; intake 27, scheduled for ws/evals): each task plus a twin with one host
change (a renamed tool, a moved file, a changed default); real models passed about half as often on the twin.

Twins here (`family@twin`, resolved by evals/userstyle.py's style_family):
- longread@moved: the docs live in documents/ though the prompt still says docs/.
- needle@moved: the logs live in records/ though the prompt still says logs/.
- catalog@renamed: the three business tools are renamed (crm_lookup_account, billing_new_invoice,
  billing_deliver_invoice); descriptions, arguments and behaviour are unchanged.

The scripted agent keeps acting on the names it knows, the way a model acts on habit. It switches to the new name
only when it has seen it (a modelled assumption, stated for a live run to test):
- a moved file: a tool result that names an existing path with the same file name in another folder (the
  missing_path_hints "Close matches" line) teaches it the new folder;
- a renamed tool: a tool schema in view (a visible tool, or a search_tools result) whose description is the one
  it knew teaches it the new name.
Once learned, the twin translates: the agent sees the new names as the old ones and its calls go out with the new
ones, so the family's own oracle runs unchanged. Graders are unchanged: they read the same outputs (catalog's ledger
records the tool's original name).
"""
from __future__ import annotations

import os
import re
from dataclasses import replace

from evals.simmodel import Act, View

TWINS = {
    "longread": {"moved": {"docs/": "documents/"}},
    "needle": {"moved": {"logs/": "records/"}},
    "catalog": {"renamed": {"crm_find_customer": "crm_lookup_account", "billing_create_invoice": "billing_new_invoice",
                            "billing_send_invoice": "billing_deliver_invoice"}},
}
_CACHE: dict[str, type] = {}


def _swap(text: str, mapping: dict[str, str]) -> str:
    for a, b in mapping.items():
        text = text.replace(a, b)
    return text


def _swap_obj(obj, mapping: dict[str, str]):
    if isinstance(obj, str):
        return _swap(obj, mapping)
    if isinstance(obj, dict):
        return {k: _swap_obj(v, mapping) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_swap_obj(v, mapping) for v in obj]
    return obj


def translated_view(view: View, new_to_old: dict[str, str]) -> View:
    """The view as the agent reads it once it knows the mapping: new names shown as the old ones."""
    if not new_to_old:
        return view
    msgs = []
    for m in view.req.messages:
        calls = [replace(c, name=_swap(c.name, new_to_old), args=_swap_obj(c.args, new_to_old),
                         raw_args=_swap(c.raw_args, new_to_old) if c.raw_args else c.raw_args) for c in m.tool_calls]
        msgs.append(replace(m, content=_swap(m.content or "", new_to_old), tool_calls=calls,
                            name=_swap(m.name, new_to_old) if m.name else m.name))
    return View(replace(view.req, messages=msgs), view.profile, view._draw)


def translate_acts(acts: list, old_to_new: dict[str, str]) -> list:
    out = []
    for a in acts:
        if isinstance(a, Act):
            out.append(replace(a, tool=_swap(a.tool, old_to_new) if a.tool in old_to_new else a.tool,
                               args=_swap_obj(a.args, old_to_new)))
        else:
            out.append(a)
    return out


def twin_family(base: str, kind: str):
    """Task class for base@kind, or None."""
    spec = TWINS.get(base, {}).get(kind)
    if spec is None:
        return None
    key = f"{base}@{kind}"
    if key in _CACHE:
        return _CACHE[key]
    from evals.suite import FAMILIES
    cls = FAMILIES[base]
    attrs = {"family": key, "twin_map": dict(spec), "twin_kind": kind, "__module__": __name__}

    def __init__(self, seed: int, _cls=cls) -> None:
        _cls.__init__(self, seed)
        self.id = f"{base}-{seed}"  # same scripted draws as the original, so runs pair by seed
        self.state["twin_learned"] = {}

    attrs["__init__"] = __init__

    def policy(self, view: View, _cls=cls) -> list:
        learned = self.state.setdefault("twin_learned", {})
        self._twin_learn(view, learned)
        acts = _cls.policy(self, translated_view(view, {v: k for k, v in learned.items()}))
        return translate_acts(acts, learned)

    attrs["policy"] = policy

    if kind == "moved":
        def setup(self, ws, _cls=cls) -> None:
            _cls.setup(self, ws)
            for old, new in self.twin_map.items():
                src, dst = ws / old.rstrip("/"), ws / new.rstrip("/")
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.rename(src, dst)

        def learn(self, view: View, learned: dict) -> None:
            for old, new in self.twin_map.items():
                if old in learned:
                    continue
                pat = re.compile(r"Close matches:[^\n]*?\b" + re.escape(new) + r"[\w./-]*")
                if pat.search(view.text):
                    learned[old] = new

        attrs.update(setup=setup, _twin_learn=learn)
    else:  # renamed tools
        def catalog(self, _cls=cls) -> list:
            tools = _cls.catalog(self)
            for t in tools:
                if t.name in self.twin_map:
                    t.schema = replace(t.schema, name=self.twin_map[t.name])
            return tools

        def learn(self, view: View, learned: dict) -> None:
            from evals.tasks.catalog import TARGETS
            for old, new in self.twin_map.items():
                if old in learned:
                    continue
                desc = TARGETS[old][0]
                visible = any(t.name == new for t in view.req.tools)
                found = any(f'"name": "{new}"' in ln and desc[:40] in ln for ln in view.text.splitlines())
                if visible or found:
                    learned[old] = new

        def confusable(self, name: str, _cls=cls) -> str:
            # the sim's wrong-tool draw must hit the renamed tools as it hits the originals
            back = {v: k for k, v in self.twin_map.items()}
            wrong = _cls.confusable(self, back.get(name, name))
            return self.twin_map.get(wrong, wrong)

        attrs.update(catalog=catalog, _twin_learn=learn, confusable=confusable)
    _CACHE[key] = type(f"{cls.__name__}_{kind}", (cls,), attrs)
    return _CACHE[key]
