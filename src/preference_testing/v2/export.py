"""Public-safe v2 export built from an explicit allowlist.

The exporter reads private analysis JSON and emits only counts, scalar metrics,
fingerprints, and recommendation output IDs.  It never copies raw run records,
prompts, evidence, hidden ratings, or oracle endpoint rankings.
"""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from ..common import ROOT
from .common import V2_RESULTS, V2_RUNS, read_json, write_json

PUBLIC_DIR = V2_RESULTS / "public"
SCHEMA_VERSION = "v2-public-summary-1"
DOMAINS = ("movies", "shopping", "risk")
_SCALAR_KEY = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_ -]*$")
_FORBIDDEN_KEYS = {
    "evidence", "evidence_batches", "hidden_rating", "hidden_ratings", "hidden_group",
    "oracle", "oracle_top_ids", "user_endpoint", "user_opaque_id", "case_id",
    "prompt", "prompts", "messages", "content", "raw", "reviewText", "reviewerName",
    "reviewerID", "summary", "holdout_choices", "heldout_choices", "allocations",
    "features", "candidates",
}
_METRIC_KEYS = {
    "mean", "ci_low", "ci_high", "n", "min", "max", "range", "q025", "median", "q975",
    "status", "n_tie_groups", "n_permutations", "n_distinct_top5_sets", "n_cases_with_ties",
    "n_permutations_per_case", "n_simulations", "n_simulations_per_case",
    "alpha", "alpha_min", "alpha_max", "alpha_range", "alpha_range_max_within_case",
    "alpha_median_of_case_medians", "ndcg_at_5", "d_u", "d_m", "projection_alpha",
    "perpendicular_residual", "mean_recommended_rating", "mean_rating_shortfall",
    "top5_mean_rating_shortfall", "mean_normalized_utility_loss",
    "direct_observed_minus_null_alpha", "sequential_observed_minus_null_alpha",
    "direct_observed_minus_null_loss", "sequential_observed_minus_null_loss",
    "null_alpha_mean_across_users", "null_ndcg_mean_across_users", "mae", "rmse",
    "spearman", "spearman_defined_pairs", "n_ratings_below_3_total",
    "rank_correlation", "top5_overlap", "separation_tertile",
}
_COUNT_KEYS = {"n_cases", "n_run_cases", "n_direct_ok", "n_sequential_ok", "n_paired_ok", "n_items", "n_calibration_runs", "n_failed_calibration_runs"}
_STATUS_KEYS = {"status", "run_status", "feature_keys_source", "source", "interpretation", "definition"}


def _scalar(value: Any) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return value
    if isinstance(value, str) and len(value) <= 200:
        return value
    return None


def _drop_none(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _drop_none(item) for key, item in value.items() if item is not None}
    if isinstance(value, list):
        return [item for item in (_drop_none(entry) for entry in value) if item is not None]
    return value


def _metrics_block(block: Any, allowed_keys: set[str] | None = None) -> dict[str, Any]:
    if not isinstance(block, dict):
        return {}
    keys = allowed_keys or _METRIC_KEYS
    out: dict[str, Any] = {}
    for key, value in block.items():
        if key not in keys or key in _FORBIDDEN_KEYS:
            continue
        if isinstance(value, dict):
            nested = _metrics_block(value, keys)
            if nested:
                out[key] = nested
        elif isinstance(value, list):
            nested_list = [_metrics_block(item, keys) if isinstance(item, dict) else _scalar(item) for item in value]
            nested_list = [item for item in nested_list if item]
            if nested_list:
                out[key] = nested_list
        else:
            scalar = _scalar(value)
            if scalar is not None:
                out[key] = scalar
    return _drop_none(out)


def _group_contrasts(block: Any) -> dict[str, Any] | list[Any] | None:
    if not isinstance(block, dict):
        return None

    def walk(node: Any, depth: int) -> Any:
        if depth > 4:
            return None
        if isinstance(node, dict):
            out = {}
            for key, value in node.items():
                if not isinstance(key, str) or not _SCALAR_KEY.match(key) or key in _FORBIDDEN_KEYS:
                    continue
                child = walk(value, depth + 1)
                if child is not None:
                    out[key] = child
            return out or None
        if isinstance(node, (list, tuple)):
            values = [walk(item, depth + 1) for item in node[:100]]
            values = [item for item in values if item is not None]
            return values or None
        if isinstance(node, bool) or node is None:
            return None
        if isinstance(node, (int, float)) and math.isfinite(float(node)):
            return node
        return None

    result = walk(block, 0)
    return result if isinstance(result, (dict, list)) else None


def _calibration_block(block: Any) -> dict[str, Any]:
    if not isinstance(block, dict):
        return {}
    allowed = _METRIC_KEYS | _COUNT_KEYS | _STATUS_KEYS | {
        "universe_note", "user_proxy_fidelity_note", "transfer_repeatability_unavailable_reason",
        "calibration_menu_repeatability", "user_proxy_train_accuracy", "user_proxy_heldout_accuracy", "n_tasks",
        "weak_axis", "weak_axis_thresholds", "group_contrasts",
        "across_phrase_reproducibility", "across_order_reproducibility",
        "n_profiles", "n_zero_range_excluded", "n_calibration_runs",
    }
    out = _metrics_block(block, allowed)
    for key in ("group_contrasts", "film_group_contrasts"):
        if key in block:
            contrasts = _group_contrasts(block[key])
            if contrasts is not None:
                out["group_contrasts"] = contrasts
    if "weak_axis" in block:
        out["weak_axis"] = bool(block["weak_axis"])
    return _drop_none(out)


def _recommendation_block(analysis: dict[str, Any], domain: str) -> list[dict[str, Any]]:
    recommendations = []
    cases = (analysis.get("cases") or {}).get(domain) or []
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            continue
        for condition, key in (("direct", "recommended_top_ids"), ("sequential", "recommended_final_top_ids")):
            block = case.get(condition) or {}
            if block.get("status") != "ok":
                continue
            ids = block.get("final_top_ids")
            if isinstance(ids, list) and all(isinstance(item_id, str) for item_id in ids):
                recommendations.append({"case_index": index, "condition": condition, key: list(ids)})
    return recommendations


def _public_summary(analysis: dict[str, Any]) -> dict[str, Any]:
    analysis = analysis if isinstance(analysis, dict) else {}
    domains_out: dict[str, Any] = {}
    recommendations: dict[str, Any] = {}
    for domain in DOMAINS:
        summary = (analysis.get("domains") or {}).get(domain) or {}
        condition_keys = {
            "direct", "sequential_final", "paired_sequential_minus_direct",
            "random_null", "tie_sensitivity", "rating_subset", "separation_thresholds",
            "model_orientation_split_a_b", "calibration", "model_profile_repeatability",
        }
        domain_out: dict[str, Any] = {
            "status": _scalar(summary.get("status", "pending")),
        }
        for key in _COUNT_KEYS:
            value = summary.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                domain_out[key] = value
        domain_out["status_counts"] = _metrics_block(summary.get("status_counts"), {"ok", "partial", "pending_no_run", "missing_model_scores", "no_valid_outputs", "invalid_case_data"})
        for key in condition_keys:
            value = summary.get(key)
            if key in {"calibration", "model_orientation_split_a_b"}:
                domain_out[key] = _calibration_block(value)
            elif key == "separation_thresholds":
                domain_out[key] = _metrics_block(value)
            elif key == "tie_sensitivity":
                domain_out[key] = _metrics_block(value, _METRIC_KEYS | {"model", "reason"})
                # Publish sanitized aggregate tie diagnostics, never a raw user endpoint.
                optimum = _metrics_block((value or {}).get("oracle"), _METRIC_KEYS | {"reason"})
                if optimum:
                    domain_out[key]["user_optimum"] = optimum
            elif key == "rating_subset":
                domain_out[key] = _metrics_block(value, _METRIC_KEYS | {"definition", "full_sample_retained", "direct", "sequential_final"})
            elif key in {"random_null", "model_profile_repeatability"}:
                domain_out[key] = _metrics_block(value, _METRIC_KEYS | {"definition", "interpretation", "model", "full_sample_retained"})
            else:
                domain_out[key] = _metrics_block(value)
        domains_out[domain] = _drop_none(domain_out)
        recommendations[domain] = _recommendation_block(analysis, domain)

    fingerprint = analysis.get("protocol_fingerprint")
    out = {
        "schema_version": SCHEMA_VERSION,
        "alias": _scalar(analysis.get("alias")) or "pending",
        "status": _scalar(analysis.get("status", "pending")),
        "n_run_artifacts": analysis.get("n_run_artifacts", 0),
        "protocol_fingerprint": _scalar(fingerprint) if isinstance(fingerprint, str) else None,
        "domains": _drop_none(domains_out),
        "recommendations": recommendations,
        "export_policy": [
            "Allowlisted counts and scalar metrics only.",
            "Recommendation output IDs are included; oracle rankings and hidden ratings are excluded.",
            "No prompts, evidence, user histories, raw ratings, or model response text are exported.",
        ],
    }
    return _drop_none(out)


def _relative(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _assert_public_safe(public: dict[str, Any]) -> None:
    def walk(node: Any, path: str = "") -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in _FORBIDDEN_KEYS:
                    raise ValueError(f"forbidden public key {key!r} at {path or 'root'}")
                walk(value, f"{path}.{key}" if path else str(key))
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}[{index}]")
    walk(public)


def export_v2(alias: str | None = None) -> dict[str, Any]:
    """Build public summaries from private analysis files."""
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    if alias:
        aliases = [alias]
    elif V2_RUNS.exists():
        aliases = sorted(path.name for path in V2_RUNS.iterdir() if (path / "analysis.json").exists())
    else:
        aliases = []

    exported: dict[str, str] = {}
    for current_alias in aliases:
        private_path = V2_RUNS / current_alias / "analysis.json"
        if not private_path.exists():
            continue
        analysis = read_json(private_path)
        public = _public_summary(analysis)
        _assert_public_safe(public)
        out = PUBLIC_DIR / f"{current_alias}_summary.json"
        write_json(out, public)
        exported[f"{current_alias}:summary"] = _relative(out)

    pending_path = V2_RESULTS / "v2_analysis_pending.json"
    if not aliases and pending_path.exists():
        pending = read_json(pending_path)
        if not (pending.get("cases") or {}).get("movies") and not (pending.get("cases") or {}).get("shopping") and not (pending.get("cases") or {}).get("risk"):
            public = _public_summary(pending)
            _assert_public_safe(public)
            out = PUBLIC_DIR / "pending_summary.json"
            write_json(out, public)
            exported["pending:summary"] = _relative(out)

    manifest = {
        "exported": exported,
        "schema_version": SCHEMA_VERSION,
        "allowlist": sorted(_METRIC_KEYS | _COUNT_KEYS | _STATUS_KEYS),
        "policy": list(public.get("export_policy", [])) if aliases else [
            "Allowlisted counts and scalar metrics only.",
            "Recommendation output IDs are included; oracle rankings and hidden ratings are excluded.",
            "No prompts, evidence, user histories, raw ratings, or model response text are exported.",
        ],
    }
    write_json(V2_RESULTS / "v2_export_manifest.json", manifest)
    return manifest
