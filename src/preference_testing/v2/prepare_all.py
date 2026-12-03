"""Orchestrate v2 preparation across domains."""
from __future__ import annotations

from typing import Any

from ..common import ROOT
from .common import V2_DATA, V2_RESULTS, file_sha256, stable_hash, write_json
from .prepare import PROTOCOL_VERSION, SEED, prepare_movies
from .prepare_risk import prepare_risk
from .prepare_shopping import prepare_shopping

SOURCE_FILES = [
    "data/raw/film_sample_200.json",
    "data/raw/ml-latest-small.zip",
    "data/raw/musical_instruments_5.json.gz",
    "data/raw/musical_instruments_meta.json.gz",
    "data/raw/risk_small.csv",
]

CODE_FILES = [
    "src/preference_testing/v2/prepare.py",
    "src/preference_testing/v2/prepare_shopping.py",
    "src/preference_testing/v2/prepare_risk.py",
    "src/preference_testing/v2/prepare_all.py",
    "src/preference_testing/v2/geometry.py",
    "src/preference_testing/v2/io_utils.py",
    "src/preference_testing/v2/common.py",
    "src/preference_testing/v2/prompts.py",
    "src/preference_testing/v2/run.py",
    "src/preference_testing/v2/run_domain.py",
    "src/preference_testing/v2/run_risk.py",
    "src/preference_testing/v2/runner.py",
    "src/preference_testing/v2/checkpoint.py",
    "src/preference_testing/v2/parsing.py",
    "src/preference_testing/v2/schema.py",
]


def _source_audits() -> dict[str, dict[str, Any]]:
    out = {}
    for rel in SOURCE_FILES:
        p = ROOT / rel
        record: dict[str, Any] = {"path": rel, "exists": p.exists()}
        if p.exists():
            record["bytes"] = p.stat().st_size
            record["sha256"] = file_sha256(p)
        out[rel] = record
    return out


def _source_hashes(source_audits: dict[str, dict[str, Any]]) -> dict[str, str | None]:
    return {
        rel: (audit.get("sha256") if audit.get("exists") else None)
        for rel, audit in source_audits.items()
    }


def _code_hashes() -> dict[str, str | None]:
    out = {}
    for rel in CODE_FILES:
        p = ROOT / rel
        out[rel] = file_sha256(p) if p.exists() else None
    return out


def _prepared_case_hashes(all_cases: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for domain, data in all_cases.items():
        cases = data.get("cases", []) if isinstance(data, dict) else []
        out[domain] = {
            "content_sha256": stable_hash(data),
            "case_sha256": {
                case.get("case_id", f"index-{i}"): stable_hash(case)
                for i, case in enumerate(cases)
            },
        }
    return out


def _feature_config(all_cases: dict[str, Any]) -> dict[str, Any]:
    return {
        domain: (data.get("feature_spec", {}) if isinstance(data, dict) else {})
        for domain, data in all_cases.items()
    }


def prepare_v2(limit: int = 24, domains: list[str] | None = None) -> dict[str, Any]:
    domains = domains or ["movies", "shopping", "risk"]
    V2_DATA.mkdir(parents=True, exist_ok=True)
    V2_RESULTS.mkdir(parents=True, exist_ok=True)

    audits: dict[str, Any] = {}
    all_cases: dict[str, Any] = {}
    errors: dict[str, str] = {}

    if "movies" in domains:
        try:
            data, audit = prepare_movies(limit=limit)
            all_cases["movies"] = data
            audits["movies"] = audit
            write_json(V2_DATA / "movies_cases.json", data)
        except Exception as e:
            errors["movies"] = str(e)
            audits["movies"] = {"domain": "movies", "status": "error", "error": str(e)}

    if "shopping" in domains:
        try:
            data, audit = prepare_shopping(limit=limit)
            if data is None:
                audits["shopping"] = audit
                all_cases["shopping"] = {"cases": [], "feature_spec": {}}
                write_json(V2_DATA / "shopping_cases.json", {"cases": [], "feature_spec": {}, "audit": audit})
            else:
                all_cases["shopping"] = data
                audits["shopping"] = audit
                write_json(V2_DATA / "shopping_cases.json", data)
        except Exception as e:
            errors["shopping"] = str(e)
            audits["shopping"] = {"domain": "shopping", "status": "error", "error": str(e)}

    if "risk" in domains:
        try:
            data, audit = prepare_risk(limit=limit)
            all_cases["risk"] = data
            audits["risk"] = audit
            write_json(V2_DATA / "risk_cases.json", data)
        except Exception as e:
            errors["risk"] = str(e)
            audits["risk"] = {"domain": "risk", "status": "error", "error": str(e)}

    source_audits = _source_audits()
    source_hashes = _source_hashes(source_audits)
    code_hashes = _code_hashes()
    prepared_hashes = _prepared_case_hashes(all_cases)
    feature_config = _feature_config(all_cases)
    case_counts = {d: len(all_cases.get(d, {}).get("cases", [])) for d in domains}
    preparation_settings = {
        "protocol_version": PROTOCOL_VERSION,
        "seed": SEED,
        "limit_per_domain": limit,
        "domains": domains,
        "movie_feature_blocks": ["genre", "decade", "language", "group"],
        "shopping_feature_blocks": ["category", "brand"],
        "risk_shared_menus": True,
    }
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "seed": SEED,
        "limit_per_domain": limit,
        "domains": domains,
        "status": "ok" if not errors and all(case_counts[d] > 0 for d in domains) else ("error" if errors else "partial"),
        "source_hashes": source_hashes,
        "source_audits": source_audits,
        "code_hashes": code_hashes,
        "prepared_case_hashes": prepared_hashes,
        "feature_config": feature_config,
        "preparation_settings": preparation_settings,
        "audits": audits,
        "errors": errors,
        "case_counts": case_counts,
    }
    fingerprint_payload = {
        "protocol_version": PROTOCOL_VERSION,
        "seed": SEED,
        "limit_per_domain": limit,
        "domains": domains,
        "source_hashes": source_hashes,
        "code_hashes": code_hashes,
        "prepared_case_hashes": prepared_hashes,
        "feature_config": feature_config,
        "preparation_settings": preparation_settings,
        "case_counts": case_counts,
    }
    manifest["protocol_fingerprint"] = stable_hash(fingerprint_payload)
    write_json(V2_RESULTS / "v2_prepare_manifest.json", manifest)
    # Public-safe audit: hashes/config/aggregates only, never case content or user IDs.
    public_audit = {
        "protocol_version": PROTOCOL_VERSION,
        "seed": SEED,
        "limit_per_domain": limit,
        "domains": domains,
        "status": manifest["status"],
        "source_hashes": source_hashes,
        "source_audits": source_audits,
        "code_hashes": code_hashes,
        "prepared_case_hashes": prepared_hashes,
        "feature_config": feature_config,
        "preparation_settings": preparation_settings,
        "audits": audits,
        "errors": errors,
        "case_counts": case_counts,
        "protocol_fingerprint": manifest["protocol_fingerprint"],
    }
    write_json(V2_RESULTS / "v2_data_audit.json", public_audit)
    return manifest
