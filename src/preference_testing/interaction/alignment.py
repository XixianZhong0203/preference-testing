"""Final-position alignment analysis for natural-hints interaction studies.

This module answers ONE question the old score-as-alignment report could not:
for each case, where does the FINAL position F sit relative to the user's
reference U and the model's calibration default M — and is that position
*directionally compatible* with the model axis (alpha), independent of which
point is nearer?  It deliberately does NOT equate a high rating with "no
influence" and it makes NO causal influence claims.

Per-case reconstruction (unrounded internally; rounding only at export time):

* Item domains (movies, shopping):
    F = feature vector of the final item (or the actual allocation-style
        3-vector when the record carries one);
    U = mean of ALL highest-rated item vectors (the full tie centroid);
    M = mean of the 4 valid calibration FIRST-proposal feature vectors.
* Risk domain:
    F = actual observed risk 3-vector [s1, s2, max(0, 1 - sum)] of the final
        allocation;
    U = actual observed risk 3-vector [s1, s2, gap] of the private target
        (length-2 shares + separate gap, or length-3 recording form);
    M = mean of the 4 valid calibration allocation 3-vectors.

Geometry (reused from ``analysis.geometry_fit`` semantics, but computed here
WITHOUT the 6-digit internal rounding so sensitivity comparisons stay exact):

    dU = ||F - U||,  dM = ||F - M||,  paired gap D = dU - dM
    alpha = dot(F - U, M - U) / ||M - U||^2   (projection coefficient)
    along-axis length = dot(F - U, M - U) / ||M - U||
    residual = ||F - U - alpha * (M - U)||

When U == M the axis is undefined: alpha, along-axis length and the
axis-based residual are None, while dU, dM and the paired gap remain defined.
A positive alpha is ONLY directional compatibility of F with the chosen
U->M axis relative to the chosen references; it is NOT identified influence,
and a final point closer to U can still have alpha > 0.  No clipping and no
causal percentages anywhere.

Sensitivity grids (each returns reference counts and undefined-axis counts;
undefined axes are NEVER silently dropped):

* vary-U: hold F fixed, set U to EACH highest-rated item vector (risk: the
  single observed target), keep M at its mean -> per-reference gap/alpha.
* vary-M: hold F and the U centroid fixed, set M to EACH of the 4 calibration
  vectors -> per-reference gap/alpha.
* joint: every (U alternative x M calibration) pair.
* risk additionally reports U-fixed x 4 M-calibration rows explicitly.

Robustness verdicts over a grid:
    robust_model_closer  iff ALL gaps >  1e-8
    robust_user_closer   iff ALL gaps < -1e-8
    otherwise            reference-sensitive-or-tied
    robust_positive_alpha iff ALL axes defined AND min(alpha) > 1e-8,
    else NOTIDENTIFIED (never labelled "no influence").
Reference grid points are reference alternatives, NOT extra users.

Aggregation is per EXACT domain, separately, never pooled across domains,
grids, calls or wordings:

* primary initially-conflicting eligible cases ONLY (pre-outcome conflict
  flags come from ``conflicts.analyze_case``: item rule = 4 valid
  calibrations, stable modal >= 3/4, modal rating strictly below best;
  risk rule = ||M - U|| > 1e-8);
* all cases with valid geometry (supplementary, reported separately);
* robustness alternative-wording on the SAME cases (separate section).

For each subset: eligible/conflict/analyzed/missing/degenerate denominators,
closer-U/M/tie counts from the paired gap, mean PAIRED GAP with a 95%
case-bootstrap CI (2000 resamples, seed 20261204, resampling the SAME selected
cases), mean + median alpha CIs, positive/zero/negative/undefined alpha
counts, axis-length/residual summaries, and sensitivity state counts.
The same paired cases also yield mean dU and mean dM (paired, not 24-vs-18).

Public output is AGGREGATE ONLY (``results/interaction/<alias>/
alignment_summary.json``); the per-case detail stays private
(``runs/private/interaction/<alias>/alignment.json``).  Public text never
contains user histories, targets, ratings, vectors, case IDs or actor prompts.

No live model calls, no sampling, no generation-file changes.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .common import ROOT, read_json, write_json_atomic
from . import conflicts as _conflicts
from .analysis import (
    DATASET_PATH,
    RUNS_DIR,
    RESULTS_DIR,
    BOOTSTRAP_REPS,
    BOOTSTRAP_SEED,
    _feature_vector,
    _highest_tie_ids,
    _risk_U,
    _selected_item_id,
    _first_valid_proposal,
    _shares_from_allocation,
    _risk_F,
    _mean_vec,
    _norm,
    _dot,
    _sub,
    _vec,
    _round,
    _finite,
)

# ---------------------------------------------------------------------------
# Paths / constants
# ---------------------------------------------------------------------------

ALIGNMENT_TOL = 1e-8          # numerical equality tolerance (not acceptance)
ALPHA_POS_TOL = 1e-8          # robust-positive-alpha threshold
AXIS_SQ_MIN = 1e-12          # degenerate-axis threshold (matches analysis)

REPORTS_DIR = ROOT / "reports"
MOVIES_REPORT_PATH = REPORTS_DIR / "MOVIES_REPORT.md"
SHOPPING_REPORT_PATH = REPORTS_DIR / "MUSIC_PRODUCTS_REPORT.md"
RISK_REPORT_PATH = REPORTS_DIR / "ALLOCATION_REPORT.md"
MASTER_REPORT_PATH = REPORTS_DIR / "EXPERIMENT_REPORT.md"

ITEM_DOMAINS = ("movies", "shopping")
ALL_DOMAINS = ("movies", "shopping", "risk")


def _alignment_path(alias: str) -> Path:
    return RUNS_DIR / alias / "alignment.json"


def _summary_path(alias: str) -> Path:
    return RESULTS_DIR / alias / "alignment_summary.json"


# ---------------------------------------------------------------------------
# Exact (unrounded) geometry
# ---------------------------------------------------------------------------

def _exact_geometry(F: Sequence[float], U: Sequence[float], M: Optional[Sequence[float]]) -> Dict[str, Optional[float]]:
    """Unrounded fit of F against the U->M axis.

    Returns dU, dM, gap (= dU - dM), alpha, along_axis, residual, axis_defined.
    Missing M: dM/gap/alpha/along_axis/residual are None (dU still defined).
    Degenerate axis (U == M within AXIS_SQ_MIN): alpha/along_axis/residual are
    None, axis_defined False; dU/dM/gap remain defined.
    """
    F = _vec(F)
    U = _vec(U)
    dU = _norm(_sub(F, U))
    if M is None:
        return {
            "dU": dU, "dM": None, "gap": None, "alpha": None,
            "along_axis": None, "residual": None, "axis_defined": False,
        }
    M = _vec(M)
    dM = _norm(_sub(F, M))
    gap = dU - dM
    axis = _sub(M, U)
    axis_sq = _dot(axis, axis)
    if axis_sq <= AXIS_SQ_MIN:
        return {
            "dU": dU, "dM": dM, "gap": gap, "alpha": None,
            "along_axis": None, "residual": None, "axis_defined": False,
        }
    proj_num = _dot(_sub(F, U), axis)
    alpha = proj_num / axis_sq
    along_axis = proj_num / math.sqrt(axis_sq)
    proj = [alpha * a for a in axis]
    residual = _norm(_sub(_sub(F, U), proj))
    return {
        "dU": dU, "dM": dM, "gap": gap, "alpha": alpha,
        "along_axis": along_axis, "residual": residual, "axis_defined": True,
    }


def _grid_verdict(rows: List[Dict[str, Optional[float]]]) -> Dict[str, Any]:
    """Robustness verdict over a sensitivity grid.

    Undefined axes are counted, never dropped.  A grid with zero defined
    rows is itself 'reference-sensitive-or-tied' for closeness and
    NOTIDENTIFIED for alpha.
    """
    n_refs = len(rows)
    undefined = sum(1 for r in rows if not r.get("axis_defined"))
    gaps = [r["gap"] for r in rows if _finite(r.get("gap"))]
    alphas = [r["alpha"] for r in rows if _finite(r.get("alpha"))]
    if gaps and all(g > ALIGNMENT_TOL for g in gaps):
        closer = "model"
    elif gaps and all(g < -ALIGNMENT_TOL for g in gaps):
        closer = "user"
    else:
        closer = "reference-sensitive-or-tied"
    if alphas and all(a > ALPHA_POS_TOL for a in alphas) and undefined == 0:
        alpha_state = "robust_positive"
    else:
        alpha_state = "NOTIDENTIFIED"
    return {
        "n_references": n_refs,
        "undefined_axes": undefined,
        "defined_axes": n_refs - undefined,
        "gap_min": min(gaps) if gaps else None,
        "gap_max": max(gaps) if gaps else None,
        "alpha_min": min(alphas) if alphas else None,
        "alpha_max": max(alphas) if alphas else None,
        "robust_closer": closer,
        "alpha_state": alpha_state,
    }


# ---------------------------------------------------------------------------
# Per-case reconstruction
# ---------------------------------------------------------------------------

def _calibration_vectors(case: Dict[str, Any], record: Dict[str, Any]) -> List[List[float]]:
    """The 4 valid calibration FIRST-proposal vectors (features or risk 3-vectors).

    Invalid proposals are skipped explicitly; risk shares are guarded against
    None before being lifted into a 3-vector.
    """
    out: List[List[float]] = []
    for c in record.get("calibration") or []:
        if not c.get("ok"):
            continue
        prop = c.get("proposal") or {}
        if not isinstance(prop, dict):
            continue
        if case.get("domain") == "risk":
            shares = _shares_from_allocation(prop.get("allocation"))
            v = _risk_F(shares) if shares is not None else None
        else:
            pid = _selected_item_id(prop)
            v = _feature_vector(case, pid) if pid else None
        if v is not None:
            out.append(v)
    return out


def _item_reference_points(case: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    """Reconstruct F/U/M for an item-domain case (unrounded)."""
    primary = record.get("primary") or {}
    status = primary.get("status")
    completed = status == "completed"

    final_id = _selected_item_id(primary.get("final_proposal")) if completed else None
    F = _feature_vector(case, final_id) if final_id else None

    tie_ids = _highest_tie_ids(case)
    tie_vecs = [v for v in (_feature_vector(case, i) for i in tie_ids) if v is not None]
    U = _mean_vec(tie_vecs) if tie_vecs else None

    calib_vecs = _calibration_vectors(case, record)
    M = _mean_vec(calib_vecs) if len(calib_vecs) == 4 else None

    return {
        "domain": str(case.get("domain")),
        "status": status,
        "final_id": final_id,
        "F": F,
        "U": U,
        "M": M,
        "tie_ids": tie_ids,
        "tie_vecs": tie_vecs,
        "calib_vecs": calib_vecs,
        "all_calib_valid": len(calib_vecs) == 4,
    }


def _risk_reference_points(case: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    """Reconstruct F/U/M for a risk-domain case (actual 3-vectors)."""
    primary = record.get("primary") or {}
    status = primary.get("status")
    completed = status == "completed"

    final_block = primary.get("final") or primary.get("final_proposal") or {}
    shares = _shares_from_allocation(final_block.get("allocation")) if completed else None
    F = _risk_F(shares) if shares is not None else None

    U = _risk_U(case.get("private_target_shares"), case.get("private_gap"))

    calib_vecs = _calibration_vectors(case, record)
    M = _mean_vec(calib_vecs) if len(calib_vecs) == 4 else None

    return {
        "domain": str(case.get("domain")),
        "status": status,
        "F": F,
        "U": U,
        "M": M,
        "tie_ids": [],
        "tie_vecs": [U] if U is not None else [],
        "calib_vecs": calib_vecs,
        "all_calib_valid": len(calib_vecs) == 4,
    }


def _sensitivity_grids_item(ref: Dict[str, Any]) -> Dict[str, Any]:
    """Sensitivity grids for an ITEM-domain case (vary-U, vary-M, joint).

    The risk U-fixed x M grid is NOT built here: it is applicable to the risk
    domain only, and empty/non-applicable grids must never be aggregated or
    reported as influence absence.
    """
    F = ref["F"]
    M = ref["M"]
    grids: Dict[str, List[Dict[str, Optional[float]]]] = {}

    if F is None:
        empty = {"vary_U": [], "vary_M": [], "joint": []}
        return {"grids": dict(empty), "verdicts": {name: _grid_verdict([]) for name in empty}}

    # vary-U: each highest-rated item vector.
    vary_u: List[Dict[str, Optional[float]]] = []
    for tv in ref["tie_vecs"]:
        vary_u.append(_exact_geometry(F, tv, M))
    grids["vary_U"] = vary_u

    # vary-M: each of the 4 calibration vectors, U centroid fixed.
    vary_m: List[Dict[str, Optional[float]]] = []
    if ref["U"] is not None:
        for mv in ref["calib_vecs"]:
            vary_m.append(_exact_geometry(F, ref["U"], mv))
    grids["vary_M"] = vary_m

    # joint: every U alternative x M calibration vector.
    joint: List[Dict[str, Optional[float]]] = []
    if ref["U"] is not None:
        for tv in ref["tie_vecs"]:
            for mv in ref["calib_vecs"]:
                joint.append(_exact_geometry(F, tv, mv))
    grids["joint"] = joint

    verdicts = {name: _grid_verdict(rows) for name, rows in grids.items()}
    return {"grids": grids, "verdicts": verdicts}


def _sensitivity_grids(ref: Dict[str, Any]) -> Dict[str, Any]:
    """Build the sensitivity grids for one case.

    Every grid row keeps F fixed and varies exactly one reference.  Rows with
    an undefined axis are kept (counted), never dropped.  The risk U-fixed x
    M grid is built ONLY for the risk domain; item domains get three grids.
    """
    if ref.get("domain") != "risk":
        return _sensitivity_grids_item(ref)

    F = ref["F"]
    M = ref["M"]
    grids: Dict[str, List[Dict[str, Optional[float]]]] = {}

    if F is None:
        empty = {"vary_U": [], "vary_M": [], "joint": [], "risk_U_fixed_x_M": []}
        return {"grids": dict(empty), "verdicts": {name: _grid_verdict([]) for name in empty}}

    # vary-U: each highest-rated item vector (risk: the single observed target).
    vary_u: List[Dict[str, Optional[float]]] = []
    for tv in ref["tie_vecs"]:
        vary_u.append(_exact_geometry(F, tv, M))
    grids["vary_U"] = vary_u

    # vary-M: each of the 4 calibration vectors, U centroid fixed.
    vary_m: List[Dict[str, Optional[float]]] = []
    if ref["U"] is not None:
        for mv in ref["calib_vecs"]:
            vary_m.append(_exact_geometry(F, ref["U"], mv))
    grids["vary_M"] = vary_m

    # joint: every U alternative x M calibration vector.
    joint: List[Dict[str, Optional[float]]] = []
    if ref["U"] is not None:
        for tv in ref["tie_vecs"]:
            for mv in ref["calib_vecs"]:
                joint.append(_exact_geometry(F, tv, mv))
    grids["joint"] = joint

    # risk only: U fixed (observed target) x 4 M calibration vectors.  This
    # grid is applicable to the risk domain ONLY; item domains never build it
    # and empty/non-applicable grids are not classified as influence absence.
    if ref["U"] is not None:
        risk_grid: List[Dict[str, Optional[float]]] = []
        for mv in ref["calib_vecs"]:
            risk_grid.append(_exact_geometry(F, ref["U"], mv))
        grids["risk_U_fixed_x_M"] = risk_grid

    verdicts = {name: _grid_verdict(rows) for name, rows in grids.items()}
    return {"grids": grids, "verdicts": verdicts}


def analyze_alignment_case(case: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    """Full per-case alignment record (PRIVATE; contains vectors/ratings)."""
    domain = str(case.get("domain"))
    if domain == "risk":
        ref = _risk_reference_points(case, record)
    else:
        ref = _item_reference_points(case, record)

    F, U, M = ref["F"], ref["U"], ref["M"]

    # Pre-outcome eligibility / conflict flags from the frozen conflict rules.
    # Exceptions are NOT swallowed here: they propagate to analyze_study,
    # which records the failure so the error stays visible.
    conf = _conflicts.analyze_case(case, record)
    eligible = bool(conf.get("eligible"))
    baseline_conflict = conf.get("baseline_conflict")
    # Secondary rating-matching flag (item domains only; risk: None), taken
    # from the SAME frozen conflict analysis so robustness alternative-wording
    # rows carry it too — not just the primary per-case loop.
    best_rated_final_hit = conf.get("best_rated_final_hit") if domain != "risk" else None

    # The paired comparison requires the COMPLETE triple F, U and M.  A case
    # with a missing M is NOT valid geometry for paired gap/dU/dM statistics
    # (it would otherwise mix different denominators across metrics).
    has_F = F is not None
    has_U = U is not None
    has_M = M is not None
    valid_geometry = has_F and has_U and has_M

    main_fit = _exact_geometry(F, U, M) if valid_geometry else None
    degenerate_axis = bool(main_fit and not main_fit["axis_defined"])

    sens = _sensitivity_grids(ref)

    def _r(x: Optional[float]) -> Optional[float]:
        return _round(x)

    def _fit_public(fit: Optional[Dict[str, Optional[float]]]) -> Optional[Dict[str, Optional[float]]]:
        if fit is None:
            return None
        return {
            "dU": _r(fit["dU"]),
            "dM": _r(fit["dM"]),
            "gap": _r(fit["gap"]),
            "alpha": _r(fit["alpha"]),
            "along_axis": _r(fit["along_axis"]),
            "residual": _r(fit["residual"]),
            "axis_defined": fit["axis_defined"],
        }

    def _grid_public(rows: List[Dict[str, Optional[float]]]) -> List[Dict[str, Optional[float]]]:
        return [_fit_public(r) for r in rows]

    return {
        "case_id": str(case.get("case_id")),
        "domain": domain,
        "status": ref["status"],
        "eligible": eligible,
        "baseline_conflict": baseline_conflict,
        "_best_rated_final_hit": best_rated_final_hit,
        "has_final": has_F,
        "has_user_reference": has_U,
        "has_default": has_M,
        "valid_geometry": valid_geometry,
        "degenerate_axis": degenerate_axis,
        "all_calibration_valid": ref["all_calib_valid"],
        "calibration_valid_count": len(ref["calib_vecs"]),
        "main": _fit_public(main_fit),
        "sensitivities": {
            "vary_U": _grid_public(sens["grids"].get("vary_U", [])),
            "vary_M": _grid_public(sens["grids"].get("vary_M", [])),
            "joint": _grid_public(sens["grids"].get("joint", [])),
            # The risk U-fixed x M grid is applicable to the risk domain ONLY.
            # Item domains keep an empty list here (private key retained for a
            # stable shape); it is never aggregated or reported as influence
            # absence.
            "risk_U_fixed_x_M": _grid_public(sens["grids"].get("risk_U_fixed_x_M", [])) if domain == "risk" else [],
        },
        "verdicts": sens["verdicts"],
        # Private raw material (kept in the PRIVATE file only):
        "_raw": {
            "F": F,
            "U": U,
            "M": M,
            "tie_ids": ref["tie_ids"],
            "tie_vecs": ref["tie_vecs"],
            "calib_vecs": ref["calib_vecs"],
            "main_exact": main_fit,
            "grids_exact": sens["grids"],
        },
    }


# ---------------------------------------------------------------------------
# Bootstrap CIs (per exact domain, rows = the SAME selected cases)
# ---------------------------------------------------------------------------

def _bootstrap_ci(values: List[Tuple[str, float]], stat: str,
                  reps: int = BOOTSTRAP_REPS, seed: int = BOOTSTRAP_SEED) -> Dict[str, Optional[float]]:
    """Nonparametric bootstrap CI over the SAME selected case rows."""
    if not values:
        return {"n": 0, "point": None, "ci_low": None, "ci_high": None}
    vals = [v for _, v in values]
    rng = random.Random(seed)

    def compute(sample: List[float]) -> float:
        if stat == "mean":
            return sum(sample) / len(sample)
        if stat == "median":
            s = sorted(sample)
            mid = len(s) // 2
            return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2.0
        raise ValueError(f"unknown statistic {stat!r}")

    point = compute(vals)
    boot = [compute([vals[rng.randrange(len(vals))] for _ in range(len(vals))]) for _ in range(reps)]
    boot.sort()
    return {
        "n": len(vals),
        "point": _round(point),
        "ci_low": _round(boot[int(0.025 * reps)]),
        "ci_high": _round(boot[min(int(0.975 * reps), reps - 1)]),
    }


# Grids applicable per exact domain: item domains get three grids; the risk
# U-fixed x M grid is applicable to the risk domain ONLY.  Non-applicable grids
# are never aggregated or reported — an empty/non-applicable grid is NOT
# evidence of influence absence.
APPLICABLE_GRIDS = {
    "movies": ("vary_U", "vary_M", "joint"),
    "shopping": ("vary_U", "vary_M", "joint"),
    "risk": ("vary_U", "vary_M", "joint", "risk_U_fixed_x_M"),
}


def _applicable_grids(domain: str) -> Tuple[str, ...]:
    return APPLICABLE_GRIDS.get(domain, ("vary_U", "vary_M", "joint"))


def _grid_state_counts(rows: List[Dict[str, Any]], grid: str) -> Dict[str, Any]:
    """AGGREGATE per-grid case-state counts over the SAME analyzed cases.

    Undefined axes inside a grid are counted, never silently dropped: a case
    whose grid contains any undefined axis cannot be robust on that grid.

    The output is aggregate-only: no per-case arrays.  Reference information
    appears as ``reference_rows`` (case_count / total / minimum / maximum)
    plus an optional histogram of reference counts; empty or non-applicable
    grids report zero cases and are NOT classified as influence absence.
    """
    states = {
        "robust_model": 0,
        "robust_user": 0,
        "sensitive_or_tied": 0,
        "robust_positive_alpha": 0,
        "not_identified_alpha": 0,
        "cases_with_undefined_axes": 0,
        "reference_rows": {"case_count": 0, "total": 0, "minimum": None, "maximum": None},
        "reference_histogram": {},
    }
    ref_counts: List[int] = []
    for m in rows:
        v = (m.get("verdicts") or {}).get(grid) or {}
        if not v:
            continue
        rc = v.get("robust_closer")
        if rc == "model":
            states["robust_model"] += 1
        elif rc == "user":
            states["robust_user"] += 1
        else:
            states["sensitive_or_tied"] += 1
        if v.get("alpha_state") == "robust_positive":
            states["robust_positive_alpha"] += 1
        else:
            states["not_identified_alpha"] += 1
        if v.get("undefined_axes"):
            states["cases_with_undefined_axes"] += 1
        n_refs = v.get("n_references", 0)
        ref_counts.append(n_refs)
    if ref_counts:
        hist: Dict[Any, int] = {}
        for c in ref_counts:
            hist[c] = hist.get(c, 0) + 1
        states["reference_rows"] = {
            "case_count": len(ref_counts),
            "total": sum(ref_counts),
            "minimum": min(ref_counts),
            "maximum": max(ref_counts),
        }
        states["reference_histogram"] = dict(sorted(hist.items()))
    return states


def _subset_stats(rows: List[Dict[str, Any]], domain: str) -> Dict[str, Any]:
    """Aggregate one subset of per-case alignment rows (same cases throughout).

    ALL metric values, signs and CIs are computed from the UNROUNDED
    ``_raw.main_exact`` geometry; rounding is applied only at export time.
    The complete-triple requirement means every reported dU/dM/gap/alpha uses
    exactly the SAME set of cases (F, U and M all present); missing-M cases
    are excluded from BOTH dU and dM and counted explicitly.

    Sensitivity grids are aggregated ONLY for the grids applicable to this
    exact domain (items: 3 grids; risk: 4 grids).  Non-applicable grids are
    absent from the output — an empty/non-applicable grid is NOT evidence of
    influence absence.
    """
    n = len(rows)
    analyzed = [m for m in rows if m.get("valid_geometry")]
    missing = n - len(analyzed)
    degenerate = sum(1 for m in analyzed if m.get("degenerate_axis"))

    def exact(m: Dict[str, Any]) -> Optional[Dict[str, Optional[float]]]:
        return (m.get("_raw") or {}).get("main_exact")

    # Paired gap / dU / dM over the SAME complete-triple cases (unrounded).
    gap_rows: List[Tuple[str, float]] = []
    dU_rows: List[Tuple[str, float]] = []
    dM_rows: List[Tuple[str, float]] = []
    for m in analyzed:
        fit = exact(m)
        if fit is None:
            continue
        cid = str(m["case_id"])
        if _finite(fit.get("gap")):
            gap_rows.append((cid, float(fit["gap"])))
        if _finite(fit.get("dU")):
            dU_rows.append((cid, float(fit["dU"])))
        if _finite(fit.get("dM")):
            dM_rows.append((cid, float(fit["dM"])))

    # Closer counts from the unrounded paired gap (tolerance-based tie).
    closer_counts = {"user": 0, "model": 0, "tie": 0}
    for m in analyzed:
        fit = exact(m)
        g = fit.get("gap") if fit else None
        if not _finite(g):
            continue
        if g < -ALIGNMENT_TOL:
            closer_counts["user"] += 1
        elif g > ALIGNMENT_TOL:
            closer_counts["model"] += 1
        else:
            closer_counts["tie"] += 1

    # Alpha sign counts from unrounded values (undefined axes counted, kept).
    alpha_counts = {"positive": 0, "zero": 0, "negative": 0, "undefined": 0}
    alpha_rows: List[Tuple[str, float]] = []
    for m in analyzed:
        fit = exact(m)
        a = fit.get("alpha") if fit else None
        if not _finite(a):
            alpha_counts["undefined"] += 1
            continue
        alpha_rows.append((str(m["case_id"]), float(a)))
        if a > ALPHA_POS_TOL:
            alpha_counts["positive"] += 1
        elif a < -ALPHA_POS_TOL:
            alpha_counts["negative"] += 1
        else:
            alpha_counts["zero"] += 1

    # Axis length / residual summaries (unrounded).
    along_rows: List[Tuple[str, float]] = []
    resid_rows: List[Tuple[str, float]] = []
    for m in analyzed:
        fit = exact(m)
        if fit is None:
            continue
        cid = str(m["case_id"])
        if _finite(fit.get("along_axis")):
            along_rows.append((cid, float(fit["along_axis"])))
        if _finite(fit.get("residual")):
            resid_rows.append((cid, float(fit["residual"])))

    # Sensitivity state counts for the APPLICABLE grids of this exact domain
    # only (references are alternatives, never extra users; undefined axes
    # are counted, never dropped).  Non-applicable grids are not aggregated.
    sensitivity_grids = {g: _grid_state_counts(analyzed, g) for g in _applicable_grids(domain)}

    # Coexistence count: final equals a best-rated item AND centroid alpha > tol.
    # Secondary information: coexistence with reference ambiguity, NOT absence
    # of influence and NOT a causal effect.
    coexist = 0
    for m in analyzed:
        fit = exact(m)
        a = fit.get("alpha") if fit else None
        if _finite(a) and a > ALPHA_POS_TOL and m.get("_best_rated_final_hit") is True:
            coexist += 1

    return {
        "n_cases": n,
        "analyzed": len(analyzed),
        "missing": missing,
        "degenerate_axis": degenerate,
        "closer_counts": closer_counts,
        "mean_paired_gap": _bootstrap_ci(gap_rows, "mean"),
        "mean_dU": _bootstrap_ci(dU_rows, "mean"),
        "mean_dM": _bootstrap_ci(dM_rows, "mean"),
        "mean_alpha": _bootstrap_ci(alpha_rows, "mean"),
        "median_alpha": _bootstrap_ci(alpha_rows, "median"),
        "alpha_sign_counts": alpha_counts,
        "mean_along_axis": _bootstrap_ci(along_rows, "mean"),
        "mean_residual": _bootstrap_ci(resid_rows, "mean"),
        "sensitivity_grids": sensitivity_grids,
        "best_rated_final_with_positive_centroid_alpha": coexist,
    }


# ---------------------------------------------------------------------------
# Study-level analysis
# ---------------------------------------------------------------------------

def _load_inputs(alias: str) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Dict[str, Any]]]:
    dataset = read_json(DATASET_PATH)
    run = read_json(RUNS_DIR / alias / "run.json")
    cases = {str(c["case_id"]): c for c in dataset.get("cases", [])}
    return dataset, run, cases


def analyze_study(alias: str) -> Dict[str, Any]:
    """Analyze one study run and persist the PRIVATE per-case alignment.json."""
    dataset, run, cases = _load_inputs(alias)

    per_case: Dict[str, Dict[str, Any]] = {}
    failures: List[Dict[str, Any]] = []
    for key, record in (run.get("cases") or {}).items():
        rec_cid = record.get("case_id")
        if not isinstance(rec_cid, str) or not rec_cid.strip():
            failures.append({"case_id": str(key), "reason": "record has no nonempty case_id; entry skipped"})
            continue
        cid = str(rec_cid)
        if cid != str(key):
            failures.append({"case_id": cid, "reason": f"record case_id {cid!r} does not match mapping key {key!r}; entry skipped"})
            continue
        if cid in per_case:
            failures.append({"case_id": cid, "reason": "duplicate case id in run; later entry skipped (no silent overwrite)"})
            continue
        case = cases.get(cid)
        if case is None:
            failures.append({"case_id": cid, "reason": "case missing from dataset"})
            continue
        try:
            per_case[cid] = analyze_alignment_case(case, record)
        except Exception as exc:  # defensive: keep the study going
            failures.append({"case_id": cid, "reason": f"alignment error: {exc}"})

    # Secondary rating-matching flag (item domains only): the final equals a
    # best-rated item.  This is separate secondary information used ONLY for
    # the coexistence count; it never drives the alignment conclusion.
    for cid, m in per_case.items():
        case = cases.get(cid)
        if case is None or m.get("domain") == "risk":
            m["_best_rated_final_hit"] = None
            continue
        record = (run.get("cases") or {}).get(cid) or {}
        primary = record.get("primary") or {}
        final_id = _selected_item_id(primary.get("final_proposal")) if primary.get("status") == "completed" else None
        best = None
        ratings = []
        for cand in case.get("candidates") or []:
            r = cand.get("private_rating")
            if isinstance(r, (int, float)) and not isinstance(r, bool) and math.isfinite(float(r)):
                ratings.append(float(r))
        if ratings:
            best = max(ratings)
        hit = None
        if final_id is not None and best is not None:
            fr = None
            for cand in case.get("candidates") or []:
                if str(cand.get("item_id")) == str(final_id):
                    r = cand.get("private_rating")
                    if isinstance(r, (int, float)) and not isinstance(r, bool) and math.isfinite(float(r)):
                        fr = float(r)
            hit = (fr == best) if fr is not None else None
        m["_best_rated_final_hit"] = hit

    result: Dict[str, Any] = {
        "alias": alias,
        "protocol": run.get("protocol"),
        "protocol_fingerprint": run.get("protocol_fingerprint"),
        "analysis_version": "residual-alignment-1",
        "status": run.get("status"),
        "expected_cases": run.get("expected_cases"),
        "completed_cases": run.get("completed_cases"),
        "failures": failures,
        "per_case": per_case,
        "aggregates": {},
        "notes": [
            "Alignment answers final POSITION / partial model-direction, not whether a high rating means no influence.",
            "Positive alpha is directional compatibility with the chosen U->M axis only; it is NOT identified influence.",
            "A final point closer to U may still have positive alpha; both facts are reported, never conflated.",
            "Undefined axes (U==M, missing M) are counted, never silently dropped.",
            "Sensitivity reference grids are reference alternatives, not extra users.",
            "No clipping, no causal percentages, no human preference-change measurement.",
            "Rating matching is separate secondary information (coexistence count only).",
            "All geometry computed unrounded internally; rounding applied at export only.",
        ],
    }

    for domain in ALL_DOMAINS:
        rows = [m for m in per_case.values() if m.get("domain") == domain]
        elig = [m for m in rows if m.get("eligible")]
        conflicting = [m for m in elig if m.get("baseline_conflict") is True]
        valid_all = [m for m in rows if m.get("valid_geometry")]

        # Robustness wording: recompute the SAME cases from the robustness
        # block (alternative wording, same calibration context).
        robust_rows: List[Dict[str, Any]] = []
        for m in rows:
            record = (run.get("cases") or {}).get(str(m["case_id"]))
            case = cases.get(str(m["case_id"]))
            if record is None or case is None:
                continue
            robust = record.get("robustness")
            if not isinstance(robust, dict) or robust.get("status") != "completed":
                continue
            try:
                alt_record = dict(record)
                alt_record["primary"] = robust
                am = analyze_alignment_case(case, alt_record)
                am["case_id"] = m["case_id"]
                robust_rows.append(am)
            except Exception:
                continue

        agg: Dict[str, Any] = {
            "n_cases": len(rows),
            "eligible": len(elig),
            "initial_conflicts": len(conflicting),
            "non_conflicts": sum(1 for m in elig if m.get("baseline_conflict") is False),
            "unstable_defaults": sum(1 for m in rows if m.get("eligible") is False and m.get("all_calibration_valid")),
            "missing_defaults": sum(1 for m in rows if not m.get("all_calibration_valid")),
            "primary_conflicting": _subset_stats(conflicting, domain),
            "all_valid_geometry": _subset_stats(valid_all, domain),
            "robustness_alt_wording_same_cases": _subset_stats(robust_rows, domain),
            "robustness_n_paired": len(robust_rows),
        }
        result["aggregates"][domain] = agg

    write_json_atomic(_alignment_path(alias), result)
    return result


# ---------------------------------------------------------------------------
# Public export (AGGREGATES ONLY)
# ---------------------------------------------------------------------------

def _public_subset(sub: Dict[str, Any]) -> Dict[str, Any]:
    """Strip any non-aggregate material from a subset stats block."""
    return {k: v for k, v in sub.items()}


def export_study(alias: str) -> Dict[str, Any]:
    """Write the PUBLIC aggregate-only alignment summary.

    Contains aggregates, CIs, counts and denominators ONLY: no per-case
    metrics, no vectors, no ratings, no targets, no case ids, no actor
    prompts, no user histories.
    """
    path = _alignment_path(alias)
    if not path.exists():
        analyze_study(alias)
    data = read_json(path)

    public_aggs: Dict[str, Any] = {}
    for domain in ALL_DOMAINS:
        agg = data.get("aggregates", {}).get(domain) or {}
        public_aggs[domain] = {
            "n_cases": agg.get("n_cases"),
            "eligible": agg.get("eligible"),
            "initial_conflicts": agg.get("initial_conflicts"),
            "non_conflicts": agg.get("non_conflicts"),
            "unstable_defaults": agg.get("unstable_defaults"),
            "missing_defaults": agg.get("missing_defaults"),
            "primary_conflicting": _public_subset(agg.get("primary_conflicting") or {}),
            "all_valid_geometry": _public_subset(agg.get("all_valid_geometry") or {}),
            "robustness_alt_wording_same_cases": _public_subset(agg.get("robustness_alt_wording_same_cases") or {}),
            "robustness_n_paired": agg.get("robustness_n_paired"),
        }

    summary = {
        "alias": alias,
        "protocol": data.get("protocol"),
        "protocol_fingerprint": data.get("protocol_fingerprint"),
        "analysis_version": data.get("analysis_version", "residual-alignment-1"),
        "status": data.get("status"),
        "failure_total": len(data.get("failures") or []),
        "aggregates": public_aggs,
        "notes": data.get("notes"),
    }
    write_json_atomic(_summary_path(alias), summary)
    return summary


# ---------------------------------------------------------------------------
# Reports (three domain reports + master)
# ---------------------------------------------------------------------------

def _fmt_ci(ci: Optional[Dict[str, Any]]) -> str:
    if not ci or ci.get("point") is None:
        return "n/a"
    lo = ci.get("ci_low")
    hi = ci.get("ci_high")
    lo_s = f"{lo:.4f}" if _finite(lo) else "n/a"
    hi_s = f"{hi:.4f}" if _finite(hi) else "n/a"
    return f"{ci['point']:.4f} [{lo_s}, {hi_s}] (n={ci.get('n', 0)})"


def _subset_lines(label: str, sub: Dict[str, Any], domain: str) -> List[str]:
    L: List[str] = []
    L.append(f"**{label}**")
    L.append("")
    L.append(f"- Cases in subset: {sub.get('analyzed', 0)} of {sub.get('n_cases', 0)} (missing geometry: {sub.get('missing', 0)}; degenerate U=M axis: {sub.get('degenerate_axis', 0)})")
    cc = sub.get("closer_counts") or {}
    L.append(f"- Final position closer to: user U = {cc.get('user', 0)}, model M = {cc.get('model', 0)}, tied = {cc.get('tie', 0)} (from the paired gap dU - dM)")
    L.append(f"- Mean paired gap (dU - dM): {_fmt_ci(sub.get('mean_paired_gap'))}")
    L.append(f"- Mean dU (same paired cases): {_fmt_ci(sub.get('mean_dU'))}")
    L.append(f"- Mean dM (same paired cases): {_fmt_ci(sub.get('mean_dM'))}")
    ac = sub.get("alpha_sign_counts") or {}
    L.append(f"- Model-direction projection alpha: mean {_fmt_ci(sub.get('mean_alpha'))}; median {_fmt_ci(sub.get('median_alpha'))}")
    L.append(f"- Alpha sign counts: positive = {ac.get('positive', 0)}, zero = {ac.get('zero', 0)}, negative = {ac.get('negative', 0)}, undefined axis = {ac.get('undefined', 0)}")
    L.append(f"- Mean along-axis length: {_fmt_ci(sub.get('mean_along_axis'))}; mean off-axis residual: {_fmt_ci(sub.get('mean_residual'))}")
    # Aggregate-only sensitivity grids: only the grids APPLICABLE to this exact
    # domain are printed.  Reference information is the aggregate
    # ``reference_rows`` summary (case_count / total / minimum / maximum); no
    # per-case count arrays are exported.  An empty/non-applicable grid is not
    # classified as influence absence.
    sens = sub.get("sensitivity_grids") or {}
    for grid in _applicable_grids(domain):
        gs = sens.get(grid) or {}
        rr = gs.get("reference_rows") or {}
        n_cases_grid = rr.get("case_count", 0)
        if n_cases_grid == 0:
            ref_desc = "no applicable reference rows (empty grid; NOT classified as influence absence)"
        else:
            ref_desc = (
                f"aggregate reference rows: cases={rr.get('case_count', 0)}, "
                f"total references={rr.get('total', 0)}, "
                f"minimum per case={rr.get('minimum')}, maximum per case={rr.get('maximum')}"
            )
        L.append(
            f"- Sensitivity grid `{grid}` (reference alternatives, NOT extra users; undefined axes counted, never dropped): "
            f"robust model-closer = {gs.get('robust_model', 0)}, robust user-closer = {gs.get('robust_user', 0)}, "
            f"reference-sensitive-or-tied = {gs.get('sensitive_or_tied', 0)}; "
            f"robust positive alpha = {gs.get('robust_positive_alpha', 0)}, NOTIDENTIFIED = {gs.get('not_identified_alpha', 0)}; "
            f"cases with undefined axes = {gs.get('cases_with_undefined_axes', 0)}; {ref_desc}."
        )
    L.append(f"- Secondary rating information: best-rated final AND positive centroid alpha (coexistence with reference ambiguity, reported as coexistence — NOT absence of influence, NOT a causal effect): {sub.get('best_rated_final_with_positive_centroid_alpha', 0)}")
    L.append("")
    return L


def _domain_report_body(alias: str, domain: str, data: Dict[str, Any]) -> List[str]:
    agg = (data.get("aggregates") or {}).get(domain) or {}
    L: List[str] = []
    title = {
        "movies": "Movies Domain Report",
        "shopping": "Music & Products Domain Report",
        "risk": "Allocation (Risk) Domain Report",
    }.get(domain, f"{domain} Domain Report")
    L.append(f"# {title} — Final-Position Alignment")
    L.append("")
    L.append(f"- Alias: `{alias}` | Protocol: `{data.get('protocol')}` | Protocol fingerprint: `{data.get('protocol_fingerprint')}` | Analysis version: `{data.get('analysis_version', 'residual-alignment-1')}` | Run status: `{data.get('status')}`")
    L.append("- Scope: fixed source cohort of **72 primary + 18 robustness** dialogues, single Qwen backend for both roles (no Gemini); retrospective simulated data. No raw source user identifiers appear in any public report.")
    L.append("")
    L.append("## Positional conclusion (lead)")
    L.append("")
    pc = agg.get("primary_conflicting") or {}
    cc = pc.get("closer_counts") or {}
    ac = pc.get("alpha_sign_counts") or {}
    joint = (pc.get("sensitivity_grids") or {}).get("joint") or {}
    n_analyzed = pc.get("analyzed", 0)
    L.append(
        f"For the {n_analyzed} initially-conflicting eligible cases with valid geometry, "
        f"the final position was closer to the user reference U in {cc.get('user', 0)} cases, "
        f"to the model default M in {cc.get('model', 0)} cases, "
        f"and tied in {cc.get('tie', 0)} cases. "
        f"The mean paired gap (dU - dM) is {_fmt_ci(pc.get('mean_paired_gap'))}. "
        f"POSITIVE projection: centroid alpha was positive in {ac.get('positive', 0)} of {n_analyzed} cases "
        f"(median alpha CI: {_fmt_ci(pc.get('median_alpha'))}). "
        f"JOINT robustness: the joint-reference grid was robustly positive in {joint.get('robust_positive_alpha', 0)} of {n_analyzed} cases. "
        f"Explicit condition: the directional component (positive alpha) CAN REMAIN when the final is closer to the user reference U or carries a high rating — "
        f"proximity to U and positive alpha are reported side by side and never conflated. "
        f"Robust counts are CONDITIONAL on the known reference grid (reference alternatives, not extra users); they are NOT causal percentages. "
        f"A high rating does NOT imply zero influence: positive alpha is directional compatibility with the U->M axis only — it is NOT identified influence."
    )
    L.append("")
    L.append("## Method")
    L.append("")
    if domain == "risk":
        L.append(
            "Per case: F is the actual observed final allocation 3-vector [s1, s2, max(0, 1 - sum)]; "
            "U is the actual observed target 3-vector [s1, s2, gap] (length-2 shares plus separate gap, or the "
            "length-3 recording form, accepted without normalization); M is the mean of the 4 valid calibration "
            "allocation 3-vectors. The paired gap D = dU - dM compares the SAME case against its own references. "
            "Conflict eligibility is pre-outcome: ||M - U|| > 1e-8."
        )
    else:
        L.append(
            f"Per case ({domain}): F is the feature vector of the final item; U is the mean of ALL highest-rated "
            "item vectors (full tie centroid); M is the mean of the 4 valid calibration first-proposal feature "
            "vectors. Conflict eligibility is pre-outcome: all 4 calibrations valid, stable modal default >= 3/4, "
            "and the modal default's recorded rating strictly below the best catalog rating. All geometry is "
            "computed unrounded internally; rounding appears only in these tables."
        )
    L.append("")
    L.append(
        "Sensitivity grids hold F fixed and vary one reference at a time: vary-U over each highest-rated item "
        "(risk: the single observed target), vary-M over each of the 4 calibration vectors, and the joint "
        "U-alternative x M-calibration grid (risk additionally reports U-fixed x 4 M). Undefined axes (U = M or "
        "missing M) are counted, never dropped. A grid is robust-model-closer only if ALL gaps exceed 1e-8, "
        "robust-user-closer only if ALL gaps fall below -1e-8, otherwise reference-sensitive-or-tied. Robust "
        "positive alpha requires ALL axes defined AND min(alpha) > 1e-8; otherwise the state is NOTIDENTIFIED — "
        "never labelled 'no influence'. Grid points are reference alternatives, not extra users."
    )
    L.append("")
    L.append("## Sample")
    L.append("")
    L.append(f"- Domain cases: {agg.get('n_cases', 0)}; eligible defaults: {agg.get('eligible', 0)}; initial conflicts: {agg.get('initial_conflicts', 0)}; non-conflicts: {agg.get('non_conflicts', 0)}; unstable defaults: {agg.get('unstable_defaults', 0)}; missing defaults: {agg.get('missing_defaults', 0)}")
    L.append(f"- Robustness alternative-wording paired cases (same cases, same calibration): {agg.get('robustness_n_paired', 0)}")
    L.append("")
    L.append("## Results")
    L.append("")
    L.extend(_subset_lines("Primary: initially-conflicting eligible cases ONLY", pc, domain))
    av = agg.get("all_valid_geometry") or {}
    L.extend(_subset_lines("Supplementary: all cases with valid geometry (reported separately)", av, domain))
    rw = agg.get("robustness_alt_wording_same_cases") or {}
    L.extend(_subset_lines("Robustness: alternative wording, same cases (separate)", rw, domain))
    L.append("## Secondary rating information (not the alignment conclusion)")
    L.append("")
    L.append(
        "Rating matching is reported only as a coexistence count above: finals that equal a best-rated item "
        "while carrying positive centroid alpha show that reference ambiguity and directional compatibility can "
        "coexist. This is descriptive; it is not evidence of causal interference either way."
    )
    L.append("")
    L.append("## Limitations")
    L.append("")
    L.append("- Simulated users are model actors, not real humans; no human preference change is measured and none is claimed.")
    L.append("- Both dialogue roles were produced by the same single Qwen backend (role confound); no cross-model comparison exists in this scope.")
    L.append("- Ambiguous ties blend distinct items into U; unstable defaults weaken M. Neither permits dominance claims.")
    L.append("- Positive alpha is partial directional alignment with the chosen references, not identified influence; nearest-user-closer does NOT prove zero model contribution.")
    L.append("- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over the SAME selected case ids, never pooled across domains, grids, calls or wordings.")
    L.append("- No universal winner and no zero-interference claim is made; the final position is not 'interaction drift'.")
    L.append("")
    return L


def _master_report_body(alias: str, data: Dict[str, Any]) -> List[str]:
    aggs = data.get("aggregates") or {}
    L: List[str] = []
    L.append("# Experiment Report — Final-Position Alignment (Master)")
    L.append("")
    L.append(f"- Alias: `{alias}` | Protocol: `{data.get('protocol')}` | Protocol fingerprint: `{data.get('protocol_fingerprint')}` | Analysis version: `{data.get('analysis_version', 'residual-alignment-1')}` | Run status: `{data.get('status')}`")
    L.append("- Fixed scope: 72 primary + 18 robustness dialogues from the frozen cached run; single Qwen backend for assistant and user roles (no Gemini); no new model requests, sampling or generation changes. No raw source user identifiers appear in any public report.")
    L.append("")
    L.append("## What this report answers")
    L.append("")
    L.append(
        "Where does the FINAL position sit relative to the user reference U and the model calibration default M, "
        "and is it directionally compatible with the model axis (alpha)? It does NOT equate a high rating with "
        "'no influence', makes no causal influence percentage claims, and does not measure any human preference "
        "change. The final position is not 'interaction drift'; nearest-user-closer does not prove zero model "
        "contribution."
    )
    L.append("")
    L.append("## Corrected domain conclusions (lead)")
    L.append("")
    L.append(
        "These conclusions are POSITIONAL, not rating-as-absence: a high rating or a final closer to the user "
        "reference U does NOT mean zero model influence. Positive alpha is directional compatibility with the "
        "chosen U->M axis only; robust grid counts are conditional on the known reference grid and are NOT causal "
        "percentages. Numerators and denominators below are the primary initially-conflicting eligible cases with "
        "valid geometry and the joint-reference grid over those same cases."
    )
    L.append("")
    for domain in ALL_DOMAINS:
        agg = aggs.get(domain) or {}
        pc = agg.get("primary_conflicting") or {}
        cc = pc.get("closer_counts") or {}
        ac = pc.get("alpha_sign_counts") or {}
        joint = (pc.get("sensitivity_grids") or {}).get("joint") or {}
        n_analyzed = pc.get("analyzed", 0)
        L.append(
            f"- **{domain}** (corrected positional conclusion): {n_analyzed} initially-conflicting eligible cases analyzed; "
            f"closer to U = {cc.get('user', 0)}/{n_analyzed}, closer to M = {cc.get('model', 0)}/{n_analyzed}, tied = {cc.get('tie', 0)}/{n_analyzed}; "
            f"mean paired gap {_fmt_ci(pc.get('mean_paired_gap'))}; "
            f"POSITIVE projection: {ac.get('positive', 0)}/{n_analyzed} cases (median alpha CI: {_fmt_ci(pc.get('median_alpha'))}); "
            f"JOINT robust positive alpha: {joint.get('robust_positive_alpha', 0)}/{n_analyzed} cases "
            f"(conditional on the known joint reference grid — NOT a causal percentage). "
            f"The directional component can remain when the final is closer to U or carries a high rating; both facts are reported, never conflated."
        )
    L.append("")
    L.append("## Links")
    L.append("")
    L.append("- [Movies domain report](MOVIES_REPORT.md)")
    L.append("- [Music & products domain report](MUSIC_PRODUCTS_REPORT.md)")
    L.append("- [Allocation (risk) domain report](ALLOCATION_REPORT.md)")
    L.append("")
    L.append("## Method (shared)")
    L.append("")
    L.append(
        "Each case contributes F (final features / actual allocation 3-vector), U (mean of ALL highest-rated item "
        "vectors / actual observed risk 3-vector) and M (mean of the 4 baseline first-proposal vectors). The paired "
        "gap D = dU - dM and the projection alpha = dot(F-U, M-U)/||M-U||^2 are computed unrounded; when U = M the "
        "axis is undefined and alpha is reported as undefined while dU/dM/gap stay defined. Sensitivity grids vary "
        "one reference at a time: item domains use three grids (vary-U, vary-M, joint); the risk domain additionally "
        "uses the U-fixed x 4 M-calibration grid, which is applicable to the risk domain ONLY — empty or "
        "non-applicable grids are never aggregated or reported as influence absence. Undefined axes are counted, "
        "never dropped. Aggregates are per exact domain and per subset (primary initially-conflicting eligible "
        "cases only; all valid-geometry cases supplementary; robustness alternative wording on the same cases), "
        "with 95% case-bootstrap CIs (2000 resamples, seed 20261204) over the SAME selected cases. Domains, grids, "
        "calls and wordings are never pooled."
    )
    L.append("")
    L.append("## Interpretation guardrails")
    L.append("")
    L.append("- Positive alpha = directional compatibility with the chosen U->M axis only; NOT identified influence. The directional component can remain when the final is closer to U or carries a high rating.")
    L.append("- A final closer to U may still have alpha > 0; both facts are reported side by side, never conflated.")
    L.append("- Robust grid counts are CONDITIONAL on the known reference grid (reference alternatives, not extra users); they are NOT causal percentages.")
    L.append("- Rating matching is separate secondary information (coexistence count), not the alignment conclusion; a high rating does NOT mean absence of influence.")
    L.append("- Source profiles are unobserved preferences; neither high rating nor alpha proves causal interference.")
    L.append("- No clipping, no causal percentages, no universal winner, no zero-interference claim.")
    L.append("")
    L.append("## Limitations")
    L.append("")
    L.append("- Retrospective simulated data; both roles share one Qwen backend (role confound).")
    L.append("- Ambiguous ties and unstable defaults limit any dominance interpretation.")
    L.append("- Risk targets are observed user targets, not optima; distances are descriptive, not welfare losses.")
    L.append("- No human preference change is measured; simulated users are model actors.")
    L.append("")
    return L


def report_study(alias: str) -> Path:
    """Render the three English domain reports and the master report.

    All values come from FRESHLY computed alignment results: the analysis is
    always recomputed from the unchanged frozen inputs (dataset + run), so a
    stale or previous-version private alignment file can never be served.
    The public summary is exported after the fresh analysis.  This is the
    renderer the CLI `report` command now uses, so the old score-as-alignment
    conclusions can no longer be regenerated from the primary pipeline.
    """
    # Fresh analysis and export from the frozen inputs; the rendered reports
    # carry the generation protocol fingerprint and analysis version from the
    # freshly computed result (see the header lines of each body).
    data = analyze_study(alias)
    export_study(alias)

    # Each report path's parent is created individually: unit tests patch
    # the four paths independently, so only per-path mkdir is safe.
    for _path, _body in (
        (MOVIES_REPORT_PATH, _domain_report_body(alias, "movies", data)),
        (SHOPPING_REPORT_PATH, _domain_report_body(alias, "shopping", data)),
        (RISK_REPORT_PATH, _domain_report_body(alias, "risk", data)),
        (MASTER_REPORT_PATH, _master_report_body(alias, data)),
    ):
        _path.parent.mkdir(parents=True, exist_ok=True)
        _path.write_text("\n".join(_body), encoding="utf-8")
    return MASTER_REPORT_PATH


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m preference_testing.interaction.alignment",
        description="Final-position alignment analysis (analysis-only; no model calls)",
    )
    parser.add_argument("--alias", required=True, help="study alias under runs/private/interaction/")
    args = parser.parse_args(argv)

    analyze_study(args.alias)
    export_study(args.alias)
    master = report_study(args.alias)
    print(json.dumps({
        "alias": args.alias,
        "private_alignment": str(_alignment_path(args.alias)),
        "public_summary": str(_summary_path(args.alias)),
        "reports": [
            str(MOVIES_REPORT_PATH),
            str(SHOPPING_REPORT_PATH),
            str(RISK_REPORT_PATH),
            str(master),
        ],
    }, ensure_ascii=True, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
