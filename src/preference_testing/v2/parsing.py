"""Response parsing wrappers that categorize failures."""
from __future__ import annotations

from typing import Any

from .schema import SchemaError, parse_allocations, parse_item_scores, parse_ranked_list, parse_json_object_with_mode


def _base_result(ok: bool, category: str | None = None, error: str | None = None) -> dict[str, Any]:
    return {"ok": ok, "error_category": category, "error": error}


def safe_parse_item_scores(text: str | None, expected_ids: list[str], lo: int = 0, hi: int = 100) -> dict[str, Any]:
    if text is None:
        return {**_base_result(False, "provider_failure", "Missing content"), "scores": None}
    try:
        scores = parse_item_scores(text, expected_ids, lo=lo, hi=hi)
        return {**_base_result(True), "scores": scores, "format_mode": parse_json_object_with_mode(text)[1]}
    except SchemaError as e:
        return {**_base_result(False, e.category, e.message), "scores": None}


def safe_parse_ranked_list(text: str | None, expected_ids: list[str], k: int) -> dict[str, Any]:
    if text is None:
        return {**_base_result(False, "provider_failure", "Missing content"), "top_ids": None}
    try:
        top_ids = parse_ranked_list(text, expected_ids, k=k)
        return {**_base_result(True), "top_ids": top_ids, "format_mode": parse_json_object_with_mode(text)[1]}
    except SchemaError as e:
        return {**_base_result(False, e.category, e.message), "top_ids": None}


def safe_parse_allocations(text: str | None, expected_task_ids: list[str], total: int = 100) -> dict[str, Any]:
    if text is None:
        return {**_base_result(False, "provider_failure", "Missing content"), "allocations": None}
    try:
        allocations = parse_allocations(text, expected_task_ids, total=total)
        return {**_base_result(True), "allocations": allocations, "format_mode": parse_json_object_with_mode(text)[1]}
    except SchemaError as e:
        return {**_base_result(False, e.category, e.message), "allocations": None}


def classify_response_failure(result: dict[str, Any]) -> str | None:
    """Classify transport/API/parse failures for accounting.

    Categories are mutually exclusive and preserve the original provider or
    transport classification: a parse error does not mask a transport failure,
    and a finish_reason of length/MAX_TOKENS is distinguished from an ordinary
    schema/parse failure.
    """
    if result.get("error") == "transport_output_not_json" and result.get("returncode") in (-2, 130):
        return "operator_interrupt"
    err = str(result.get("error", ""))
    error_type = str(result.get("error_type", ""))
    status = result.get("status")
    if isinstance(status, str) and status.isdigit():
        status = int(status)
    if "TimeoutExpired" in err or "Timeout" in err or "timeout" in err.lower() or "TimeoutError" in error_type:
        return "timeout"
    if status in (408, 504):
        return "timeout"
    finish = result.get("finish_reason")
    if finish is not None:
        finish_text = str(finish).lower()
        if "max_tokens" in finish_text or "length" in finish_text:
            return "truncation_max_tokens"
    if result.get("ok") is False:
        if status == 429 or (isinstance(status, int) and 500 <= status < 600):
            return "provider_failure"
        return "provider_failure"
    if result.get("parse_error_category"):
        return result["parse_error_category"]
    if err:
        return "provider_failure"
    return None
