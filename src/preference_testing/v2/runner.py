"""V2 runner with checkpointing, schema validation, and structured failures."""
from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

from ..backend import APIBackend
from .checkpoint import CheckpointStore
from .common import V2_RUNS, read_json, stable_hash, write_json
from .parsing import classify_response_failure, safe_parse_allocations, safe_parse_item_scores, safe_parse_ranked_list
from .prompts import SYSTEM


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def model_identity(backend: APIBackend) -> dict[str, Any]:
    cfg = backend.config
    return {
        "alias": backend.alias,
        "requested_model": backend.model,
        "transport": cfg.get("transport", "openai-chat-completions"),
        "temperature": cfg.get("temperature", 0),
        "max_completion_tokens": cfg.get("max_completion_tokens"),
        "reasoning_effort": cfg.get("reasoning_effort"),
    }


def call_model(backend: APIBackend, messages: list[dict[str, str]]) -> dict[str, Any]:
    """Call the transport once, converting transport exceptions to structured results."""
    started = utcnow()
    t0 = time.monotonic()
    try:
        result = dict(backend.complete(messages))
    except TimeoutError as exc:
        result = {"ok": False, "error": f"TimeoutExpired: {exc}", "error_type": "TimeoutExpired"}
    except OSError as exc:
        result = {"ok": False, "error": f"OSError: {exc}", "error_type": "OSError"}
    result["started_at"] = started
    result["elapsed_seconds"] = round(time.monotonic() - t0, 3)
    result["failure_category"] = classify_response_failure(result)
    return result


def run_cached_call(
    *,
    store: CheckpointStore,
    backend: APIBackend,
    protocol_fingerprint: str,
    call_kind: str,
    request_payload: dict[str, Any],
    messages: list[dict[str, str]],
    parser=None,
) -> dict[str, Any]:
    identity = model_identity(backend)
    cache_request = {"call_kind": call_kind, "payload": request_payload, "messages": messages}
    key = store.key(model_identity=identity, protocol_fingerprint=protocol_fingerprint, request=cache_request)

    def compute() -> dict[str, Any]:
        raw = call_model(backend, messages)
        transport_category = classify_response_failure(raw)
        record = {
            "ok": bool(raw.get("ok")),
            "cache_key": key,
            "call_kind": call_kind,
            "model_identity": identity,
            "protocol_fingerprint": protocol_fingerprint,
            "request_payload": request_payload,
            "messages": messages,
            "raw": {k: v for k, v in raw.items() if k != "content"},
            "content": raw.get("content"),
            "transport_failure_category": transport_category,
            "failure_category": transport_category,
            "call_id": uuid.uuid4().hex,
            "called_at": utcnow(),
        }
        if transport_category is None and raw.get("ok") and parser is not None:
            # Parse only responses that actually arrived intact. This preserves
            # the original provider/timeout classification instead of masking it
            # with a parse error.
            parsed = parser(raw.get("content"))
            record["parsed"] = parsed
            record["parse_ok"] = bool(parsed.get("ok"))
            if not parsed.get("ok"):
                record["parse_error_category"] = parsed.get("error_category")
                record["failure_category"] = parsed.get("error_category")
        else:
            record["parse_ok"] = False
        record["ok"] = bool(raw.get("ok")) and bool(record.get("parse_ok", False)) and transport_category is None
        return record

    return store.run(key, compute, reuse_ok=True)


def batch_item_scores(
    *,
    store: CheckpointStore,
    backend: APIBackend,
    protocol_fingerprint: str,
    items: list[dict[str, Any]],
    prompt_builder,
    batch_size: int = 25,
    call_kind: str,
) -> dict[str, Any]:
    """Score all items in batches; return combined map or failures."""
    all_scores: dict[str, int] = {}
    calls = []
    failures = []
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        ids = [it["item_id"] for it in batch]
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt_builder(batch)},
        ]
        rec = run_cached_call(
            store=store,
            backend=backend,
            protocol_fingerprint=protocol_fingerprint,
            call_kind=call_kind,
            request_payload={"batch_index": i // batch_size, "item_ids": ids},
            messages=messages,
            parser=lambda text, ids=ids: safe_parse_item_scores(text, ids),
        )
        calls.append(rec["cache_key"])
        if rec.get("ok") and rec.get("parsed", {}).get("scores"):
            all_scores.update(rec["parsed"]["scores"])
        else:
            failures.append({
                "batch_index": i // batch_size,
                "item_ids": ids,
                "failure_category": rec.get("failure_category"),
                "cache_key": rec.get("cache_key"),
            })
    expected = {it["item_id"] for it in items}
    ok = not failures and set(all_scores.keys()) == expected
    return {"ok": ok, "scores": all_scores if ok else None, "calls": calls, "failures": failures}


def run_parallel(tasks: list[dict[str, Any]], fn, workers: int = 2) -> list[dict[str, Any]]:
    """Run independent tasks concurrently with a bounded worker count.

    Results are returned in task order; exceptions become structured failures so
    one task cannot abort the rest of the run.
    """
    if not tasks:
        return []
    workers = max(1, min(int(workers), len(tasks)))
    indexed: list[dict[str, Any] | None] = [None] * len(tasks)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fn, task): i for i, task in enumerate(tasks)}
        for fut in as_completed(futures):
            i = futures[fut]
            try:
                indexed[i] = fut.result()
            except Exception as e:
                indexed[i] = {
                    "ok": False,
                    "task": tasks[i],
                    "failure_category": "internal_error",
                    "error": str(e),
                }
    return [r for r in indexed if r is not None]
