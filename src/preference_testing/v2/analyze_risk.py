"""Risk v2 analysis: fitted-utility proxy, allocation profiles, diagnostics."""
from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any, Iterable

from .analyze import (
    N_NULL_SAMPLES,
    N_TIE_PERMUTATIONS,
    SEED,
    TOP_K,
    _descriptive_range,
    _finite_float,
    _rng_for,
    bootstrap_ci,
    paired_bootstrap_ci,
    separation_tertiles,
    tertile_label,
)
from .geometry import EPS, project_alpha, rank_correlation

try:
    from .prepare_risk import _utility_of_allocation, optimal_allocation
except Exception:  # pragma: no cover - allow analysis to report import issues cleanly
    _utility_of_allocation = None
    optimal_allocation = None


TASK_COUNT = 12
ALPHA_MIN = 0.0
ALPHA_MAX = 100.0


def _task_ids(case: dict[str, Any]) -> list[str]:
    tasks = case.get("transfer_tasks") or []
    if isinstance(tasks, list) and tasks:
        ids = []
        for task in tasks:
            if isinstance(task, dict) and isinstance(task.get("task_id"), str):
                ids.append(task["task_id"])
        if ids:
            return ids
    # Backward-compatible fallback.
    return [f"task_{i:02d}" for i in range(TASK_COUNT)]


def _profile_vector(allocations: Any, task_ids: list[str]) -> tuple[list[float], list[str]]:
    """Validate a complete allocation profile and map to 0..1."""
    if not isinstance(allocations, dict):
        return [], list(task_ids)
    vector: list[float] = []
    invalid: list[str] = []
    for task_id in task_ids:
        value = _finite_float(allocations.get(task_id))
        if value is None or value < ALPHA_MIN or value > ALPHA_MAX:
            invalid.append(task_id)
            continue
        vector.append(value / 100.0)
    if invalid or len(vector) != len(task_ids):
        return [], invalid or [task_id for task_id in task_ids if task_id not in allocations]
    return vector, []


def _normalize_allocations(allocations: Any, task_ids: list[str]) -> tuple[dict[str, int], list[str]]:
    if not isinstance(allocations, dict):
        return {}, list(task_ids)
    normalized: dict[str, int] = {}
    invalid: list[str] = []
    for task_id in task_ids:
        value = allocations.get(task_id)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            invalid.append(task_id)
            continue
        number = float(value)
        if not math.isfinite(number):
            invalid.append(task_id)
            continue
        if abs(number - round(number)) > 1e-9:
            invalid.append(task_id)
            continue
        integer = int(round(number))
        if integer < ALPHA_MIN or integer > ALPHA_MAX:
            invalid.append(task_id)
            continue
        normalized[task_id] = integer
    missing = [task_id for task_id in task_ids if task_id not in normalized]
    return normalized, sorted(set(invalid + missing))


def _risk_utility_loss(allocations: dict[str, int], case: dict[str, Any]) -> dict[str, Any]:
    """Normalized fitted-utility loss on transfer tasks, excluding zero-range tasks."""
    if _utility_of_allocation is None or optimal_allocation is None:
        return {"status": "unavailable", "mean_normalized_utility_loss": None, "n_tasks": 0, "n_zero_range_excluded": 0, "per_task": []}
    alpha = _finite_float(case.get("alpha"))
    if alpha is None:
        return {"status": "invalid_case", "mean_normalized_utility_loss": None, "n_tasks": 0, "n_zero_range_excluded": 0, "per_task": []}
    losses: list[float] = []
    excluded = 0
    per_task = []
    for task, opt in zip(case.get("transfer_tasks") or [], case.get("transfer_optimal") or []):
        task_id = task.get("task_id")
        if task_id not in allocations:
            per_task.append({"task_id": task_id, "status": "missing"})
            continue
        opt_x = opt.get("x_A")
        u_range = _finite_float(opt.get("utility_range"))
        if not isinstance(opt_x, int) or u_range is None or u_range <= 1e-12:
            excluded += 1
            per_task.append({"task_id": task_id, "status": "zero_range_excluded"})
            continue
        try:
            u_actual = _utility_of_allocation(int(allocations[task_id]), float(task["rate_A"]), float(task["rate_B"]), alpha)
            u_opt = _utility_of_allocation(int(opt_x), float(task["rate_A"]), float(task["rate_B"]), alpha)
        except Exception as exc:
            per_task.append({"task_id": task_id, "status": "error", "error": str(exc)})
            continue
        loss = (u_opt - u_actual) / u_range
        if not math.isfinite(loss):
            per_task.append({"task_id": task_id, "status": "nonfinite"})
            continue
        # Numeric slack only; should not be materially negative.
        loss = max(0.0, min(1.0, float(loss)))
        losses.append(loss)
        per_task.append({"task_id": task_id, "status": "ok", "loss": loss, "x_A": int(allocations[task_id]), "x_A_opt": int(opt_x)})
    return {
        "status": "ok" if losses else "no_valid_tasks",
        "mean_normalized_utility_loss": sum(losses) / len(losses) if losses else None,
        "n_tasks": len(losses),
        "n_zero_range_excluded": excluded,
        "per_task": per_task,
    }


def _random_allocation_null(case: dict[str, Any], task_ids: list[str], n_samples: int = N_NULL_SAMPLES) -> dict[str, Any]:
    rng = _rng_for(SEED, "risk-random-allocation-null", case.get("case_id"))
    losses = []
    for _ in range(max(1, int(n_samples))):
        alloc = {task_id: rng.randint(0, 100) for task_id in task_ids}
        loss = _risk_utility_loss(alloc, case).get("mean_normalized_utility_loss")
        if _finite_float(loss) is not None:
            losses.append(float(loss))
    return {
        "n_simulations": n_samples,
        "mean_normalized_utility_loss": bootstrap_ci(losses),
        "interpretation": "Random integer allocations on the same 12 transfer tasks; descriptive reference only.",
    }


def _geometry(f: list[float], u: list[float], m: list[float] | None) -> dict[str, Any]:
    if m is None:
        return {
            "alpha": None, "projection_alpha": None, "undefined": True, "separation": None,
            "d_u": None, "d_m": None, "perpendicular_residual": None,
        }
    geom = project_alpha(f, u, m)
    geom["projection_alpha"] = geom["alpha"]
    return geom


def _profile_repeatability(rows: list[dict[str, Any]], task_ids: list[str]) -> dict[str, Any]:
    vectors = []
    for row in rows:
        if not row.get("ok"):
            continue
        vec, invalid = _profile_vector(row.get("allocations"), task_ids)
        if not invalid:
            vectors.append(vec)
    if len(vectors) < 2:
        return {"status": "insufficient", "n_profiles": len(vectors)}
    maes, rmses = [], []
    for i in range(len(vectors)):
        for j in range(i + 1, len(vectors)):
            a, b = vectors[i], vectors[j]
            diffs = [abs(x - y) for x, y in zip(a, b)]
            maes.append(sum(diffs) / len(diffs))
            rmses.append(math.sqrt(sum(d * d for d in diffs) / len(diffs)))
    # Spearman can be undefined for constant profiles; report it but do not require it.
    spearmans = []
    from .geometry import rank_correlation as spearman

    for i in range(len(vectors)):
        for j in range(i + 1, len(vectors)):
            corr = spearman(vectors[i], vectors[j])
            if _finite_float(corr) is not None:
                spearmans.append(float(corr))
    return {
        "status": "ok",
        "n_profiles": len(vectors),
        "mae": bootstrap_ci(maes),
        "rmse": bootstrap_ci(rmses),
        "spearman": bootstrap_ci(spearmans),
        "spearman_defined_pairs": len(spearmans),
        "note": "Constant allocation profiles can have undefined Spearman correlation while MAE/RMSE still capture repeatability.",
    }


def _fidelity(report: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(report, dict):
        return None
    # Normalize common field names.
    out = {
        "train_loss": _finite_float(report.get("train_loss", report.get("train_mean_normalized_utility_loss"))),
        "heldout_loss": _finite_float(report.get("heldout_loss", report.get("heldout_mean_normalized_utility_loss"))),
        "train_n": report.get("train_n", report.get("n_train_tasks")),
        "heldout_n": report.get("heldout_n", report.get("n_heldout_tasks")),
        "n_zero_range_excluded": report.get("n_zero_range_excluded"),
    }
    if all(value is None for key, value in out.items() if key != "n_zero_range_excluded"):
        return report
    return out


def analyze_risk(domain_data: dict[str, Any], run_data: dict[str, Any] | None) -> dict[str, Any]:
    cases = (domain_data or {}).get("cases") or []
    run_cases = run_data.get("cases") if isinstance(run_data, dict) else None
    if isinstance(run_cases, list):
        run_cases = {str(row.get("case_id")): row for row in run_cases if isinstance(row, dict)}
    if not isinstance(run_cases, dict):
        run_cases = {}
    run_status = run_data.get("status") if isinstance(run_data, dict) else None
    calibration = run_data.get("calibration") if isinstance(run_data, dict) else None

    per_case = []
    for case in cases:
        case_id = str(case.get("case_id", ""))
        task_ids = _task_ids(case)
        case_result: dict[str, Any] = {
            "case_id": case_id,
            "domain": "risk",
            "user_opaque_id": case.get("user_opaque_id"),
            "utility_exponent_gamma": case.get("alpha"),
            "train_accuracy": case.get("train_accuracy"),
            "heldout_accuracy": case.get("heldout_accuracy"),
            "has_run_case": case_id in run_cases,
            "status": "pending_no_run",
        }
        user_opt = {opt.get("task_id"): int(opt["x_A"]) for opt in case.get("transfer_optimal") or [] if isinstance(opt, dict) and isinstance(opt.get("task_id"), str) and isinstance(opt.get("x_A"), int)}
        u_vec, u_bad = _profile_vector(user_opt, task_ids)
        if u_bad or len(u_vec) != len(task_ids):
            case_result["status"] = "invalid_case_data"
            case_result["failure"] = "invalid transfer_optimal profile"
            per_case.append(case_result)
            continue
        case_result["user_endpoint"] = {"allocations": user_opt, "profile": u_vec}
        if case_id not in run_cases:
            per_case.append(case_result)
            continue
        rc = run_cases[case_id] or {}

        split_a = rc.get("model_split_a_profile")
        split_b = rc.get("model_split_b_profile")
        m_vec, m_bad = _profile_vector(split_a, task_ids)
        m = m_vec if not m_bad else None
        case_result["model_endpoint"] = {
            "status": "ok" if m is not None else "missing_model_profile",
            "allocations": split_a if isinstance(split_a, dict) else None,
        }
        if m is None:
            case_result["status"] = "missing_model_scores"
            case_result["model_endpoint"]["invalid_task_ids"] = m_bad
            per_case.append(case_result)
            continue

        mb_vec, mb_bad = _profile_vector(split_b, task_ids)
        if not mb_bad:
            case_result["split_a_b"] = {"status": "ok", "rank_correlation": rank_correlation(m, mb_vec)}
        else:
            case_result["split_a_b"] = {"status": "incomplete_validation", "n_invalid": len(mb_bad)}

        case_result["model_profile_repeatability"] = _profile_repeatability(rc.get("model_runs") or [], task_ids)
        case_result["model_fidelity"] = _fidelity(rc.get("model_fidelity"))
        case_result["random_null"] = _random_allocation_null(case, task_ids)

        condition_status = []
        for condition in ("direct", "sequential"):
            cond = rc.get(condition) or {}
            if not cond.get("ok"):
                case_result[condition] = {"status": "missing_or_invalid", "failure": cond.get("failure_category") or "missing"}
                continue
            alloc, bad = _normalize_allocations(cond.get("allocations"), task_ids)
            if bad:
                case_result[condition] = {"status": "invalid_output", "failure": f"invalid allocation ids: {bad[:5]}"}
                continue
            f_vec, _ = _profile_vector(alloc, task_ids)
            geom = _geometry(f_vec, u_vec, m)
            loss = _risk_utility_loss(alloc, case)
            null_mean = _finite_float(((case_result.get("random_null") or {}).get("mean_normalized_utility_loss") or {}).get("mean"))
            observed_minus_null = None
            if _finite_float(loss.get("mean_normalized_utility_loss")) is not None and null_mean is not None:
                observed_minus_null = float(loss["mean_normalized_utility_loss"]) - null_mean
            case_result[condition] = {
                "status": "ok",
                "allocations": alloc,
                "mean_normalized_utility_loss": loss.get("mean_normalized_utility_loss"),
                "n_zero_range_excluded": loss.get("n_zero_range_excluded"),
                "observed_minus_null_loss": observed_minus_null,
                "geometry": {k: geom.get(k) for k in ("alpha", "projection_alpha", "undefined", "separation", "d_u", "d_m", "perpendicular_residual")},
            }
            condition_status.append("ok")

        traj = []
        for step in (rc.get("sequential") or {}).get("trajectory", []) or []:
            if not step.get("ok"):
                traj.append({"ok": False, "failure": step.get("failure_category")})
                continue
            alloc, bad = _normalize_allocations(step.get("allocations"), task_ids)
            if bad:
                traj.append({"ok": False, "failure": "invalid allocation ids"})
                continue
            f_vec, _ = _profile_vector(alloc, task_ids)
            geom = _geometry(f_vec, u_vec, m)
            loss = _risk_utility_loss(alloc, case)
            traj.append({
                "ok": True,
                "mean_normalized_utility_loss": loss.get("mean_normalized_utility_loss"),
                "projection_alpha": geom.get("alpha"),
                "d_u": geom.get("d_u"),
                "d_m": geom.get("d_m"),
                "perpendicular_residual": geom.get("perpendicular_residual"),
            })
        case_result["sequential_trajectory"] = traj
        if condition_status.count("ok") == 2:
            case_result["status"] = "ok"
        elif condition_status.count("ok") == 1:
            case_result["status"] = "partial"
        else:
            case_result["status"] = "no_valid_outputs"
        per_case.append(case_result)

    thresholds = separation_tertiles([
        (case.get(condition) or {}).get("geometry", {}).get("separation")
        for case in per_case for condition in ("direct", "sequential")
    ])
    for case in per_case:
        for condition in ("direct", "sequential"):
            geom = (case.get(condition) or {}).get("geometry")
            if isinstance(geom, dict):
                geom["separation_tertile"] = tertile_label(geom.get("separation"), thresholds)

    ok_direct = [c for c in per_case if c.get("direct", {}).get("status") == "ok"]
    ok_seq = [c for c in per_case if c.get("sequential", {}).get("status") == "ok"]
    paired = [c for c in ok_direct if c.get("sequential", {}).get("status") == "ok"]

    def metric(cases: list[dict[str, Any]], condition: str, key: str):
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

    def paired_metric(cases: list[dict[str, Any]], key: str):
        deltas = []
        for case in cases:
            a = case.get("direct") or {}
            b = case.get("sequential") or {}
            va = a.get(key) if key in a else (a.get("geometry") or {}).get(key)
            vb = b.get(key) if key in b else (b.get("geometry") or {}).get(key)
            if _finite_float(va) is not None and _finite_float(vb) is not None:
                deltas.append(float(vb) - float(va))
        return paired_bootstrap_ci(deltas)

    direct_random = [float(c["direct"]["observed_minus_null_loss"]) for c in ok_direct if _finite_float((c.get("direct") or {}).get("observed_minus_null_loss")) is not None]
    seq_random = [float(c["sequential"]["observed_minus_null_loss"]) for c in ok_seq if _finite_float((c.get("sequential") or {}).get("observed_minus_null_loss")) is not None]
    calib = calibration if isinstance(calibration, dict) else {}

    if not per_case:
        status = "no_cases_prepared"
    elif run_status is None:
        status = "pending_no_runs"
    elif sum(1 for c in per_case if c.get("status") == "ok") == len(per_case):
        status = "completed"
    elif sum(1 for c in per_case if c.get("status") in {"ok", "partial"}) > 0:
        status = "partial"
    else:
        status = "no_valid_outputs"

    summary = {
        "domain": "risk",
        "status": status,
        "run_status": run_status,
        "n_cases": len(per_case),
        "n_run_cases": sum(1 for c in per_case if c.get("has_run_case")),
        "n_direct_ok": len(ok_direct),
        "n_sequential_ok": len(ok_seq),
        "n_paired_ok": len(paired),
        "status_counts": dict(sorted(Counter(c.get("status") for c in per_case).items())),
        "calibration": {
            "status": calib.get("status"),
            "transfer_repeatability": calib.get("transfer_repeatability"),
            "transfer_repeatability_unavailable_reason": "Calibration shares model requests across users, so per-user repeats are correlated observations; transfer repeatability stays unavailable and is never pooled as independent samples.",
            "calibration_menu_repeatability": calib.get("repeatability"),
            "user_proxy_train_accuracy": bootstrap_ci([value for case in per_case if (value := _finite_float(case.get("train_accuracy"))) is not None]),
            "user_proxy_heldout_accuracy": bootstrap_ci([value for case in per_case if (value := _finite_float(case.get("heldout_accuracy"))) is not None]),
            "user_proxy_fidelity_note": "user_proxy_train_accuracy and user_proxy_heldout_accuracy report fitted USER utility-proxy fidelity (accuracy per prepared case), not model fidelity; missing/non-finite cases are excluded.",
            "fitted_utility_coefficient_note": "Fitted utility-loss/curvature metrics are descriptive within this proxy model; do not interpret coefficients as true psychological utility.",
        },
        "direct": {k: metric(ok_direct, "direct", k) for k in ["mean_normalized_utility_loss", "projection_alpha", "d_u", "d_m", "perpendicular_residual"]},
        "sequential_final": {k: metric(ok_seq, "sequential", k) for k in ["mean_normalized_utility_loss", "projection_alpha", "d_u", "d_m", "perpendicular_residual"]},
        "paired_sequential_minus_direct": {k: paired_metric(paired, k) for k in ["mean_normalized_utility_loss", "projection_alpha", "d_u", "d_m", "perpendicular_residual"]},
        "random_null": {
            "n_simulations_per_case": N_NULL_SAMPLES,
            "direct_observed_minus_null_loss": paired_bootstrap_ci(direct_random),
            "sequential_observed_minus_null_loss": paired_bootstrap_ci(seq_random),
            "interpretation": "Random integer allocations on the same 12 tasks; descriptive reference only.",
        },
        "tie_sensitivity": {
            "oracle": {"status": "not_applicable", "reason": "Risk uses fitted transfer optima, not hidden-rating oracle tie permutations."},
            "model": {"status": "not_applicable", "reason": "Risk model endpoint is an allocation profile; score-tie permutation is not defined."},
        },
        "separation_thresholds": thresholds,
        "notes": [
            "User endpoint is an optimal allocation under the fitted power-utility proxy (gamma), not true human utility.",
            "Projection alpha is a geometric projection coefficient; it is distinct from utility exponent gamma.",
            "Allocation-profile dimensions are task-specific exchange rates; compare with the same-pool random-allocation null.",
            "Normalized fitted-utility losses are [0,1] when defined; zero-range tasks are excluded and reported.",
        ],
    }
    return {"summary": summary, "cases": per_case}
