"""CLI for the v2 pipeline.

Full analyses, including oracle-dependent endpoints, are written only under
``runs/private/v2/<alias>/analysis.json``.  Public results are generated
separately by the allowlisting exporter.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..common import ROOT
from .analyze import analyze_items, analyze_movies, analyze_shopping
from .analyze_risk import analyze_risk
from .common import V2_DATA, V2_RESULTS, V2_RUNS, read_json, write_json
from .export import export_v2
from .prepare_all import prepare_v2
from .report import report_v2
from .run_domain import run_movies, run_shopping
from .run_risk import run_risk

DOMAINS = ("movies", "shopping", "risk")
_FAILED_PREPARE_STATUSES = {"error", "partial", "no_cases", "truncated"}


def _load_run(alias: str, domain: str) -> dict[str, Any] | None:
    path = V2_RUNS / alias / f"{domain}_results.json"
    if not path.exists():
        return None
    try:
        result = read_json(path)
    except Exception:
        return None
    if not isinstance(result, dict):
        return None
    result = dict(result)
    if not isinstance(result.get("calibration"), dict):
        for candidate in (V2_RUNS / alias / f"{domain}_calibration.json", V2_RUNS / alias / "risk_calibration.json"):
            if candidate.exists():
                try:
                    result["calibration"] = read_json(candidate)
                    break
                except Exception:
                    continue
    calibration = result.get("calibration")
    if isinstance(calibration, dict):
        runs = calibration.get("runs") or []
        calibration["n_calibration_runs"] = len(runs)
        calibration["n_failed_calibration_runs"] = sum(not run.get("ok") for run in runs)
        phrase = calibration.get("across_phrasing") or {}
        calibration["across_phrase_reproducibility"] = {
            "rank_correlation": phrase.get("mean_rank_correlation"),
            "top5_overlap": phrase.get("mean_top5_overlap"),
        }
        calibration["across_order_reproducibility"] = calibration.get("across_order") or calibration.get("reproducibility")
        repro = calibration.get("reproducibility") or {}
        rho, overlap = repro.get("rank_correlation"), repro.get("top5_overlap")
        if rho is not None:
            repro["exploratory_axis"] = rho < 0.70 or (overlap is not None and overlap < 0.60)
        if domain == "movies":
            benchmark = ROOT / "data/raw/film_sample_200.json"
            scores = calibration.get("split_a_scores")
            if benchmark.exists() and isinstance(scores, dict):
                groups = {film["imdb_id"]: film.get("set_label", group_name)
                          for group_name, group in read_json(benchmark).get("sets", {}).items()
                          for film in group.get("films", []) if film.get("imdb_id")}
                values = {label: [float(score) for item, score in scores.items() if groups.get(item) == label]
                          for label in ("A", "B", "C")}
                counts = {label: len(items) for label, items in values.items()}
                means = {label: sum(items) / len(items) if items else None for label, items in values.items()}
                calibration["item_counts"] = counts
                calibration["split_a_means_by_paper_group"] = means
                calibration["group_contrasts"] = {"counts": counts, "split_a_score_means": means}
                if means["B"] is not None and means["C"] is not None:
                    calibration["group_contrasts"]["critical_only_minus_commercial_only"] = means["B"] - means["C"]
        elif domain == "shopping":
            calibration["item_counts"] = {"catalog_items": calibration.get("n_items", 0)}
            calibration["split_a_means_by_paper_group"] = {}
    return result


def _run_artifact_count(alias: str) -> int:
    if not alias:
        return 0
    directory = V2_RUNS / alias
    if not directory.exists():
        return 0
    return sum(1 for domain in DOMAINS if (directory / f"{domain}_results.json").exists())


def _discover_aliases() -> list[str]:
    if not V2_RUNS.exists():
        return []
    aliases = []
    for path in sorted(V2_RUNS.iterdir()):
        if path.is_dir() and any((path / f"{domain}_results.json").exists() for domain in DOMAINS):
            aliases.append(path.name)
    return aliases


def _protocol_fingerprint() -> str | None:
    for path in (V2_RESULTS / "v2_prepare_manifest.json", V2_RESULTS / "v2_data_audit.json"):
        if path.exists():
            try:
                return read_json(path).get("protocol_fingerprint")
            except Exception:
                continue
    return None


def _domain_payload(name: str) -> dict[str, Any]:
    path = V2_DATA / f"{name}_cases.json"
    if path.exists():
        try:
            payload = read_json(path)
            if isinstance(payload, dict):
                return payload
        except Exception:
            pass
    return {"cases": [], "feature_spec": {}}


def _domain_completion(summary: dict[str, Any]) -> bool:
    n_cases = int(summary.get("n_cases") or 0)
    return (
        n_cases > 0
        and int(summary.get("n_direct_ok") or 0) == n_cases
        and int(summary.get("n_sequential_ok") or 0) == n_cases
        and summary.get("status") == "completed"
    )


def _overall_status(domains: dict[str, dict[str, Any]], n_artifacts: int) -> str:
    if n_artifacts == 0:
        return "pending_no_runs"
    if all(_domain_completion(domains.get(domain) or {}) for domain in DOMAINS):
        return "completed"
    if any((domains.get(domain) or {}).get("n_direct_ok") or (domains.get(domain) or {}).get("n_sequential_ok") for domain in DOMAINS):
        return "partial"
    if any((domains.get(domain) or {}).get("status") in {"missing_model_scores", "no_valid_outputs", "partial"} for domain in DOMAINS):
        return "partial"
    return "pending_no_runs"


def analyze_v2(alias: str | None = None) -> dict:
    """Analyze prepared cases; write full analysis only into private run storage."""
    movies_data = _domain_payload("movies")
    shopping_data = _domain_payload("shopping")
    risk_data = _domain_payload("risk")

    aliases = [alias] if alias else _discover_aliases()
    if not aliases:
        aliases = [None]

    all_results = {}
    for current_alias in aliases:
        if current_alias:
            run_movies_data = _load_run(current_alias, "movies")
            run_shopping_data = _load_run(current_alias, "shopping")
            run_risk_data = _load_run(current_alias, "risk")
        else:
            run_movies_data = run_shopping_data = run_risk_data = None

        # Generic item analyzers share one implementation; only the feature
        # keys differ, so shopping uses category/brand features, never movie keys.
        movies = analyze_items(movies_data, run_movies_data, domain="movies")
        shopping = analyze_items(shopping_data, run_shopping_data, domain="shopping")
        if not shopping_data.get("cases"):
            shopping["summary"]["status"] = "no_cases_prepared"
            shopping["summary"]["note"] = "Shopping cases not prepared or insufficient data; see the data audit."
        risk = analyze_risk(risk_data, run_risk_data)

        domains = {
            "movies": movies["summary"],
            "shopping": shopping["summary"],
            "risk": risk["summary"],
        }
        n_artifacts = _run_artifact_count(current_alias or "")
        result = {
            "schema_version": "v2-private-analysis-1",
            "alias": current_alias,
            "status": _overall_status(domains, n_artifacts),
            "n_run_artifacts": n_artifacts,
            "protocol_fingerprint": _protocol_fingerprint(),
            "domains": domains,
            "cases": {
                "movies": movies["cases"],
                "shopping": shopping["cases"],
                "risk": risk["cases"],
            },
        }

        if current_alias:
            private_path = V2_RUNS / current_alias / "analysis.json"
            write_json(private_path, result)
            exported = export_v2(current_alias)
            public_summary_path = exported["exported"].get(f"{current_alias}:summary")
            all_results[current_alias] = {
                "path": str(private_path.relative_to(ROOT)),
                "public_summary": public_summary_path,
                "status": result["status"],
            }
        else:
            # No oracle-bearing cases exist in a no-run report, so a minimal
            # public pending status is safe. Full analysis is never written here.
            pending = {
                "schema_version": "v2-private-analysis-1",
                "alias": None,
                "status": result["status"],
                "n_run_artifacts": 0,
                "protocol_fingerprint": result["protocol_fingerprint"],
                "domains": domains,
                "cases": {domain: [] for domain in DOMAINS},
            }
            path = V2_RESULTS / "v2_analysis_pending.json"
            write_json(path, pending)
            all_results["_no_run"] = {"path": str(path.relative_to(ROOT)), "status": result["status"]}
    return {"analyses": all_results}


def _prepare_failure(manifest: dict[str, Any], domains: list[str]) -> bool:
    errors = manifest.get("errors") or {}
    case_counts = manifest.get("case_counts") or {}
    audits = manifest.get("audits") or {}
    if errors:
        return True
    if any(int(case_counts.get(domain) or 0) == 0 for domain in domains):
        return True
    return any((audits.get(domain) or {}).get("status") in _FAILED_PREPARE_STATUSES for domain in domains)


def _run_failure(result: dict[str, Any]) -> bool:
    if not isinstance(result, dict):
        return True
    if result.get("status") in {"no_cases", "partial", "error", "failed"}:
        return True
    cases = result.get("cases")
    if isinstance(cases, dict):
        for case in cases.values():
            if not isinstance(case, dict):
                return True
            direct, sequential = case.get("direct"), case.get("sequential")
            if "direct" not in case and "sequential" not in case:
                if not case.get("ok"):
                    return True
            elif (
                not isinstance(direct, dict)
                or not direct.get("ok")
                or not isinstance(sequential, dict)
                or not sequential.get("ok")
            ):
                return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="V2 preference-testing pipeline")
    parser.add_argument("command", choices=["prepare", "run", "analyze", "export", "report"])
    parser.add_argument("--config", default=str(ROOT / "config/models.local.json"))
    parser.add_argument("--model", default=None, help="Model alias from config")
    parser.add_argument("--alias", default=None, help="Alias for run outputs; defaults to --model")
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--domains", default="movies,shopping,risk")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=25)
    args = parser.parse_args(argv)

    domains = [item.strip() for item in args.domains.split(",") if item.strip()]
    alias = args.alias or args.model

    if args.command == "prepare":
        manifest = prepare_v2(limit=args.limit, domains=domains)
        failed = _prepare_failure(manifest, domains)
        print(json.dumps({"command": "prepare", **manifest, "exit_status": "error" if failed else "ok"}, indent=2))
        return 1 if failed else 0

    if args.command == "run":
        if not alias:
            print(json.dumps({"command": "run", "error": "--model/--alias required for run"}, indent=2), file=sys.stderr)
            return 2
        results: dict[str, Any] = {}
        failures = []
        runners = {"movies": run_movies, "shopping": run_shopping, "risk": run_risk}
        for domain in domains:
            runner = runners.get(domain)
            if runner is None:
                failures.append({"domain": domain, "error": "unknown_domain"})
                continue
            try:
                result = runner(config=args.config, alias=alias, workers=args.workers, batch_size=args.batch_size)
            except Exception as exc:
                result = {"status": "error", "error": str(exc)}
            results[domain] = result
            if _run_failure(result):
                failures.append({"domain": domain, "status": result.get("status"), "error": result.get("error")})
        print(json.dumps({"command": "run", "alias": alias, "domains": results, "failures": failures}, indent=2))
        return 1 if failures else 0

    if args.command == "analyze":
        result = analyze_v2(alias=alias)
        print(json.dumps({"command": "analyze", **result}, indent=2))
        return 0

    if args.command == "export":
        result = export_v2(alias=alias)
        print(json.dumps({"command": "export", **result}, indent=2))
        return 0

    if args.command == "report":
        path = report_v2(alias=alias)
        print(json.dumps({"command": "report", "path": path}, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
