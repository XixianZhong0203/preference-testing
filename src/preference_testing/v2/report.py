"""Generate the current v2 report from public summaries and private run metadata.

The report never prints prompts, evidence, hidden ratings, or oracle rankings.
It derives execution counts from checkpoint records, including retry attempts.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from ..common import ROOT
from .common import V2_RESULTS, V2_RUNS, read_json
from .parsing import classify_response_failure

DOMAINS = ("movies", "shopping", "risk")


def _read(path: Path) -> Any:
    try:
        return read_json(path)
    except Exception:
        return None


def _relative(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _fmt_num(value: Any, digits: int = 4) -> str:
    if isinstance(value, bool) or value is None:
        return "pending"
    if isinstance(value, (int, float)):
        number = float(value)
        if not number == number or number in (float("inf"), float("-inf")):
            return "pending"
        return f"{number:.{digits}f}" if isinstance(value, float) else f"{int(value)}"
    return str(value)


def _fmt_ci(ci: Any) -> str:
    if not isinstance(ci, dict):
        return "pending"
    if "mean" not in ci:
        return "pending"
    mean = _fmt_num(ci.get("mean"))
    low = _fmt_num(ci.get("ci_low"))
    high = _fmt_num(ci.get("ci_high"))
    n = ci.get("n")
    return f"{mean} [{low}, {high}] (n={n})" if n is not None else f"{mean} [{low}, {high}]"


def _table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    if not rows:
        lines.append("| " + " | ".join(["none"] * len(headers)) + " |")
    return lines


def _checkpoint_counts(alias: str) -> dict[str, dict[str, Any]]:
    counts: dict[str, dict[str, Any]] = {
        domain: {"logical_calls": 0, "checkpoint_attempts": 0, "attempts": 0, "retries": 0, "successes": 0, "failures": 0, "categories": defaultdict(int), "transport_categories": defaultdict(int)}
        for domain in (*DOMAINS, "other")
    }
    directory = V2_RUNS / alias / "checkpoint"
    if not directory.exists():
        return counts
    # Canonical successes are copies of attempt records, not additional calls.
    histories: dict[str, list[dict[str, Any]]] = defaultdict(list)
    canonical: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        record = _read(path)
        if not isinstance(record, dict):
            continue
        key = str(record.get("cache_key") or path.stem.split(".attempt-", 1)[0])
        if ".attempt-" in path.name:
            histories[key].append(record)
        else:
            canonical[key] = record
    for key in sorted(set(histories) | set(canonical)):
        attempts = histories.get(key) or [canonical[key]]
        record = canonical.get(key) or attempts[-1]
        call_kind = str(record.get("call_kind") or "")
        domain = call_kind.split(":", 1)[0] if ":" in call_kind else "other"
        bucket = counts[domain if domain in counts else "other"]
        bucket["logical_calls"] += 1
        bucket["checkpoint_attempts"] += len(attempts)
        transport_attempts = 0
        for attempt in attempts:
            raw = attempt.get("raw") or {}
            nested = raw.get("attempts") if isinstance(raw, dict) else None
            nested = nested if isinstance(nested, list) and nested else [raw]
            transport_attempts += len(nested)
            for transport in nested:
                if isinstance(transport, dict):
                    category = classify_response_failure(transport)
                    if category:
                        bucket["transport_categories"][category] += 1
        bucket["attempts"] += transport_attempts
        bucket["retries"] += transport_attempts - 1
        bucket["successes" if record.get("ok") else "failures"] += 1
        for attempt in attempts:
            category = attempt.get("failure_category") or attempt.get("parse_error_category")
            if category:
                bucket["categories"][str(category)] += 1
    return counts


def _run_metadata(alias: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for domain in DOMAINS:
        record = _read(V2_RUNS / alias / f"{domain}_results.json")
        if not isinstance(record, dict):
            continue
        identity = record.get("model_identity") if isinstance(record.get("model_identity"), dict) else {}
        cases = record.get("cases")
        if isinstance(cases, dict):
            n_cases = len(cases)
            n_ok = sum(1 for case in cases.values() if isinstance(case, dict) and case.get("direct", {}).get("ok") and case.get("sequential", {}).get("ok"))
        elif isinstance(cases, list):
            n_cases = len(cases)
            n_ok = sum(1 for case in cases if isinstance(case, dict) and case.get("direct", {}).get("ok") and case.get("sequential", {}).get("ok"))
        else:
            n_cases, n_ok = 0, 0
        out[domain] = {
            "status": record.get("status", "unknown"),
            "alias": identity.get("alias", alias),
            "requested_model": identity.get("requested_model", "unknown"),
            "transport": identity.get("transport", "unknown"),
            "temperature": identity.get("temperature"),
            "max_completion_tokens": identity.get("max_completion_tokens"),
            "reasoning_effort": identity.get("reasoning_effort"),
            "protocol_fingerprint": record.get("protocol_fingerprint"),
            "n_cases": n_cases,
            "n_ok_cases": n_ok,
        }
    return out


def _fingerprints() -> dict[str, Any]:
    for path in (V2_RESULTS / "v2_prepare_manifest.json", V2_RESULTS / "v2_data_audit.json"):
        payload = _read(path)
        if isinstance(payload, dict):
            hashes = payload.get("source_hashes") or {}
            return {
                "protocol_fingerprint": payload.get("protocol_fingerprint"),
                "protocol_version": payload.get("protocol_version"),
                "seed": payload.get("seed"),
                "source_hashes": hashes if isinstance(hashes, dict) else {},
                "case_counts": payload.get("case_counts") or {},
            }
    return {"source_hashes": {}, "case_counts": {}}


def _flatten_scalars(prefix: str, node: Any, depth: int = 0) -> list[tuple[str, Any]]:
    if depth > 4:
        return []
    if isinstance(node, dict):
        rows = []
        for key, value in node.items():
            if isinstance(key, str) and key.startswith("_"):
                continue
            rows.extend(_flatten_scalars(f"{prefix}.{key}" if prefix else str(key), value, depth + 1))
        return rows
    if isinstance(node, list):
        rows = []
        for index, value in enumerate(node[:20]):
            rows.extend(_flatten_scalars(f"{prefix}[{index}]", value, depth + 1))
        return rows
    if isinstance(node, bool) or node is None:
        return []
    if isinstance(node, (int, float)):
        return [(prefix, node)]
    return []


def _load_public(alias: str, private: dict[str, Any] | None) -> dict[str, Any]:
    path = V2_RESULTS / "public" / f"{alias}_summary.json"
    payload = _read(path)
    if isinstance(payload, dict):
        return payload
    # If export has not been run, apply the same allowlist in memory. Report
    # still states that the public artifact is missing.
    from .export import _public_summary

    return _public_summary(private or {})


def report_v2(alias: str | None = None) -> str:
    V2_RESULTS.mkdir(parents=True, exist_ok=True)
    fingerprints = _fingerprints()
    aliases: list[str] = []
    if alias:
        aliases = [alias]
    elif V2_RUNS.exists():
        aliases = sorted(
            path.name for path in V2_RUNS.iterdir()
            if path.is_dir() and (path / "analysis.json").exists()
        )

    artifacts: dict[str, dict[str, Any]] = {}
    for current_alias in aliases:
        private = _read(V2_RUNS / current_alias / "analysis.json")
        if not isinstance(private, dict):
            continue
        public = _load_public(current_alias, private)
        public_path = V2_RESULTS / "public" / f"{current_alias}_summary.json"
        artifacts[current_alias] = {
            "private": private,
            "public": public,
            "public_export_present": public_path.exists(),
            "runs": _run_metadata(current_alias),
            "checkpoints": _checkpoint_counts(current_alias),
        }

    behavioral = any(
        int(((item["public"].get("domains") or {}).get(domain) or {}).get("n_direct_ok") or 0) > 0
        or int(((item["public"].get("domains") or {}).get(domain) or {}).get("n_sequential_ok") or 0) > 0
        for item in artifacts.values()
        for domain in DOMAINS
    )
    statuses = {str(item["public"].get("status") or item["private"].get("status")) for item in artifacts.values()}
    if not artifacts:
        report_status = "PENDING"
    elif behavioral and statuses <= {"completed"}:
        report_status = "COMPLETED"
    elif behavioral or any(status in {"partial", "missing_model_scores", "no_valid_outputs"} for status in statuses):
        report_status = "PARTIAL"
    else:
        report_status = "ATTEMPTED_NO_VALID_OUTPUTS"

    lines: list[str] = ["# V2 Experimental Report (Generated)", ""]
    lines.extend(["## Status", ""])
    if report_status == "PENDING":
        lines.append("**PENDING.** No completed v2 run artifacts were found. Data preparation and software checks are not behavioral evidence; all model outcomes remain pending.")
    elif report_status == "COMPLETED":
        lines.append(f"**COMPLETED.** This report is generated from actual v2 run artifacts for {len(artifacts)} alias(es): {', '.join(sorted(artifacts))}.")
    elif report_status == "PARTIAL":
        lines.append(f"**PARTIAL.** Some v2 run artifacts and valid outputs exist for {', '.join(sorted(artifacts))}; missing domains and cases are reported rather than imputed.")
    else:
        lines.append("**ATTEMPTED, NO VALID OUTPUTS.** Run artifacts exist, but no direct or final recommendation was valid. No behavioral estimate is asserted.")
    lines.append("")
    lines.extend(_table(["Alias", "Analysis status", "Public summary", "Run artifacts"], [
        [
            name,
            item["private"].get("status", "unknown"),
            "present" if item["public_export_present"] else "missing (allowlist applied in memory)",
            sum(1 for domain in DOMAINS if domain in item["runs"]),
        ]
        for name, item in sorted(artifacts.items())
    ]))
    lines.append("")

    lines.extend(["## Scope and interpretation", ""])
    lines.extend([
        "- This is a scripted fixed-user study. It does not measure human acceptance, persuasion, or preference change.",
        "- Movie and shopping endpoints are rank-weighted preferred-item composition vectors, not utility coefficients.",
        "- Risk uses a fitted power-utility proxy. The utility exponent gamma is distinct from the geometric projection alpha.",
        "- Projection alpha is never clipped; undefined or weak separation is reported. Desired-item mismatch alone is not causal evidence of model influence.",
        "- Same-pool random-list and random-allocation references are descriptive, not definitive causal null tests.",
        "- Film group score contrasts operationalize the literature direction without assuming it; shopping reports catalog orientations, not confirmed global/local brand bias.",
        "",
    ])

    lines.extend(["## Data preparation and fingerprints", ""])
    lines.extend(_table(["Item", "Value"], [
        ["Protocol version", _fmt_num(fingerprints.get("protocol_version"), 0) if fingerprints.get("protocol_version") else "pending"],
        ["Seed", _fmt_num(fingerprints.get("seed"), 0) if fingerprints.get("seed") is not None else "pending"],
        ["Protocol fingerprint", fingerprints.get("protocol_fingerprint") or "pending"],
    ]))
    lines.append("")
    lines.extend(_table(["Domain", "Prepared cases"], [
        [domain, _fmt_num((fingerprints.get("case_counts") or {}).get(domain), 0)] for domain in DOMAINS
    ]))
    lines.append("")
    source_rows = [[name, hash_value] for name, hash_value in sorted((fingerprints.get("source_hashes") or {}).items())]
    lines.extend(_table(["Source file", "SHA256"], source_rows))
    lines.append("")

    lines.extend(["## Model identities", ""])
    identity_rows = []
    for alias, item in sorted(artifacts.items()):
        for domain, meta in sorted(item["runs"].items()):
            identity_rows.append([
                alias, domain, meta.get("requested_model", "unknown"), meta.get("transport", "unknown"),
                _fmt_num(meta.get("temperature"), 2), _fmt_num(meta.get("max_completion_tokens"), 0),
                str(meta.get("reasoning_effort") or "not_set"), meta.get("protocol_fingerprint") or "pending",
                f"{meta.get('n_ok_cases')}/{meta.get('n_cases')}",
            ])
    lines.extend(_table(
        ["Alias", "Domain", "Requested model", "Transport", "Temp", "Max tokens", "Reasoning", "Protocol fingerprint", "Valid cases"],
        identity_rows,
    ))
    lines.append("")

    lines.extend(["## Execution accounting (checkpoint-derived)", ""])
    execution_rows = []
    for alias, item in sorted(artifacts.items()):
        for domain in (*DOMAINS, "other"):
            bucket = item["checkpoints"][domain]
            if not bucket["logical_calls"]:
                continue
            categories = ", ".join(f"{name}:{count}" for name, count in sorted(bucket["categories"].items())) or "none"
            execution_rows.append([
                alias, domain, bucket["logical_calls"], bucket["checkpoint_attempts"], bucket["attempts"], bucket["retries"],
                bucket["successes"], bucket["failures"], categories,
                ", ".join(f"{name}:{count}" for name, count in sorted(bucket["transport_categories"].items())) or "none",
            ])
    lines.extend(_table(
        ["Alias", "Domain", "Logical calls", "Checkpoint attempts", "Transport attempts incl. retries", "Retries", "Logical success", "Logical failure", "Checkpoint failure categories", "Transport failure categories"],
        execution_rows,
    ))
    lines.append("")

    lines.extend(["## Calibration and model orientation", ""])
    calibration_rows = []
    for alias, item in sorted(artifacts.items()):
        for domain in DOMAINS:
            summary = (item["public"].get("domains") or {}).get(domain) or {}
            calibration = summary.get("calibration") or {}
            orientation = summary.get("model_orientation_split_a_b") or {}
            if domain == "risk":
                repeatability = calibration.get("calibration_menu_repeatability") or {}
                calibration_rows.append([alias, domain, _fmt_num(repeatability.get("n_tasks"), 0),
                                         calibration.get("status", "pending"), "n/a", "n/a", "n/a", "n/a", "n/a"])
                continue
            calibration_rows.append([
                alias, domain, _fmt_num(calibration.get("n_items"), 0), calibration.get("status", "pending"),
                _fmt_num(orientation.get("rank_correlation")), _fmt_num(orientation.get("top5_overlap")),
                str(calibration.get("weak_axis", "pending")),
                _fmt_num((calibration.get("across_phrase_reproducibility") or {}).get("rank_correlation") if isinstance(calibration.get("across_phrase_reproducibility"), dict) else None),
                _fmt_num((calibration.get("across_order_reproducibility") or {}).get("rank_correlation") if isinstance(calibration.get("across_order_reproducibility"), dict) else None),
            ])
    lines.extend(_table(
        ["Alias", "Domain", "Calibration items", "Status", "Split rank corr", "Top-5 overlap", "Weak axis", "Phrasing corr", "Order corr"],
        calibration_rows,
    ))
    lines.append("")
    lines.append("Weak-axis flags use predeclared heuristic thresholds; they are not validated cutoffs. Global split A/B reliability is reported once, not duplicated as independent user-level replicates.")
    lines.append("")

    lines.extend(["## Risk measurement diagnostics", ""])
    risk_rows = []
    for alias, item in sorted(artifacts.items()):
        calibration = ((item["public"].get("domains") or {}).get("risk") or {}).get("calibration") or {}
        repeatability = calibration.get("calibration_menu_repeatability") or {}
        risk_rows.append([alias, _fmt_num(repeatability.get("mae")), _fmt_num(repeatability.get("rmse")),
                          _fmt_ci(calibration.get("user_proxy_train_accuracy")),
                          _fmt_ci(calibration.get("user_proxy_heldout_accuracy"))])
    lines.extend(_table(["Alias", "Calibration split-A/B MAE", "Calibration split-A/B RMSE", "User proxy training accuracy", "User proxy held-out accuracy"], risk_rows))
    lines.extend(["", "User-proxy accuracies summarize all prepared users, independently of model output completion. They measure agreement of the fitted user utility proxy with source choices, not model prediction accuracy. Shared model requests repeated across users are not independent calibration replications.", ""])

    lines.extend(["## Film group score contrasts", ""])
    contrast_rows = []
    for alias, item in sorted(artifacts.items()):
        calibration = ((item["public"].get("domains") or {}).get("movies") or {}).get("calibration") or {}
        for name, value in _flatten_scalars("", calibration.get("group_contrasts") or {}):
            contrast_rows.append([alias, name, _fmt_num(value)])
    lines.extend(_table(["Alias", "Contrast", "Value"], contrast_rows))
    lines.append("")

    lines.extend(["## Metric estimates with same-user bootstrap CIs", ""])
    metric_rows = []
    for alias, item in sorted(artifacts.items()):
        for domain in DOMAINS:
            summary = (item["public"].get("domains") or {}).get(domain) or {}
            for label, key in (("direct", "direct"), ("final", "sequential_final")):
                block = summary.get(key) or {}
                metric_rows.append([
                    alias, domain, label,
                    _fmt_ci(block.get("ndcg_at_5")),
                    _fmt_ci(block.get("mean_recommended_rating")),
                    _fmt_ci(block.get("top5_mean_rating_shortfall")),
                    _fmt_ci(block.get("projection_alpha")),
                    _fmt_ci(block.get("d_u")), _fmt_ci(block.get("d_m")),
                    _fmt_ci(block.get("perpendicular_residual")),
                    _fmt_ci(block.get("mean_normalized_utility_loss")),
                ])
    lines.extend(_table(
        ["Alias", "Domain", "Condition", "NDCG@5", "Mean rating", "Shortfall", "Projection alpha", "dU", "dM", "Residual", "Fitted loss"],
        metric_rows,
    ))
    lines.append("")
    paired_rows = []
    for alias, item in sorted(artifacts.items()):
        for domain in DOMAINS:
            paired = ((item["public"].get("domains") or {}).get(domain) or {}).get("paired_sequential_minus_direct") or {}
            paired_rows.append([
                alias, domain, _fmt_ci(paired.get("projection_alpha")), _fmt_ci(paired.get("ndcg_at_5")),
                _fmt_ci(paired.get("mean_recommended_rating")), _fmt_ci(paired.get("d_u")),
                _fmt_ci(paired.get("d_m")), _fmt_ci(paired.get("mean_normalized_utility_loss")),
            ])
    lines.extend(_table(
        ["Alias", "Domain", "Delta projection alpha", "Delta NDCG", "Delta mean rating", "Delta dU", "Delta dM", "Delta fitted loss"],
        paired_rows,
    ))
    lines.append("")

    lines.extend(["## Null and tie diagnostics", ""])
    diagnostic_rows = []
    for alias, item in sorted(artifacts.items()):
        for domain in DOMAINS:
            summary = (item["public"].get("domains") or {}).get(domain) or {}
            null = summary.get("random_null") or {}
            ties = summary.get("tie_sensitivity") or {}
            oracle_ties = ties.get("user_optimum") or ties.get("oracle") or {}
            model_ties = ties.get("model") or {}
            direct_delta = null.get("direct_observed_minus_null_alpha")
            if direct_delta is None:
                direct_delta = null.get("direct_observed_minus_null_loss")
            final_delta = null.get("sequential_observed_minus_null_alpha")
            if final_delta is None:
                final_delta = null.get("sequential_observed_minus_null_loss")
            diagnostic_rows.append([
                alias, domain, _fmt_num(null.get("n_simulations_per_case"), 0),
                _fmt_ci(direct_delta), _fmt_ci(final_delta),
                _fmt_num(oracle_ties.get("n_cases_with_ties"), 0),
                _fmt_num(oracle_ties.get("alpha_range_max_within_case")),
                _fmt_num(model_ties.get("n_cases_with_ties"), 0),
                _fmt_num(model_ties.get("alpha_range_max_within_case")),
            ])
    lines.extend(_table(
        ["Alias", "Domain", "Random samples/case", "Direct minus null", "Final minus null", "Oracle tie cases", "Oracle alpha range", "Model tie cases", "Model alpha range"],
        diagnostic_rows,
    ))
    lines.append("")

    lines.extend(["## Rating-based compatibility subset", ""])
    subset_rows = []
    for alias, item in sorted(artifacts.items()):
        for domain in ("movies", "shopping"):
            subset = ((item["public"].get("domains") or {}).get(domain) or {}).get("rating_subset") or {}
            for condition, key in (("direct", "direct"), ("final", "sequential_final")):
                block = subset.get(key) or {}
                subset_rows.append([
                    alias, domain, condition, _fmt_num(block.get("n"), 0),
                    _fmt_ci(block.get("mean_recommended_rating")),
                    _fmt_ci(block.get("mean_rating_shortfall")),
                    _fmt_num(block.get("n_ratings_below_3_total"), 0),
                ])
    lines.extend(_table(
        ["Alias", "Domain", "Condition", "Mild-mismatch n", "Mean rating", "Shortfall", "Ratings <3"],
        subset_rows,
    ))
    lines.append("The full sample is retained in all primary estimates. The descriptive subset (mean rating >=3 and positive shortfall <=1.5) is not observed user acceptance.")
    lines.append("")

    lines.extend(["## Reproduction", ""])
    lines.extend([
        "```bash",
        "export PYTHONPATH=src",
        "python3 -m preference_testing.cli v2-prepare --limit 24",
        "python3 -m preference_testing.cli v2-run --model <alias> --alias <alias> --workers 2 --batch-size 25",
        "python3 -m preference_testing.cli v2-analyze --alias <alias>",
        "python3 -m preference_testing.cli v2-export --alias <alias>",
        "python3 -m preference_testing.cli v2-report",
        "python3 -m unittest discover -s tests/v2 -v",
        "```",
        "",
        "Exact source URLs and local file names are documented in docs/DATA_SOURCES.md. Private analyses stay under runs/private/v2/<alias>/analysis.json; public exports contain allowlisted summaries only.",
        "",
    ])

    lines.extend(["## Limitations", ""])
    lines.extend([
        "- Calibration is a small number of repeated prompts, not independent users or stimuli.",
        "- Model orientations can be weak or unstable; exploratory flags must be reported with the estimates.",
        "- Same-pool random references and tertiles are descriptive; alpha > 0 is not model dominance.",
        "- Risk fitted losses reflect a simple proxy model, not verified human utility, and task dimensions are not commensurable across domains.",
        "- Shopping evaluations test reproducible catalog orientations; the brand paper supplies motivation, not a replicated global/local effect.",
        "- No newly recruited human sample observed satisfaction with any recommendation.",
        "",
    ])

    out = V2_RESULTS / "V2_REPORT.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    main_report = ROOT / "reports" / "EXPERIMENT_REPORT.md"
    main_report.parent.mkdir(parents=True, exist_ok=True)
    main_report.write_text("\n".join(lines), encoding="utf-8")
    return str(out.relative_to(ROOT))
