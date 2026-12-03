"""Shared v2 helpers: IO, hashing, deterministic RNG, safe JSON."""
from __future__ import annotations

import hashlib
import json
import math
import random
import threading
from pathlib import Path
from typing import Any, Iterable

from ..common import ROOT

V2_RESULTS = ROOT / "results" / "v2"
V2_RUNS = ROOT / "runs" / "private" / "v2"
V2_DATA = ROOT / "data" / "private" / "v2"
V2_PUBLIC_TRACES = ROOT / "results" / "v2" / "traces"


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


_write_lock = threading.Lock()


def write_json(path: str | Path, value: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, ensure_ascii=True, sort_keys=True) + "\n"
    with _write_lock:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(path)


def stable_hash(value: Any) -> str:
    blob = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def opaque_id(text: str, length: int = 16) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def rng_for(*parts: Any) -> random.Random:
    return random.Random(stable_hash(list(parts)))


def mean(values: Iterable[float]) -> float | None:
    vals = list(values)
    return sum(vals) / len(vals) if vals else None


def is_finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def clamp_int(value: Any, lo: int, hi: int) -> int | None:
    if not isinstance(value, int) or isinstance(value, bool):
        return None
    if value < lo or value > hi:
        return None
    return value
