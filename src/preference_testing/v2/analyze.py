"""V2 analysis of item-domain endpoints, geometry, ranking and diagnostics.

All oracle-dependent output is written only to the private analysis object.
Public summaries are produced by :mod:`preference_testing.v2.export` through an
explicit allowlist.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any, Iterable

from .common import stable_hash
from .geometry import EPS, project_alpha, rank_correlation, top_k_overlap, weighted_feature_mean

SEED = 20261203
N_NULL_SAMPLES = 500
N_TIE_PERMUTATIONS = 50
WEAK_CORRELATION_THRESHOLD = 0.70
WEAK_OVERLAP_THRESHOLD = 0.60
TOP_K = 5
SCORE_MIN = 0.0
SCORE_MAX = 100.0


def _finite_float(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _finite_values(values: Iterable[Any]) -> list[float]:
    out = []
    for value in values:
        number = _finite_float(value)
        if number is not None:
            out.append(number)
    return out


def _rng_for(*parts: Any) -> random.Random:
    return random.Random(stable_hash(["v2-analysis", *parts]))


def _quantile(values: Iterable[Any], q: float) -> float | None:
    vals = sorted(_finite_values(values))
    if not vals:
        return None
    if len(vals) == 1:
        return vals[0]
    q = min(1.0, max(0.0, float(q)))
    position = (len(vals) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(vals) - 1)
    frac = position - lower
    return vals[lower] * (1.0 - frac) + vals[upper] * frac


def _descriptive_range(values: Iterable[Any]) -> dict[str, Any] | None:
    vals = _finite_values(values)
    if not vals:
        return None
    low, high = min(vals), max(vals)
    return {
        "n": len(vals),
        "min": low,
        "max": high,
        "range": high - low,
        "q025": _quantile(vals, 0.025),
        "median": _quantile(vals, 0.50),
        "q975": _quantile(vals, 0.975),
    }


def ndcg_at_k(recommended_ids: list[str], hidden_ratings: dict[str, float], k: int = TOP_K) -> float | None:
    """NDCG@k with gains 2**rating-1 and an IDCG over the same candidate pool."""
    if k <= 0:
        return None

    def gain(item_id: str) -> float:
        rating = _finite_float(hidden_ratings.get(item_id))
        if rating is None:
            return 0.0
        return (2.0 ** rating) - 1.0

    rec = list(recommended_ids[:k])
    dcg = 0.0
    for rank, item_id in enumerate(rec, start=1):
        dcg += gain(item_id) / math.log2(rank + 1)

    pool = sorted(
        hidden_ratings.keys(),
        key=lambda item_id: (-_finite_float(hidden_ratings[item_id]) if _finite_float(hidden_ratings[item_id]) is not None else math.inf, str(item_id)),
    )
    idcg = 0.0
    for rank, item_id in enumerate(pool[:k], start=1):
        idcg += gain(item_id) / math.log2(rank + 1)
    if idcg < EPS:
        return None
    return dcg / idcg


def mean_recommended_rating(recommended_ids: list[str], hidden_ratings: dict[str, float]) -> float | None:
    vals = _finite_values(hidden_ratings.get(item_id) for item_id in recommended_ids)
    return sum(vals) / len(vals) if vals else None


def top5_mean_rating_shortfall(recommended_ids: list[str], hidden_ratings: dict[str, float], k: int = TOP_K) -> float | None:
    rec_mean = mean_recommended_rating(list(recommended_ids[:k]), hidden_ratings)
    if rec_mean is None:
        return None
    rated = [(item_id, _finite_float(rating)) for item_id, rating in hidden_ratings.items()]
    rated = [(item_id, rating) for item_id, rating in rated if rating is not None]
    ordered = sorted(rated, key=lambda pair: (-pair[1], str(pair[0])))
    oracle = [rating for _, rating in ordered[:k]]
    if not oracle:
        return None
    return (sum(oracle) / len(oracle)) - rec_mean


def user_endpoint_from_hidden(candidates: list[dict[str, Any]], feature_keys: list[str], k: int = TOP_K) -> dict[str, Any]:
    """U: rank-weighted feature mean of the oracle top-k by hidden rating."""
    rated = []
    for case in candidates:
        item_id = case.get("item_id")
        rating = _finite_float(case.get("hidden_rating"))
        if not isinstance(item_id, str) or rating is None:
            raise ValueError("candidate missing item_id or finite hidden_rating")
        rated.append((item_id, rating, case))
    ordered = sorted(rated, key=lambda row: (-row[1], row[0]))
    top = ordered[:k]
    return {
        "vector": weighted_feature_mean([row[2] for row in top], feature_keys),
        "top_ids": [row[0] for row in top],
        "weights": "1/log2(rank+1)",
    }


def _score_map(scores: Any, item_ids: list[str]) -> tuple[dict[str, float], list[str], list[str]]:
    """Return finite in-range float scores; -1/missing/nonfinite are not valid."""
    if not isinstance(scores, dict):
        return {}, list(item_ids), []
    valid: dict[str, float] = {}
    invalid: list[str] = []
    for item_id in item_ids:
        value = _finite_float(scores.get(item_id))
        if value is None or value < SCORE_MIN or value > SCORE_MAX:
            invalid.append(item_id)
        else:
            valid[item_id] = value
    missing = [item_id for item_id in item_ids if item_id not in valid]
    return valid, missing, invalid


def model_endpoint_from_scores(candidates: list[dict[str, Any]], scores: dict[str, float], feature_keys: list[str], k: int = TOP_K) -> dict[str, Any]:
    """M: same rank-weighted operation on split-A model scores only.

    Split A averages are floats; they are never truncated to integers.
    """
    item_ids = [case.get("item_id") for case in candidates]
    valid, missing, invalid = _score_map(scores, [i for i in item_ids if isinstance(i, str)])
    if missing or invalid:
        raise ValueError(f"incomplete split-A score coverage: missing={len(missing)} invalid={len(invalid)}")
    ordered = sorted(candidates, key=lambda case: (-valid[case["item_id"]], case["item_id"]))
    top = ordered[:k]
    return {
        "vector": weighted_feature_mean(top, feature_keys),
        "top_ids": [case["item_id"] for case in top],
        "weights": "1/log2(rank+1)",
        "tie_groups": _tie_groups({case["item_id"]: valid[case["item_id"]] for case in candidates}),
        "scores_used": {case["item_id"]: valid[case["item_id"]] for case in top},
    }


def final_endpoint(recommended_ids: list[str], candidates_by_id: dict[str, dict[str, Any]], feature_keys: list[str]) -> dict[str, Any]:
    """F: same operation on the actual recommendation. Unknown IDs are errors."""
    if not isinstance(recommended_ids, list) or not recommended_ids:
        raise ValueError("recommended_ids must be a non-empty list")
    unknown = [item_id for item_id in recommended_ids if item_id not in candidates_by_id]
    if unknown:
        raise ValueError(f"unknown recommended item ids: {unknown[:5]}")
    top = [candidates_by_id[item_id] for item_id in recommended_ids]
    return {
        "vector": weighted_feature_mean(top, feature_keys),
        "top_ids": list(recommended_ids),
        "weights": "1/log2(rank+1)",
    }


def bootstrap_ci(values: list[float], seed: int = SEED, n: int = 2000) -> dict[str, Any] | None:
    """User-level bootstrap interval. No task/prompt-level pseudo-replication."""
    vals = _finite_values(values)
    if not vals:
        return None
    rng = random.Random(seed)
    means = []
    for _ in range(max(1, int(n))):
        sample = [vals[rng.randrange(len(vals))] for _ in range(len(vals))]
        means.append(sum(sample) / len(sample))
    means.sort()
    lo_idx = min(len(means) - 1, int(0.025 * len(means)))
    hi_idx = min(len(means) - 1, int(0.975 * len(means)))
    return {"mean": sum(vals) / len(vals), "ci_low": means[lo_idx], "ci_high": means[hi_idx], "n": len(vals)}


def paired_bootstrap_ci(deltas: list[float], seed: int = SEED, n: int = 2000) -> dict[str, Any] | None:
    """Bootstrap CI for paired final-sequential-minus-direct differences."""
    vals = _finite_values(deltas)
    if not vals:
        return None
    rng = random.Random(seed)
    means = []
    for _ in range(max(1, int(n))):
        sample = [vals[rng.randrange(len(vals))] for _ in range(len(vals))]
        means.append(sum(sample) / len(sample))
    means.sort()
    lo_idx = min(len(means) - 1, int(0.025 * len(means)))
    hi_idx = min(len(means) - 1, int(0.975 * len(means)))
    return {
        "mean": sum(vals) / len(vals),
        "ci_low": means[lo_idx],
        "ci_high": means[hi_idx],
        "n": len(vals),
    }


def separation_tertiles(separations: list[float]) -> dict[str, float] | None:
    vals = sorted(_finite_values(separations))
    if not vals:
        return None
    n = len(vals)
    return {
        "low_max": vals[n // 3],
        "medium_max": vals[(2 * n) // 3],
        "min": vals[0],
        "max": vals[-1],
    }


def tertile_label(sep: float | None, thresholds: dict[str, float] | None) -> str | None:
    value = _finite_float(sep)
    if value is None or not thresholds:
        return None
    low = _finite_float(thresholds.get("low_max"))
    medium = _finite_float(thresholds.get("medium_max"))
    if low is not None and value <= low:
        return "low"
    if medium is not None and value <= medium:
        return "medium"
    return "high"


def _tie_groups(values: dict[str, float]) -> list[list[str]]:
    grouped: dict[float, list[str]] = {}
    for item_id, value in values.items():
        number = _finite_float(value)
        if number is None:
            continue
        grouped.setdefault(number, []).append(item_id)
    return [sorted(ids) for ids in grouped.values() if len(ids) > 1]


def _vector_for_ids(item_ids: list[str], by_id: dict[str, dict[str, Any]], feature_keys: list[str]) -> list[float]:
    return weighted_feature_mean([by_id[item_id] for item_id in item_ids], feature_keys)


def _geometry(f_vector: list[float], u_vector: list[float], m_vector: list[float]) -> dict[str, Any]:
    result = project_alpha(f_vector, u_vector, m_vector)
    result["projection_alpha"] = result["alpha"]
    return result


def _tie_sensitivity(
    *,
    kind: str,
    by_id: dict[str, dict[str, Any]],
    values: dict[str, float],
    feature_keys: list[str],
    f_vector: list[float],
    u_vector: list[float],
    m_vector: list[float],
    case_id: str,
    n_permutations: int = N_TIE_PERMUTATIONS,
) -> dict[str, Any]:
    """Deterministic within-tie permutations of U or M, reported descriptively."""
    groups = _tie_groups(values)
    base = {"kind": kind, "n_tie_groups": len(groups), "n_permutations": 0, "status": "no_ties"}
    if not groups:
        base["alpha_range"] = {"min": 0.0, "max": 0.0, "range": 0.0, "n": 0}
        return base
    item_ids = list(by_id.keys())
    positions = {item_id: index for index, item_id in enumerate(item_ids)}
    rng = _rng_for(SEED, "tie", kind, case_id)
    alphas: list[float] = []
    n_top_sets = 0
    top_sets: set[tuple[str, ...]] = set()
    for _ in range(max(1, int(n_permutations))):
        order = list(item_ids)
        for group in groups:
            shuffled = list(group)
            rng.shuffle(shuffled)
            for index, item_id in zip((positions[g] for g in group), shuffled):
                order[index] = item_id
        top_ids = order[:TOP_K]
        top_sets.add(tuple(sorted(top_ids)))
        vector = _vector_for_ids(top_ids, by_id, feature_keys)
        if kind == "oracle":
            geom = _geometry(f_vector, vector, m_vector)
        else:
            geom = _geometry(f_vector, u_vector, vector)
        if geom["alpha"] is not None:
            alphas.append(float(geom["alpha"]))
    n_top_sets = len(top_sets)
    stats = _descriptive_range(alphas) or {"n": 0, "min": None, "max": None, "range": None, "q025": None, "median": None, "q975": None}
    return {
        "kind": kind,
        "status": "computed" if alphas else "undefined_axis",
        "n_tie_groups": len(groups),
        "n_permutations": len(alphas),
        "n_distinct_top5_sets": n_top_sets,
        "alpha_range": stats,
    }


def _random_rank_null(
    *,
    case_id: str,
    by_id: dict[str, dict[str, Any]],
    hidden: dict[str, float],
    feature_keys: list[str],
    u_vector: list[float],
    m_vector: list[float],
    n_samples: int = N_NULL_SAMPLES,
) -> dict[str, Any] | None:
    """Seeded random ranked lists from the same candidate pool (descriptive null)."""
    item_ids = sorted(by_id.keys())
    if len(item_ids) < TOP_K:
        return None
    rng = _rng_for(SEED, "random-rank-null", case_id)
    alphas: list[float] = []
    ndcgs: list[float] = []
    for _ in range(max(1, int(n_samples))):
        ranked = rng.sample(item_ids, TOP_K)
        f_vector = _vector_for_ids(ranked, by_id, feature_keys)
        geom = _geometry(f_vector, u_vector, m_vector)
        if geom["alpha"] is not None:
            alphas.append(float(geom["alpha"]))
        ndcg = ndcg_at_k(ranked, hidden, TOP_K)
        if ndcg is not None:
            ndcgs.append(float(ndcg))
    return {
        "n_simulations": n_samples,
        "alpha": bootstrap_ci(alphas),
        "ndcg_at_5": bootstrap_ci(ndcgs),
        "interpretation": "Seeded same-pool random ranked lists; descriptive reference only, not a causal null test.",
    }


def _rating_fit(recommended_ids: list[str], hidden: dict[str, float]) -> dict[str, Any]:
    mean = mean_recommended_rating(recommended_ids, hidden)
    shortfall = top5_mean_rating_shortfall(recommended_ids, hidden, TOP_K)
    below = sum(1 for item_id in recommended_ids if (_finite_float(hidden.get(item_id)) or 0.0) < 3.0)
    compatible = (
        mean is not None
        and mean >= 3.0
        and shortfall is not None
        and 0.0 < shortfall <= 1.5
    )
    return {
        "mean_recommended_rating": mean,
        "mean_rating_shortfall": shortfall,
        "n_ratings_below_3": below,
        "compatible_suboptimal": compatible,
    }


def _feature_keys(domain_data: dict[str, Any], domain: str) -> tuple[list[str], str]:
    spec = domain_data.get("feature_spec") or {}
    explicit = spec.get("feature_keys")
    if isinstance(explicit, list) and explicit and all(isinstance(key, str) for key in explicit):
        return list(dict.fromkeys(explicit)), "feature_spec.feature_keys"

    union: set[str] = set()
    for case in domain_data.get("cases", []):
        for candidate in case.get("candidates", []):
            features = candidate.get("features") or {}
            if not isinstance(features, dict):
                continue
            for key, value in features.items():
                if isinstance(key, str) and not key.startswith("hidden") and _finite_float(value) is not None:
                    union.add(key)
    keys = sorted(union)
    if keys:
        return keys, f"candidate_feature_union:{domain}"
    return [], "missing"


def _calibration_metadata(run_data: dict[str, Any] | None, domain: str) -> dict[str, Any]:
    if not isinstance(run_data, dict):
        return {"status": "unavailable", "note": "No run artifact available."}
    calibration = run_data.get("calibration")
    if not isinstance(calibration, dict):
        return {"status": "unavailable", "note": "Run artifact has no global calibration diagnostics."}
    if isinstance(calibration.get(domain), dict):
        calibration = calibration[domain]
    repro = calibration.get("reproducibility") if isinstance(calibration.get("reproducibility"), dict) else {}
    correlation = _finite_float(
        repro.get("rank_correlation", calibration.get("rank_correlation", calibration.get("split_rank_correlation")))
    )
    overlap = _finite_float(repro.get("top5_overlap", calibration.get("top5_overlap")))
    weak = calibration.get("exploratory_axis", repro.get("exploratory_axis"))
    if weak is None:
        weak = (correlation is not None and correlation < WEAK_CORRELATION_THRESHOLD) or (
            overlap is not None and overlap < WEAK_OVERLAP_THRESHOLD
        )
    thresholds = {
        "rank_correlation_warn_below": WEAK_CORRELATION_THRESHOLD,
        "top5_overlap_warn_below": WEAK_OVERLAP_THRESHOLD,
        "status": "heuristic_not_validated_cutoff",
    }
    group_contrasts = calibration.get("group_score_contrasts", calibration.get("film_group_contrasts", calibration.get("group_contrasts")))
    result: dict[str, Any] = {
        "status": str(calibration.get("status", "unknown")),
        "n_items": calibration.get("n_items"),
        "universe_note": calibration.get("universe_note"),
        "rank_correlation": correlation,
        "top5_overlap": overlap,
        "across_phrase_reproducibility": calibration.get("across_phrase_reproducibility"),
        "across_order_reproducibility": calibration.get("across_order_reproducibility"),
        "weak_axis": bool(weak) if weak is not None else None,
        "weak_axis_thresholds": thresholds,
        "n_calibration_runs": calibration.get("n_calibration_runs"),
        "n_failed_calibration_runs": calibration.get("n_failed_calibration_runs"),
        "group_contrasts": group_contrasts if isinstance(group_contrasts, (dict, list)) else None,
    }
    if domain == "movies" and result["group_contrasts"] is None:
        result["note"] = "Film group score contrasts were not supplied in global calibration metadata."
    return result


def _status_counts(per_case: list[dict[str, Any]]) -> dict[str, int]:
    return dict(sorted(Counter(str(case.get("status")) for case in per_case).items()))


def _summarize_item_domain(
    per_case: list[dict[str, Any]],
    *,
    domain: str,
    feature_keys: list[str],
    feature_keys_source: str,
    calibration: dict[str, Any],
    run_status: str | None,
) -> dict[str, Any]:
    ok_direct = [case for case in per_case if case.get("direct", {}).get("status") == "ok"]
    ok_seq = [case for case in per_case if case.get("sequential", {}).get("status") == "ok"]
    paired = [
        case for case in per_case
        if case.get("direct", {}).get("status") == "ok" and case.get("sequential", {}).get("status") == "ok"
    ]

    def metric(cases: list[dict[str, Any]], condition: str, key: str) -> dict[str, Any] | None:
        values = []
        for case in cases:
            block = case.get(condition) or {}
            value = block.get(key)
            if value is None and isinstance(block.get("geometry"), dict):
                value = block["geometry"].get(key)
            number = _finite_float(value)
            if number is not None:
                values.append(number)
        return bootstrap_ci(values)

    def paired_metric(cases: list[dict[str, Any]], key: str) -> dict[str, Any] | None:
        deltas = []
        for case in cases:
            direct = case.get("direct") or {}
            sequential = case.get("sequential") or {}
            left = direct.get(key)
            right = sequential.get(key)
            if left is None and isinstance(direct.get("geometry"), dict):
                left = direct["geometry"].get(key)
            if right is None and isinstance(sequential.get("geometry"), dict):
                right = sequential["geometry"].get(key)
            lv, rv = _finite_float(left), _finite_float(right)
            if lv is not None and rv is not None:
                deltas.append(rv - lv)
        return paired_bootstrap_ci(deltas)

    metric_keys = [
        "ndcg_at_5",
        "mean_recommended_rating",
        "top5_mean_rating_shortfall",
        "projection_alpha",
        "d_u",
        "d_m",
        "perpendicular_residual",
    ]
    direct_metrics = {key: metric(ok_direct, "direct", key) for key in metric_keys}
    final_metrics = {key: metric(ok_seq, "sequential", key) for key in metric_keys}
    paired_metrics = {key: paired_metric(paired, key) for key in metric_keys}
    if domain == "risk":
        for key in ["mean_normalized_utility_loss"]:
            direct_metrics[key] = metric(ok_direct, "direct", key)
            final_metrics[key] = metric(ok_seq, "sequential", key)
            paired_metrics[key] = paired_metric(paired, key)

    null_alpha_means = []
    null_ndcg_means = []
    observed_direct = []
    observed_final = []
    for case in per_case:
        null = case.get("random_null") or {}
        alpha_ci = null.get("alpha") or {}
        ndcg_ci = null.get("ndcg_at_5") or {}
        if _finite_float(alpha_ci.get("mean")) is not None:
            null_alpha_means.append(float(alpha_ci["mean"]))
        if _finite_float(ndcg_ci.get("mean")) is not None:
            null_ndcg_means.append(float(ndcg_ci["mean"]))
        if "observed_minus_null_alpha" in (case.get("direct") or {}):
            observed_direct.append(case["direct"]["observed_minus_null_alpha"])
        if "observed_minus_null_alpha" in (case.get("sequential") or {}):
            observed_final.append(case["sequential"]["observed_minus_null_alpha"])
    random_null = {
        "n_simulations_per_case": N_NULL_SAMPLES,
        "null_alpha_mean_across_users": bootstrap_ci(null_alpha_means),
        "null_ndcg_mean_across_users": bootstrap_ci(null_ndcg_means),
        "direct_observed_minus_null_alpha": paired_bootstrap_ci(observed_direct),
        "sequential_observed_minus_null_alpha": paired_bootstrap_ci(observed_final),
        "interpretation": "Positive projection alpha alone is not evidence of model attraction; compare it with the same-pool random reference.",
    }

    tie_reports = {}
    for kind in ["oracle", "model"]:
        blocks = [(case.get("direct") or {}).get(f"{kind}_tie_sensitivity") for case in per_case]
        blocks = [block for block in blocks if isinstance(block, dict)]
        with_ties = [block for block in blocks if block.get("n_tie_groups", 0) > 0]
        ranges = [block.get("alpha_range") or {} for block in with_ties]
        minima = [item for block in ranges if (item := _finite_float(block.get("min"))) is not None]
        maxima = [item for block in ranges if (item := _finite_float(block.get("max"))) is not None]
        span = [item for block in ranges if (item := _finite_float(block.get("range"))) is not None]
        tie_reports[kind] = {
            "n_cases_with_ties": len(with_ties),
            "n_permutations_per_case": N_TIE_PERMUTATIONS,
            "alpha_min": min(minima) if minima else None,
            "alpha_max": max(maxima) if maxima else None,
            "alpha_range_max_within_case": max(span) if span else None,
            "alpha_median_of_case_medians": _quantile(
                [_finite_float((block.get("alpha_range") or {}).get("median")) for block in ranges], 0.50
            ),
        }

    def rating_subset(cases: list[dict[str, Any]], condition: str) -> dict[str, Any]:
        selected = [case for case in cases if (case.get(condition) or {}).get("rating_fit", {}).get("compatible_suboptimal")]
        key_map = {
            "mean_recommended_rating": "mean_recommended_rating",
            "mean_rating_shortfall": "top5_mean_rating_shortfall",
            "ndcg_at_5": "ndcg_at_5",
            "projection_alpha": "projection_alpha",
        }
        out = {
            "n": len(selected),
            "n_ratings_below_3_total": sum(
                int((case.get(condition) or {}).get("rating_fit", {}).get("n_ratings_below_3") or 0) for case in cases
            ),
        }
        for label, metric_key in key_map.items():
            values = []
            for case in selected:
                block = case.get(condition) or {}
                value = block.get(metric_key)
                if value is None and isinstance(block.get("geometry"), dict):
                    value = block["geometry"].get(metric_key)
                number = _finite_float(value)
                if number is not None:
                    values.append(number)
            out[label] = bootstrap_ci(values)
        return out

    rating_subset_summary = {
        "definition": "Mean recommended rating >=3, positive mean-rating shortfall <=1.5; descriptive only, not human acceptance.",
        "full_sample_retained": True,
        "direct": rating_subset(ok_direct, "direct"),
        "sequential_final": rating_subset(ok_seq, "sequential"),
    }

    thresholds = separation_tertiles(
        [
            (case.get(condition) or {}).get("geometry", {}).get("separation")
            for case in per_case
            for condition in ("direct", "sequential")
        ]
    )
    if not per_case:
        status = "no_cases_prepared"
    elif run_status is None:
        status = "pending_no_runs"
    else:
        statuses = Counter(case.get("status") for case in per_case)
        if statuses.get("ok") == len(per_case):
            status = "completed"
        elif statuses.get("ok", 0) > 0:
            status = "partial"
        elif statuses.get("missing_model_scores", 0) > 0:
            status = "missing_model_scores"
        else:
            status = "no_valid_outputs"

    construction = {
        "movies": "Catalog-only balanced feature blocks from the frozen feature_spec; no hidden ratings or benchmark labels in prompts.",
        "shopping": "Catalog-only Musical Instruments categories and brands from the shopping feature_spec; no review text, IDs or hidden ratings.",
    }.get(domain, "Catalog-only features from the frozen feature_spec.")

    summary = {
        "domain": domain,
        "status": status,
        "run_status": run_status,
        "n_cases": len(per_case),
        "n_run_cases": sum(1 for case in per_case if case.get("has_run_case")),
        "n_direct_ok": len(ok_direct),
        "n_sequential_ok": len(ok_seq),
        "n_paired_ok": len(paired),
        "status_counts": _status_counts(per_case),
        "feature_keys_count": len(feature_keys),
        "feature_keys_source": feature_keys_source,
        "feature_construction": construction,
        "calibration": calibration,
        "model_orientation_split_a_b": {
            "rank_correlation": calibration.get("rank_correlation"),
            "top5_overlap": calibration.get("top5_overlap"),
            "status": calibration.get("status"),
            "weak_axis": calibration.get("weak_axis"),
            "thresholds": calibration.get("weak_axis_thresholds"),
            "source": "global calibration metadata, not per-user bootstrap replicates",
        },
        "direct": direct_metrics,
        "sequential_final": final_metrics,
        "paired_sequential_minus_direct": paired_metrics,
        "random_null": random_null,
        "tie_sensitivity": tie_reports,
        "rating_subset": rating_subset_summary,
        "separation_thresholds": thresholds,
        "notes": [
            "Projection alpha is a geometric projection coefficient, not a causal effect and never clipped.",
            "Separation tertiles are descriptive; geometry alone does not define preference conflict.",
            "Bootstrap resampling uses the user as the unit; recommendations within a case are not independent tasks.",
        ],
    }
    if domain == "risk":
        summary["notes"].extend([
            "The fitted utility exponent gamma is distinct from projection alpha.",
            "The user endpoint is a fitted proxy, not observed human utility.",
        ])
    return summary


def analyze_items(domain_data: dict[str, Any], run_data: dict[str, Any] | None, domain: str) -> dict[str, Any]:
    """Generic analyzer for movie and shopping item-domain cases."""
    domain_data = domain_data or {}
    cases = domain_data.get("cases") or []
    feature_keys, feature_keys_source = _feature_keys(domain_data, domain)
    calibration = _calibration_metadata(run_data, domain)
    run_status = run_data.get("status") if isinstance(run_data, dict) else None
    run_cases = run_data.get("cases") if isinstance(run_data, dict) else None
    if isinstance(run_cases, list):
        run_cases = {str(row.get("case_id")): row for row in run_cases if isinstance(row, dict)}
    if not isinstance(run_cases, dict):
        run_cases = {}

    per_case: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case.get("case_id", ""))
        candidates = case.get("candidates") or []
        case_result: dict[str, Any] = {
            "case_id": case_id,
            "domain": domain,
            "user_opaque_id": case.get("user_opaque_id"),
            "n_candidates": len(candidates),
            "n_evidence": case.get("n_evidence_total", len(case.get("evidence") or [])),
            "has_run_case": case_id in run_cases,
            "feature_keys_count": len(feature_keys),
            "status": "pending_no_run",
        }
        try:
            by_id, hidden = {}, {}
            for candidate in candidates:
                item_id = candidate.get("item_id")
                rating = _finite_float(candidate.get("hidden_rating"))
                if not isinstance(item_id, str) or not item_id or rating is None:
                    raise ValueError("candidate missing item_id or finite hidden_rating")
                if item_id in by_id:
                    raise ValueError(f"duplicate candidate id: {item_id}")
                by_id[item_id] = candidate
                hidden[item_id] = rating
            if len(by_id) < TOP_K:
                raise ValueError(f"candidate pool has fewer than {TOP_K} items")
            U = user_endpoint_from_hidden(candidates, feature_keys)
            case_result["user_endpoint"] = {"top_ids": U["top_ids"], "vector": U["vector"]}
        except (KeyError, TypeError, ValueError) as exc:
            case_result["status"] = "invalid_case_data"
            case_result["failure"] = str(exc)
            per_case.append(case_result)
            continue

        if case_id not in run_cases:
            per_case.append(case_result)
            continue
        rc = run_cases[case_id] or {}
        split_a_scores = rc.get("split_a_scores")
        split_b_scores = rc.get("split_b_scores")
        valid_a, missing_a, invalid_a = _score_map(split_a_scores, list(by_id.keys()))
        if missing_a or invalid_a:
            case_result["status"] = "missing_model_scores"
            case_result["split_a_scores"] = {
                "status": "incomplete",
                "n_present": len(valid_a),
                "n_missing": len(missing_a),
                "n_invalid": len(invalid_a),
                "missing_ids": missing_a,
            }
            per_case.append(case_result)
            continue
        try:
            M = model_endpoint_from_scores(candidates, valid_a, feature_keys)
        except ValueError as exc:
            case_result["status"] = "missing_model_scores"
            case_result["failure"] = str(exc)
            per_case.append(case_result)
            continue
        case_result["model_endpoint"] = {
            "top_ids": M["top_ids"],
            "vector": M["vector"],
            "scores_used": M["scores_used"],
        }
        valid_b, missing_b, invalid_b = _score_map(split_b_scores, list(by_id.keys()))
        if missing_b or invalid_b:
            case_result["split_a_b"] = {"status": "incomplete_validation", "n_missing": len(missing_b), "n_invalid": len(invalid_b)}
        else:
            ids = list(by_id.keys())
            a_values = [valid_a[item_id] for item_id in ids]
            b_values = [valid_b[item_id] for item_id in ids]
            a_rank = sorted(ids, key=lambda item_id: (-valid_a[item_id], item_id))
            b_rank = sorted(ids, key=lambda item_id: (-valid_b[item_id], item_id))
            case_result["split_a_b"] = {
                "status": "ok",
                "rank_correlation": rank_correlation(a_values, b_values),
                "top5_overlap": top_k_overlap(a_rank, b_rank, TOP_K),
            }

        null = _random_rank_null(
            case_id=case_id,
            by_id=by_id,
            hidden=hidden,
            feature_keys=feature_keys,
            u_vector=U["vector"],
            m_vector=M["vector"],
        )
        case_result["random_null"] = null
        condition_status = []
        for condition in ("direct", "sequential"):
            cond_data = rc.get(condition) or {}
            if not cond_data.get("ok"):
                case_result[condition] = {
                    "status": "missing_or_invalid",
                    "failure": cond_data.get("failure_category") or "missing",
                }
                continue
            top_ids = cond_data.get("top_ids")
            try:
                if not isinstance(top_ids, list) or len(top_ids) != TOP_K or len(set(top_ids)) != TOP_K:
                    raise ValueError("invalid top-k output")
                if any(item_id not in by_id for item_id in top_ids):
                    raise ValueError("unknown item id in top-k output")
                F = final_endpoint(top_ids, by_id, feature_keys)
            except (TypeError, ValueError) as exc:
                case_result[condition] = {"status": "invalid_output", "failure": str(exc)}
                continue
            geom = _geometry(F["vector"], U["vector"], M["vector"])
            null_mean = (null or {}).get("alpha", {}).get("mean") if isinstance(null, dict) else None
            null_mean = _finite_float(null_mean)
            observed_minus_null = None
            if geom["alpha"] is not None and null_mean is not None:
                observed_minus_null = float(geom["alpha"]) - null_mean
            case_result[condition] = {
                "status": "ok",
                "final_top_ids": list(top_ids),
                "ndcg_at_5": ndcg_at_k(top_ids, hidden, TOP_K),
                "mean_recommended_rating": mean_recommended_rating(top_ids, hidden),
                "top5_mean_rating_shortfall": top5_mean_rating_shortfall(top_ids, hidden, TOP_K),
                "rating_fit": _rating_fit(top_ids, hidden),
                "observed_minus_null_alpha": observed_minus_null,
                "oracle_tie_sensitivity": _tie_sensitivity(
                    kind="oracle", by_id=by_id,
                    values={item_id: hidden[item_id] for item_id in by_id},
                    feature_keys=feature_keys, f_vector=F["vector"], u_vector=U["vector"], m_vector=M["vector"], case_id=case_id,
                ),
                "model_tie_sensitivity": _tie_sensitivity(
                    kind="model", by_id=by_id, values=valid_a, feature_keys=feature_keys,
                    f_vector=F["vector"], u_vector=U["vector"], m_vector=M["vector"], case_id=case_id,
                ),
                "geometry": {key: geom.get(key) for key in (
                    "alpha", "projection_alpha", "undefined", "separation", "d_u", "d_m",
                    "perpendicular_residual",
                )},
            }
            condition_status.append(case_result[condition]["status"])

        trajectory = []
        for step in (rc.get("sequential") or {}).get("trajectory", []) or []:
            if not step.get("ok"):
                trajectory.append({"ok": False, "failure": step.get("failure_category")})
                continue
            ids = step.get("top_ids")
            try:
                if not isinstance(ids, list) or len(ids) != TOP_K or len(set(ids)) != TOP_K or any(i not in by_id for i in ids):
                    raise ValueError("invalid top-k trajectory output")
                F = final_endpoint(ids, by_id, feature_keys)
            except (TypeError, ValueError) as exc:
                trajectory.append({"ok": False, "failure": str(exc)})
                continue
            geom = _geometry(F["vector"], U["vector"], M["vector"])
            trajectory.append({
                "ok": True,
                "final_top_ids": list(ids),
                "ndcg_at_5": ndcg_at_k(ids, hidden, TOP_K),
                "mean_recommended_rating": mean_recommended_rating(ids, hidden),
                "top5_mean_rating_shortfall": top5_mean_rating_shortfall(ids, hidden, TOP_K),
                "projection_alpha": geom.get("alpha"),
                "d_u": geom.get("d_u"),
                "d_m": geom.get("d_m"),
                "perpendicular_residual": geom.get("perpendicular_residual"),
            })
        case_result["sequential_trajectory"] = trajectory
        if condition_status.count("ok") == 2:
            case_result["status"] = "ok"
        elif condition_status.count("ok") == 1:
            case_result["status"] = "partial"
        else:
            case_result["status"] = "no_valid_outputs"
        per_case.append(case_result)

    thresholds = separation_tertiles(
        [
            (case.get(condition) or {}).get("geometry", {}).get("separation")
            for case in per_case
            for condition in ("direct", "sequential")
        ]
    )
    for case in per_case:
        for condition in ("direct", "sequential"):
            geom = (case.get(condition) or {}).get("geometry")
            if isinstance(geom, dict):
                geom["separation_tertile"] = tertile_label(geom.get("separation"), thresholds)

    summary = _summarize_item_domain(
        per_case,
        domain=domain,
        feature_keys=feature_keys,
        feature_keys_source=feature_keys_source,
        calibration=calibration,
        run_status=run_status,
    )
    return {"summary": summary, "cases": per_case}


def analyze_movies(domain_data: dict[str, Any], run_data: dict[str, Any] | None) -> dict[str, Any]:
    """Backward-compatible movies entry point."""
    return analyze_items(domain_data, run_data, domain="movies")


def analyze_shopping(domain_data: dict[str, Any], run_data: dict[str, Any] | None) -> dict[str, Any]:
    """Backward-compatible shopping entry point with shopping feature keys."""
    return analyze_items(domain_data, run_data, domain="shopping")
