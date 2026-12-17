"""Tiny stdlib HTTP JSON client (no SDK dependency)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from ..types import ContextOverflowError, TransientModelError

TRANSIENT = {408, 409, 429, 500, 502, 503, 504, 529}


def post_json(url: str, payload: dict, headers: dict, timeout: float = 600) -> tuple[dict, float]:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"content-type": "application/json", **headers}, method="POST")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")[:2000]
        if e.code in TRANSIENT:
            raise TransientModelError(f"HTTP {e.code}: {text[:300]}")
        if e.code == 400 and ("too long" in text or "context" in text and "length" in text or "maximum context" in text):
            raise ContextOverflowError(text[:300])
        raise RuntimeError(f"HTTP {e.code}: {text}")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise TransientModelError(str(e))
    return body, time.monotonic() - t0
