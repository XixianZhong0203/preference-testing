"""Thread-safe checkpoint cache for v2 model calls.

Cache keys include content hash, model identity, and protocol fingerprint so
stale or incompatible v1/v2 records cannot be reused. Records embed their key;
an embedded key that does not match the requested key is never reused. All
attempts (including failures) are written to the audit history before retry.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Callable

from .common import read_json, stable_hash, write_json


class CheckpointStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._in_flight: dict[str, threading.Lock] = {}

    def _path(self, key: str) -> Path:
        return self.root / f"{key}.json"

    def _history_paths(self, key: str) -> list[Path]:
        return sorted(self.root.glob(f"{key}.attempt-*.json"))

    def key(self, *, model_identity: dict[str, Any], protocol_fingerprint: str, request: dict[str, Any]) -> str:
        # Content/hash, protocol fingerprint, and model identity together protect
        # successful reuse across content, protocol and model changes.
        return stable_hash({
            "model_identity": model_identity,
            "protocol_fingerprint": protocol_fingerprint,
            "request": request,
        })

    def get(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            path = self._path(key)
            if not path.exists():
                return None
            try:
                existing = read_json(path)
            except Exception:
                return None
            if not isinstance(existing, dict) or existing.get("cache_key") != key:
                return None
            return existing

    def put(self, key: str, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            stored = dict(record)
            stored["cache_key"] = key
            attempt_paths = self._history_paths(key)
            # Persist every actual call. A retry appends a new record instead of
            # overwriting an earlier failure in the audit history.
            if stored.get("ok"):
                attempt_number = len(attempt_paths) + 1
                history_path = self.root / f"{key}.attempt-{attempt_number:04d}.json"
                write_json(history_path, stored)
                write_json(self._path(key), stored)
            else:
                attempt_number = len(attempt_paths) + 1
                write_json(self.root / f"{key}.attempt-{attempt_number:04d}.json", stored)
            return stored

    def run(self, key: str, fn: Callable[[], dict[str, Any]], *, reuse_ok: bool = True) -> dict[str, Any]:
        # Serialize identical requests only; unrelated keys remain concurrent.
        with self._lock:
            key_lock = self._in_flight.setdefault(key, threading.Lock())
        with key_lock:
            if reuse_ok:
                existing = self.get(key)
                if existing is not None and existing.get("ok"):
                    return existing
            record = fn()
            return self.put(key, record)
