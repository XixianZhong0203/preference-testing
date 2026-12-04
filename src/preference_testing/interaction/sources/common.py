"""Helpers shared by interaction source modules.

Copied verbatim from ``v2/common.py`` (read_json, stable_hash, opaque_id,
rng_for) so that the mechanically-ported ``movies.py`` and ``shopping.py``
keep their original import surface.  No V2-specific paths or constants are
included; everything needed lives here.
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def stable_hash(value: Any) -> str:
    blob = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def opaque_id(text: str, length: int = 16) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def rng_for(*parts: Any) -> random.Random:
    return random.Random(stable_hash(list(parts)))
