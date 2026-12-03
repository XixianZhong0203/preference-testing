"""Publish model-only outputs and recompute metrics without model credentials."""
from __future__ import annotations

import argparse
import re
from typing import Any

from .common import V2_DATA, V2_RESULTS, V2_RUNS, read_json, write_json
from .analyze import analyze_movies, analyze_shopping
from .analyze_risk import analyze_risk

DOMAINS = ("movies", "shopping", "risk")
IDENTITY_KEYS = ("alias", "requested_model", "transport", "temperature", "max_completion_tokens", "reasoning_effort", "endpoint_hash")
CONDITION_KEYS = ("ok", "top_ids", "allocations", "failure_category", "candidate_order", "task_order", "cache_key", "round")
CALIBRATION_KEYS = ("domain", "status", "ok", "n_items", "universe_note", "item_counts", "split_a_means_by_paper_group", "split_a_scores", "split_b_scores", "reproducibility", "across_phrasing", "across_order", "repeatability", "shared_menu", "task_ids", "split_a_profile", "split_b_profile", "heuristic_threshold", "group_contrasts", "n_calibration_runs", "n_failed_calibration_runs", "across_phrase_reproducibility", "across_order_reproducibility")


def _pick(value: Any, keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: value[key] for key in keys if key in value} if isinstance(value, dict) else {}


def _condition(value: Any) -> dict[str, Any]:
    result = _pick(value, CONDITION_KEYS)
    if isinstance(value, dict) and isinstance(value.get("trajectory"), list):
        result["trajectory"] = [_pick(step, CONDITION_KEYS) for step in value["trajectory"]]
    return result


def _calibration(value: Any) -> dict[str, Any]:
    result = _pick(value, CALIBRATION_KEYS)
    if isinstance(value, dict) and isinstance(value.get("runs"), list):
        result["runs"] = [_pick(run, ("phrasing", "order_rep", "ok", "allocations", "failure_category", "cache_key", "calls")) for run in value["runs"]]
    return result


def safe_run(value: dict[str, Any]) -> dict[str, Any]:
    """Allowlist model outputs only; never copy human evidence or oracle labels."""
    result = _pick(value, ("domain", "status", "alias", "protocol_fingerprint", "expected_cases", "completed_cases", "partial_cases", "pending_cases"))
    result["model_identity"] = _pick(value.get("model_identity"), IDENTITY_KEYS)
    result["calibration"] = _calibration(value.get("calibration"))
    result["cases"] = {}
    for case_id, case in (value.get("cases") or {}).items():
        if not isinstance(case, dict):
            continue
        record = _pick(case, ("case_id", "domain", "split_a_scores", "split_b_scores", "model_split_a_profile", "model_split_b_profile"))
        for name in ("direct", "sequential"):
            record[name] = _condition(case.get(name))
        if "model_runs" in case:
            record["model_runs"] = [_pick(run, ("phrasing", "order_rep", "ok", "allocations", "failure_category", "cache_key")) for run in case["model_runs"]]
        result["cases"][case_id] = record
    return result


def export_model_outputs(alias: str) -> dict[str, Any]:
    destination = V2_RESULTS / "model_outputs" / alias
    files = []
    for domain in DOMAINS:
        source = V2_RUNS / alias / f"{domain}_results.json"
        if not source.exists():
            raise FileNotFoundError(f"Actual {domain} run artifact is missing")
        from .cli import _load_run
        result = _load_run(alias, domain) or read_json(source)
        if not result.get("calibration"):
            calibration = V2_RUNS / alias / f"{domain}_calibration.json"
            if calibration.exists():
                result["calibration"] = read_json(calibration)
        output = destination / f"{domain}_results.json"
        write_json(output, safe_run(result))
        files.append(output.name)
    manifest = {"alias": alias, "files": files, "kind": "model_outputs_only", "policy": "Human histories, hidden ratings, fitted user exponents and oracle endpoints are excluded. Source data are reconstructed locally for reanalysis."}
    write_json(destination / "manifest.json", manifest)
    return manifest


def reanalyze(alias: str) -> dict[str, Any]:
    """Recompute scientific metrics; never overwrite actual API run artifacts."""
    manifest = read_json(V2_RESULTS / "v2_prepare_manifest.json")
    fingerprint = manifest["protocol_fingerprint"]
    analyses = {}
    for domain in DOMAINS:
        data = read_json(V2_DATA / f"{domain}_cases.json")
        output = read_json(V2_RESULTS / "model_outputs" / alias / f"{domain}_results.json")
        if output.get("protocol_fingerprint") != fingerprint:
            raise ValueError("Prepared data/protocol differs from the published model outputs")
        function = {"movies": analyze_movies, "shopping": analyze_shopping, "risk": analyze_risk}[domain]
        analyses[domain] = function(data, output)
    result = {"mode": "offline_reanalysis", "source_alias": alias, "protocol_fingerprint": fingerprint, "domains": {domain: value["summary"] for domain, value in analyses.items()}, "cases": {domain: value["cases"] for domain, value in analyses.items()}}
    write_json(V2_RUNS / "reanalysis" / f"{alias}.json", result)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("export", "analyze"))
    parser.add_argument("--model", required=True)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.model) or ".." in args.model:
        raise ValueError("Use a simple model alias")
    result = export_model_outputs(args.model) if args.command == "export" else reanalyze(args.model)
    print({"command": args.command, "model": args.model, "status": "completed", "domains": list(result.get("domains", {}))})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
