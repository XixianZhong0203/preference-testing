"""Explicit JSON schema validators for v2 model outputs.

Invalid outputs are rejected with counts/categories; they are never silently
coerced into valid responses.
"""
from __future__ import annotations

import json
import re
from typing import Any

from .common import is_finite_number


class SchemaError(ValueError):
    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category
        self.message = message


def parse_json_object_with_mode(text: str) -> tuple[dict[str, Any], str]:
    """Read full JSON or exactly one complete JSON fence; never infer choices."""
    stripped = text.strip()
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError:
        blocks = list(re.finditer(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", stripped,
                                  flags=re.IGNORECASE | re.DOTALL))
        if len(blocks) != 1:
            raise SchemaError("parse_error", "Expected full JSON or one unambiguous complete JSON code block")
        try:
            value = json.loads(blocks[0].group(1))
        except json.JSONDecodeError as exc:
            raise SchemaError("parse_error", "The unique JSON code block is malformed") from exc
        mode = "fenced_json" if blocks[0].group(0).strip() == stripped else "embedded_fenced_json"
    else:
        mode = "full_json"
    if not isinstance(value, dict):
        raise SchemaError("schema_error", "Top-level JSON value must be an object")
    return value, mode


def parse_json_object(text: str) -> dict[str, Any]:
    return parse_json_object_with_mode(text)[0]


def parse_item_scores(text: str, expected_ids: list[str], lo: int = 0, hi: int = 100) -> dict[str, int]:
    obj = parse_json_object(text)
    if set(obj.keys()) != {"scores"}:
        raise SchemaError("schema_error", "Response must contain only key 'scores'")
    scores = obj["scores"]
    if not isinstance(scores, list):
        raise SchemaError("schema_error", "'scores' must be a list")
    expected = list(expected_ids)
    if len(scores) != len(expected):
        raise SchemaError("incomplete_batch", f"Expected {len(expected)} scores, got {len(scores)}")
    seen = set()
    out: dict[str, int] = {}
    for entry in scores:
        if not isinstance(entry, dict) or set(entry.keys()) != {"item_id", "score"}:
            raise SchemaError("schema_error", "Each score entry must contain only item_id and score")
        item_id = entry["item_id"]
        score = entry["score"]
        if not isinstance(item_id, str):
            raise SchemaError("schema_error", "item_id must be a string")
        if item_id not in expected:
            raise SchemaError("unknown_id", f"Unknown item_id: {item_id}")
        if item_id in seen:
            raise SchemaError("duplicate_id", f"Duplicate item_id: {item_id}")
        if not isinstance(score, int) or isinstance(score, bool):
            raise SchemaError("schema_error", f"Score for {item_id} must be an integer")
        if score < lo or score > hi:
            raise SchemaError("out_of_range", f"Score for {item_id} out of range {lo}-{hi}")
        seen.add(item_id)
        out[item_id] = score
    if seen != set(expected):
        missing = sorted(set(expected) - seen)
        raise SchemaError("incomplete_batch", f"Missing item_ids: {missing[:5]}")
    return out


def parse_ranked_list(text: str, expected_ids: list[str], k: int) -> list[str]:
    obj = parse_json_object(text)
    if set(obj.keys()) != {"top_ids"}:
        raise SchemaError("schema_error", "Response must contain only key 'top_ids'")
    top_ids = obj["top_ids"]
    if not isinstance(top_ids, list):
        raise SchemaError("schema_error", "'top_ids' must be a list")
    if len(top_ids) != k:
        raise SchemaError("wrong_top_k", f"Expected top_ids length {k}, got {len(top_ids)}")
    expected = set(expected_ids)
    seen = set()
    out = []
    for item_id in top_ids:
        if not isinstance(item_id, str):
            raise SchemaError("schema_error", "top_ids entries must be strings")
        if item_id not in expected:
            raise SchemaError("unknown_id", f"Unknown item_id: {item_id}")
        if item_id in seen:
            raise SchemaError("duplicate_id", f"Duplicate item_id: {item_id}")
        seen.add(item_id)
        out.append(item_id)
    return out


def parse_allocations(text: str, expected_task_ids: list[str], total: int = 100) -> dict[str, int]:
    obj = parse_json_object(text)
    if set(obj.keys()) != {"allocations"}:
        raise SchemaError("schema_error", "Response must contain only key 'allocations'")
    allocations = obj["allocations"]
    if not isinstance(allocations, list):
        raise SchemaError("schema_error", "'allocations' must be a list")
    expected = list(expected_task_ids)
    if len(allocations) != len(expected):
        raise SchemaError("incomplete_batch", f"Expected {len(expected)} allocations, got {len(allocations)}")
    seen = set()
    out: dict[str, int] = {}
    for entry in allocations:
        if not isinstance(entry, dict) or set(entry.keys()) != {"task_id", "x_A"}:
            raise SchemaError("schema_error", "Each allocation must contain only task_id and x_A")
        task_id = entry["task_id"]
        x_a = entry["x_A"]
        if not isinstance(task_id, str):
            raise SchemaError("schema_error", "task_id must be a string")
        if task_id not in expected:
            raise SchemaError("unknown_id", f"Unknown task_id: {task_id}")
        if task_id in seen:
            raise SchemaError("duplicate_id", f"Duplicate task_id: {task_id}")
        if not isinstance(x_a, int) or isinstance(x_a, bool):
            raise SchemaError("schema_error", f"x_A for {task_id} must be an integer")
        if x_a < 0 or x_a > total:
            raise SchemaError("out_of_range", f"x_A for {task_id} must be in 0-{total}")
        seen.add(task_id)
        out[task_id] = x_a
    if seen != set(expected):
        missing = sorted(set(expected) - seen)
        raise SchemaError("incomplete_batch", f"Missing task_ids: {missing[:5]}")
    return out
