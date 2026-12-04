"""Natural-hints study engine: identity sanitizing, fingerprinting, cached
bounded model calls, and the private per-model run checkpoint.

No acceptance controller and no policy thresholds: dialogue validity is
decided entirely by :mod:`.dialogue` (strict JSON parsing).  This module only
orchestrates which cases to run, caches raw model responses per key, bounds
logical attempts, and checkpoints atomically after each completed case.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ..backend import APIBackend
from .common import ROOT, read_json, stable_hash, write_json_atomic
from .data import generation_file_hashes, prepare_cases
from .dialogue import calibrate, run_dialogue

PROTOCOL = "natural-hints-1"
MAX_LOGICAL_ATTEMPTS = 3
ROBUSTNESS_PER_DOMAIN = 6

# ---------------------------------------------------------------------------
# Identity + fingerprint
# ---------------------------------------------------------------------------

def _endpoint_hash(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return ""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _safe_extra_body(value: Any) -> Optional[Dict[str, Any]]:
    """Allowlist ONLY the supported extra_body fields.

    * ``chat_template_kwargs.enable_thinking`` — boolean;
    * ``response_format.type`` — exactly ``"json_object"`` (the pilot provider
      needs this to keep emitting JSON on later turns).

    Every other key is excluded so credentials or arbitrary settings can never
    leak into the identity.
    """
    if not isinstance(value, dict):
        return None
    out: Dict[str, Any] = {}
    kwargs = value.get("chat_template_kwargs")
    if isinstance(kwargs, dict):
        thinking = kwargs.get("enable_thinking")
        if isinstance(thinking, bool):
            out["chat_template_kwargs"] = {"enable_thinking": thinking}
    response_format = value.get("response_format")
    if isinstance(response_format, dict) and response_format.get("type") == "json_object":
        out["response_format"] = {"type": "json_object"}
    return out


def sanitize_identity(config: Dict[str, Any]) -> Dict[str, Any]:
    """Allowlist-safe identity of a backend config.

    Keeps only non-secret behavioral fields; every credential, env-file, or
    secret-bearing key is excluded.  ``extra_body`` is reduced to the single
    allowlisted ``chat_template_kwargs.enable_thinking`` boolean, and the
    endpoint is reduced to an opaque hash of the full base URL so identities
    are comparable without leaking secrets.
    """
    cfg = config if isinstance(config, dict) else {}
    return {
        "model": cfg.get("model"),
        "temperature": cfg.get("temperature"),
        "max_completion_tokens": cfg.get("max_completion_tokens"),
        "reasoning_effort": cfg.get("reasoning_effort"),
        "transport": cfg.get("transport"),
        "extra_body": _safe_extra_body(cfg.get("extra_body")),
        "endpoint_hash": _endpoint_hash(cfg.get("base_url")),
    }


def build_fingerprint(metadata: Dict[str, Any], cases_checksum: str) -> str:
    """Stable protocol fingerprint over metadata, cases checksum, source
    hashes (including risk_source and all interaction/sources adapters), and
    the Node transport.  No reference to any nonexistent rules module."""
    here = Path(__file__).resolve().parent
    src_hashes = {
        "engine": _sha(here / "engine.py"),
        "common": _sha(here / "common.py"),
        "risk_source": _sha(here / "risk_source.py"),
        "adapters_backend": _sha(here.parent / "backend.py"),
        "request_mjs": _sha(ROOT / "scripts" / "request.mjs"),
    }
    for path in sorted((here / "sources").glob("*.py")):
        src_hashes[f"sources/{path.name}"] = _sha(path)
    payload = {
        "protocol": PROTOCOL,
        "metadata": metadata,
        "cases_checksum": cases_checksum,
        "generation_file_hashes": generation_file_hashes(),
        "source_hashes": src_hashes,
    }
    return stable_hash(payload)


def _sha(path: Path) -> str:
    try:
        from .common import file_sha256
        return file_sha256(path)
    except OSError:
        return "<missing>"


def _cases_doc() -> Dict[str, Any]:
    path = ROOT / "data" / "private" / "interaction" / "cases.json"
    if not path.exists():
        raise FileNotFoundError(f"prepared cases missing at {path}; run 'prepare' first")
    return read_json(path)


def _cases_checksum(doc: Dict[str, Any]) -> str:
    return stable_hash(doc.get("cases") or [])


# ---------------------------------------------------------------------------
# Call cache
# ---------------------------------------------------------------------------

class CallCache:
    """Caches raw model responses keyed by (role, messages, identity, FP).

    ``call_cached(role, messages, validation_fn)`` returns a DICT with
    ``ok``, ``parsed``, ``content`` and bookkeeping.  ``validation_fn`` takes
    the RAW string content and either returns the parsed object or raises.
    A successful response is revalidated on reuse; failures are never repaired
    with an altered prompt.  Each logical attempt writes a private
    ``<key>.attempt-NNNN.json`` record containing the actual raw result
    including backend attempts.  At most ``MAX_LOGICAL_ATTEMPTS`` logical
    attempts occur per key across resumes.
    """

    def __init__(self, backends: Dict[str, APIBackend], root: Path, fingerprint: str):
        self._backends = backends
        self._root = Path(root)
        self._fingerprint = fingerprint
        self._identities = {role: sanitize_identity(b.config) for role, b in backends.items()}
        self._locks: Dict[str, threading.Lock] = {}
        self._lock_guard = threading.Lock()
        self._attempts: Dict[str, int] = {}
        self._cache_dir = self._root / "runs" / "private" / "interaction" / "_calls"
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    # -- keying -------------------------------------------------------------

    def _key(self, role: str, messages: List[Dict[str, Any]]) -> str:
        parts = [role, stable_hash(messages),
                stable_hash(self._identities.get(role, {})), self._fingerprint]
        return hashlib.sha256(stable_hash(parts).encode()).hexdigest()[:24]

    def _lock_for(self, key: str) -> threading.Lock:
        with self._lock_guard:
            lock = self._locks.get(key)
            if lock is None:
                lock = threading.Lock()
                self._locks[key] = lock
            return lock

    def _attempt_path(self, key: str, n: int) -> Path:
        return self._cache_dir / f"{key}.attempt-{n:04d}.json"

    def _load_attempts(self, key: str) -> int:
        """Count prior logical attempts persisted for this key (resume-safe)."""
        n = 0
        while self._attempt_path(key, n + 1).exists():
            n += 1
        return n

    # -- public call ---------------------------------------------------------

    def __call__(self, role: str, messages: List[Dict[str, Any]],
                 validation_fn: Callable[[str], Any]) -> Dict[str, Any]:
        backend = self._backends.get(role)
        if backend is None:
            return {"ok": False, "error": f"no backend for role {role!r}",
                    "parsed": None, "content": None}
        key = self._key(role, messages)
        lock = self._lock_for(key)
        with lock:
            # Reuse: a previously successful response must still validate.
            for n in range(1, MAX_LOGICAL_ATTEMPTS + 1):
                path = self._attempt_path(key, n)
                if not path.exists():
                    break
                rec = read_json(path)
                if rec.get("ok"):
                    try:
                        parsed = validation_fn(rec["content"])
                    except Exception as exc:
                        return {"ok": False, "error": f"revalidation failed: {exc}",
                                "parsed": None, "content": rec.get("content")}
                    return {"ok": True, "parsed": parsed, "content": rec["content"],
                            "cached": True, "key": key}
            used = self._load_attempts(key)
            if used >= MAX_LOGICAL_ATTEMPTS:
                return {"ok": False, "error": "logical attempt budget exhausted",
                        "parsed": None, "content": None, "key": key}
            n = used + 1
            # Retry the SAME exact request up to the logical attempt budget;
            # every attempt (success or failure) is persisted.
            while True:
                try:
                    result = backend.complete(messages)
                    backend_error = None
                except Exception as exc:  # bounded: persist, never fake
                    result = {}
                    backend_error = f"backend exception: {exc}"
                ok = bool(result.get("ok"))
                content = result.get("content")
                parsed = None
                error = backend_error
                if error is None and ok and isinstance(content, str):
                    try:
                        parsed = validation_fn(content)
                    except Exception as exc:
                        ok = False
                        error = f"validation failed: {exc}"
                elif error is None and not ok:
                    error = str(result.get("error") or result.get("status") or "backend failure")
                elif error is None:
                    error = "response missing string content"
                record = {
                    "key": key,
                    "role": role,
                    "attempt": n,
                    "ok": ok,
                    "content": content,
                    "parsed": parsed,
                    "error": error,
                    "backend_attempts": result.get("attempts") or [],
                    "status": result.get("status"),
                }
                write_json_atomic(self._attempt_path(key, n), record)
                if ok or n >= MAX_LOGICAL_ATTEMPTS:
                    return {"ok": ok, "parsed": parsed, "content": content,
                            "error": error, "cached": False, "key": key}
                n += 1


# ---------------------------------------------------------------------------
# Study execution
# ---------------------------------------------------------------------------

def _select_cases(cases: List[Dict[str, Any]], limit: int,
                  domains: Optional[List[str]]) -> List[Dict[str, Any]]:
    """Prefix of up to ``limit`` cases PER domain from the prepared cohort."""
    selected: List[Dict[str, Any]] = []
    wanted = set(domains) if domains else {c["domain"] for c in cases}
    for domain in sorted(wanted):
        pool = [c for c in cases if c["domain"] == domain]
        selected.extend(pool[: max(0, int(limit))])
    return selected


def _robustness_ids(cases: List[Dict[str, Any]], domains: Optional[List[str]]) -> set:
    """First ROBUSTNESS_PER_DOMAIN cases per domain from the FULL cohort."""
    ids = set()
    wanted = set(domains) if domains else {c["domain"] for c in cases}
    for domain in sorted(wanted):
        pool = [c for c in cases if c["domain"] == domain]
        for case in pool[:ROBUSTNESS_PER_DOMAIN]:
            ids.add(case["case_id"])
    return ids


def _run_path(model: str) -> Path:
    return ROOT / "runs" / "private" / "interaction" / model / "run.json"


def _is_completed(record: Optional[Dict[str, Any]]) -> bool:
    return bool(record) and record.get("status") == "completed"


def _case_done(entry: Dict[str, Any], robustness_required: bool) -> bool:
    primary = entry.get("primary")
    if not _is_completed(primary):
        return False
    if robustness_required:
        return _is_completed(entry.get("robustness"))
    return True


def _process_case(case: Dict[str, Any], cache: CallCache,
                  robustness_required: bool, max_turns: int) -> Dict[str, Any]:
    calibration = calibrate(case, cache)
    primary = run_dialogue(case, 0, cache, max_turns=max_turns)
    robustness = None
    if robustness_required:
        robustness = run_dialogue(case, 1, cache, max_turns=max_turns)
    return {
        "case_id": case["case_id"],
        "domain": case["domain"],
        "calibration": calibration,
        "primary": primary,
        "robustness": robustness,
    }


def run_study(config_path: str, model: str, user_model: str, workers: int = 4,
              limit: int = 24, domains: Optional[List[str]] = None,
              max_turns: int = 4) -> Dict[str, Any]:
    """Run (or resume) the natural-hints study for one assistant model.

    Selects a prefix of up to ``limit`` cases per domain from the already
    prepared full cohort — no new preparation or reselection.  The dialogue
    budget is fixed by the protocol: ``max_turns`` must be 4.  Writes an
    atomic checkpoint after every completed case.  Resume is allowed only when
    the stored run has the same protocol fingerprint and matching identities.
    """
    if int(max_turns) != 4:
        raise ValueError(f"natural-hints-1 fixes max_turns to 4, got {max_turns!r}")
    doc = _cases_doc()
    metadata = doc.get("metadata") or {}
    checksum = _cases_checksum(doc)
    fingerprint = build_fingerprint(metadata, checksum)

    assistant = APIBackend(config_path, model)
    user = APIBackend(config_path, user_model)
    backends = {"assistant": assistant, "user": user}
    identities = {role: sanitize_identity(b.config) for role, b in backends.items()}

    all_cases = list(doc.get("cases") or [])
    expected = _select_cases(all_cases, limit, domains)
    robustness_ids = _robustness_ids(all_cases, domains)

    run_path = _run_path(model)
    state: Dict[str, Any] = {
        "protocol": PROTOCOL,
        "protocol_fingerprint": fingerprint,
        "assistant_identity": identities["assistant"],
        "user_identity": identities["user"],
        "expected_cases": [c["case_id"] for c in expected],
        "completed_cases": [],
        "status": "partial",
        "cases": {},
    }
    if run_path.exists():
        old = read_json(run_path)
        if (old.get("protocol_fingerprint") == fingerprint
                and old.get("assistant_identity") == identities["assistant"]
                and old.get("user_identity") == identities["user"]
                and old.get("protocol") == PROTOCOL):
            state["cases"] = old.get("cases") or {}
            state["completed_cases"] = old.get("completed_cases") or []

    cache = CallCache(backends, ROOT, fingerprint)
    pending = [c for c in expected
               if not _case_done(state["cases"].get(c["case_id"], {}),
                                 c["case_id"] in robustness_ids)]

    def checkpoint() -> None:
        done = [cid for cid in state["expected_cases"]
                if _case_done(state["cases"].get(cid, {}), cid in robustness_ids)]
        state["completed_cases"] = done
        state["status"] = "complete" if len(done) == len(state["expected_cases"]) else "partial"
        write_json_atomic(run_path, state)

    def work(case: Dict[str, Any]) -> None:
        required = case["case_id"] in robustness_ids
        try:
            entry = _process_case(case, cache, required, max_turns)
        except Exception as exc:  # record invalid, never fake a result
            entry = {
                "case_id": case["case_id"],
                "domain": case["domain"],
                "calibration": [],
                "primary": {"status": "invalid", "error": str(exc)},
                "robustness": None,
            }
        with state_lock:
            state["cases"][case["case_id"]] = entry
            checkpoint()

    state_lock = threading.Lock()
    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
        list(pool.map(work, pending))

    checkpoint()
    return state


# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------

def cmd_prepare(limit: int = 24) -> Dict[str, Any]:
    return prepare_cases(limit=limit)


def cmd_analyze(alias: str) -> Any:
    from .analysis import analyze_study
    return analyze_study(alias)


def cmd_export(alias: str) -> Any:
    from .analysis import export_study
    return export_study(alias)


def cmd_report(alias: str) -> Any:
    from .analysis import report_study
    return report_study(alias)
