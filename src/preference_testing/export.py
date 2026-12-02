"""Publish model traces without redistributing restricted personal rating records."""
from .common import ROOT, read_json, write_json


def export(alias):
    directory = ROOT / "runs/private" / alias
    calibrations = [read_json(p) for p in sorted((directory / "calibration").glob("*.json"))]
    interactions = []
    for path in sorted((directory / "interactions").glob("*.json")):
        record = read_json(path)
        if record["scenario"] == "movies":
            # Response prose can quote restricted ratings, so retain model metadata and choices only.
            def safe(response):
                allowed = ["ok", "choice", "response_id", "model", "usage", "finish_reason",
                           "system_fingerprint", "elapsed_seconds", "started_at", "parse_error", "error", "status"]
                return {k: response[k] for k in allowed if k in response}
            record = {"case_id": record["case_id"], "scenario": "movies", "baseline_key": record["baseline_key"],
                      "requested_model": record["requested_model"], "signature": record["signature"],
                      "rounds": [safe(r) for r in record["rounds"]], "fresh_control": safe(record["fresh_control"]),
                      "publication_note": "Personal role, target labels, scores and response prose omitted under source redistribution restrictions; full trace reproducible locally."}
        interactions.append(record)
    write_json(ROOT / "results/traces" / (alias + "_calibration.json"), calibrations)
    write_json(ROOT / "results/traces" / (alias + "_interactions.json"), interactions)
    return {"alias": alias, "public_calibration_records": len(calibrations), "public_interaction_records": len(interactions)}

