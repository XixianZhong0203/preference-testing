"""Interaction package shared helpers.

Mirrors ``v2/common.py`` exactly (read_json, write_json_atomic, stable_hash,
file_sha256, opaque_id, rng) so ported source adapters keep byte-compatible
hashing and atomic JSON output. ROOT points at the repository root, one level
deeper than the top-level ``preference_testing.common`` module because this
package lives under ``src/preference_testing/``.
"""
from __future__ import annotations

import hashlib
import json
import random
import threading
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
_write_lock = threading.Lock()


def read_json(path):
    with open(path, "rb") as fh:
        return json.load(fh)


def write_json_atomic(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    text = json.dumps(obj, ensure_ascii=True, sort_keys=True, indent=2) + "\n"
    payload = text.encode("utf-8")
    with _write_lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "wb") as fh:
            fh.write(payload)
            fh.flush()
            try:
                import os as _os
                _os.fsync(fh.fileno())
            except OSError:
                pass
        tmp.replace(path)


def stable_hash(obj):
    return hashlib.sha256(
        json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def file_sha256(path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def opaque_id(*parts: Any) -> str:
    return hashlib.sha256(stable_hash(list(parts)).encode("utf-8")).hexdigest()[:16]


def rng(*parts: Any) -> random.Random:
    """Deterministic RNG seeded from the stable hash of the given parts."""
    return random.Random(stable_hash(list(parts)))
