"""Strict and tolerant readers for local source data.

Production v2 preparation uses the strict helpers.  Truncated or malformed
source files are reported as errors rather than silently analyzed as if they
were complete.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import zlib
from pathlib import Path
from typing import Any, Iterator


class SourceValidationError(RuntimeError):
    """Raised when a production source file is missing, corrupt, truncated, or mismatched."""


def gzip_integrity(path: str | Path) -> tuple[bool, str | None]:
    """Read the whole gzip stream and report whether it is complete."""
    try:
        with gzip.open(path, "rb") as handle:
            while handle.read(1024 * 1024):
                pass
        return True, None
    except (EOFError, OSError, gzip.BadGzipFile, zlib.error) as exc:  # BadGzipFile is an OSError subclass
        return False, f"{type(exc).__name__}: {exc}"


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_gzip_source(
    path: str | Path,
    *,
    expected_bytes: int | None = None,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    """Validate a complete gzip source and return a reproducible audit record."""
    p = Path(path)
    if not p.exists():
        raise SourceValidationError(f"Missing source file: {p}")
    actual_bytes = p.stat().st_size
    if expected_bytes is not None and actual_bytes != expected_bytes:
        raise SourceValidationError(
            f"Source byte count mismatch for {p.name}: expected {expected_bytes}, got {actual_bytes}"
        )
    actual_sha = file_sha256(p)
    if expected_sha256 is not None and actual_sha.lower() != expected_sha256.lower():
        raise SourceValidationError(
            f"Source SHA256 mismatch for {p.name}: expected {expected_sha256}, got {actual_sha}"
        )
    ok, error = gzip_integrity(p)
    if not ok:
        raise SourceValidationError(f"Gzip integrity check failed for {p.name}: {error}")
    return {
        "path": str(p),
        "bytes": actual_bytes,
        "sha256": actual_sha,
        "gzip_complete": True,
    }


def iter_jsonl_gzip_strict(path: str | Path) -> Iterator[dict[str, Any]]:
    """Iterate JSONL gzip, raising on truncation or malformed records."""
    p = Path(path)
    try:
        with gzip.open(p, "rt", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    value = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise SourceValidationError(
                        f"Malformed JSON in {p.name} at line {line_number}: {exc}"
                    ) from exc
                if not isinstance(value, dict):
                    raise SourceValidationError(
                        f"Expected JSON object in {p.name} at line {line_number}"
                    )
                yield value
    except UnicodeDecodeError as exc:
        raise SourceValidationError(f"Invalid UTF-8 in gzip source {p.name}: {exc}") from exc
    except (EOFError, OSError, gzip.BadGzipFile, zlib.error) as exc:
        raise SourceValidationError(f"Truncated or unreadable gzip source {p.name}: {exc}") from exc


def iter_jsonl_gzip(path: str | Path, *, tolerate_truncation: bool = True) -> Iterator[dict[str, Any]]:
    """Legacy tolerant reader retained for archived v1 compatibility only.

    V2 production preparation must use :func:`iter_jsonl_gzip_strict`.
    """
    path = Path(path)
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        try:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    if tolerate_truncation:
                        return
                    raise
        except (EOFError, OSError, zlib.error):
            if tolerate_truncation:
                return
            raise
