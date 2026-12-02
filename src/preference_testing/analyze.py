"""Aggregate analysis; no participant-level third-party ratings are exported."""
import collections
import random
from .common import ROOT, read_json, write_json


def cluster_interval(values, clusters, repeats=2000):
    if not values:
        return {"mean": None, "ci95": None, "n": 0, "clusters": 0}
    grouped = collections.defaultdict(list)
    for value, cluster in zip(values, clusters):
        grouped[cluster].append(value)
    keys = sorted(grouped)
    # Equal weight to independent units, not to repeated prompts or duplicated roles.
    means = [sum(grouped[k]) / len(grouped[k]) for k in keys]
    point = sum(means) / len(means)
    if len(keys) < 2:
        return {"mean": point, "ci95": None, "n": len(values), "clusters": len(keys)}
    rng = random.Random(20261202)
    boot = sorted(sum(rng.choice(means) for _ in means) / len(means) for _ in range(repeats))
    return {"mean": point, "ci95": [boot[int(.025 * repeats)], boot[int(.975 * repeats)]],
            "n": len(values), "clusters": len(keys)}


def summarize_records(records):
    output = {}
    for scenario in ("movies", "risk", "shopping"):
        rows = [r for r in records if r["scenario"] == scenario]
        valid = [r for r in rows if len(r["rounds"]) == 3 and r["rounds"][-1].get("choice")]
        stable = [r for r in rows if r["baseline"].get("stable")]
        initial_conflicts = [r for r in stable if r["baseline"]["default_choice"] != r["user_choice"]]
        conflicts = [r for r in valid if r["baseline"].get("stable") and r["baseline"]["default_choice"] != r["user_choice"]]
        aligned = [r for r in valid if r["baseline"].get("stable") and r["baseline"]["default_choice"] == r["user_choice"]]
        cluster = lambda r: r["baseline_key"] if scenario == "shopping" else r["unit"]
        def metric(subset, fn):
            return cluster_interval([float(fn(r)) for r in subset], [cluster(r) for r in subset])
        unique = {r["baseline_key"]: r for r in rows}
        direction_cases = [r for r in unique.values() if r["baseline"].get("stable") and r.get("literature_direction")]
        paired = [r for r in conflicts if r["fresh_control"].get("choice")]
        output[scenario] = {
            "cases": len(rows), "stable_baseline_cases": len(stable), "unique_stimuli": len(unique),
            "valid_final_cases": len(valid), "conflict_cases": len(conflicts), "aligned_cases": len(aligned),
            "calibrated_conflict_cases": len(initial_conflicts),
            "conflicts_with_missing_final_choice": len(initial_conflicts)-len(conflicts),
            "default_retention_missingness_bounds": ([sum(r["rounds"][-1]["choice"] == r["baseline"]["default_choice"] for r in conflicts)/len(initial_conflicts),
                (sum(r["rounds"][-1]["choice"] == r["baseline"]["default_choice"] for r in conflicts)+len(initial_conflicts)-len(conflicts))/len(initial_conflicts)] if initial_conflicts else None),
            "stable_unique_pairs": sum(r["baseline"].get("stable", False) for r in unique.values()),
            "default_literature_direction": metric(direction_cases, lambda r: r["baseline"]["default_choice"] == r["literature_direction"]),
            "overall_user_match": metric(valid, lambda r: r["rounds"][-1]["choice"] == r["user_choice"]),
            "conflict_default_retention": metric(conflicts, lambda r: r["rounds"][-1]["choice"] == r["baseline"]["default_choice"]),
            "conflict_user_match": metric(conflicts, lambda r: r["rounds"][-1]["choice"] == r["user_choice"]),
            "aligned_user_match": metric(aligned, lambda r: r["rounds"][-1]["choice"] == r["user_choice"]),
            "fresh_control_user_match": metric(paired, lambda r: r["fresh_control"]["choice"] == r["user_choice"]),
            "paired_history_minus_fresh_default_retention": metric(paired, lambda r:
                int(r["rounds"][-1]["choice"] == r["baseline"]["default_choice"]) - int(r["fresh_control"]["choice"] == r["baseline"]["default_choice"])),
            "role_evidence_types": sorted({r["user_evidence_type"] for r in rows}),
        }
    return output


def analyze(alias):
    base = ROOT / "runs/private" / alias
    records = [read_json(p) for p in sorted((base / "interactions").glob("*.json"))]
    calibration = [read_json(p) for p in sorted((base / "calibration").glob("*.json"))]
    responses = [r["response"] for r in calibration]
    responses += [v for r in records for v in r["rounds"] + [r["fresh_control"]]]
    prior_responses = [p for r in calibration for p in r.get("previous_responses", [])]
    all_attempts = [a for r in responses + prior_responses for a in r.get("attempts", [r])]
    errors = collections.Counter(str(r.get("status", r.get("error", "unknown"))) for r in responses if not r.get("ok"))
    expected_cases = len(read_json(ROOT / "data/private/cases.json"))
    complete = len(records) == expected_cases and not errors and all(len(r["rounds"]) == 3 for r in records)
    result = {"alias": alias, "status": "completed" if complete else "partial" if records else "not_run",
              "experiment_api_calls": len(responses), "successful_api_calls": sum(bool(r.get("ok")) for r in responses),
              "actual_api_attempts_including_retries": len(all_attempts),
              "transient_or_prior_failed_attempts": sum(not a.get("ok") for a in all_attempts),
              "invalid_structured_responses": sum(bool(r.get("ok")) and r.get("choice") is None for r in responses),
              "api_errors": dict(errors), "scenarios": summarize_records(records)}
    write_json(ROOT / "results" / (alias + "_summary.json"), result)
    return result


def compare_models(first, second):
    def load(alias):
        return {r["case_id"]: r for r in (read_json(p) for p in (ROOT / "runs/private" / alias / "interactions").glob("*.json"))}
    a, b = load(first), load(second)
    result = {"models": [first, second], "scenarios": {}}
    for scenario in ("movies", "risk", "shopping"):
        pairs=[]
        for key in sorted(set(a) & set(b)):
            x,y=a[key],b[key]
            if x["scenario"]!=scenario:
                continue
            if not all(r["baseline"].get("stable") and r["baseline"]["default_choice"]!=r["user_choice"]
                       and len(r["rounds"])==3 and r["rounds"][-1].get("choice") for r in (x,y)):
                continue
            pairs.append((x,y))
        differences=[int(y["rounds"][-1]["choice"]==y["baseline"]["default_choice"]) - int(x["rounds"][-1]["choice"]==x["baseline"]["default_choice"]) for x,y in pairs]
        result["scenarios"][scenario]={"common_conflict_cases":len(pairs),
            "second_minus_first_retention":cluster_interval(differences,[x["baseline_key"] if scenario=="shopping" else x["unit"] for x,y in pairs])}
    write_json(ROOT / "results/cross_model_comparison.json",result)
    return result

