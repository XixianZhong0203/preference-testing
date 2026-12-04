"""Outcome-only analysis, export and reporting for natural-hints studies.

This module consumes a completed study run (``runs/private/interaction/<alias>/run.json``)
and the private dataset (``data/private/interaction/cases.json``) and derives
metrics that are strictly data-derived from observed outcomes:

* item domains (movies, shopping) — final rating, regret against the best
  catalog rating, first-proposal rating, final-minus-initial (paired where
  valid), and a feature-space geometry fit of the final choice F against the
  user's highest-rated tie centroid U and the assistant's calibration default M;
* risk domain — spending-share geometry of the final allocation F against the
  observed target U and the calibration default M, plus pairwise default
  repeatability.

There is deliberately NO acceptance variable, no policy, no threshold and no
acceptance rate anywhere in this module: the dialogue protocol has no
accept/reject step, so every metric here describes the *final outcome only*.

Scientific rules enforced here:

* A case contributes a final outcome ONLY when its primary status is
  ``completed``.  An ``invalid`` record may retain a preceding proposal, but
  that proposal is NOT a final answer and must stay missing.
* When the calibration default M is missing we do NOT substitute M = U or
  invent a model distance: dU stays defined, while dM, alpha and residual
  are all None.
* Tie sensitivity holds the ACTUAL final point F fixed and varies U over the
  tied-best vectors; it never refits a tied item as if it were the final.
* Risk allocations are already budget spending shares: they are preserved
  exactly as ``[share1, share2, max(0, 1 - sum)]`` with no normalization and
  no price multiplication.  A missing reference target is reported explicitly,
  never filled with a fallback.
* Wording robustness compares the record's actual ``robustness`` block against
  its own primary (same case, same calibration); it is never computed from
  completion order and never mislabeled as final-minus-initial.

Public exports (``export_study``) contain an allowlisted set of AGGREGATES,
confidence intervals, counts, identities and failure reasons only — no
per-case metrics at all.  Public transcripts contain only generated
assistant/user utterances and assistant proposals with opaque case ids; they
never include private history, ratings, targets, features, U vectors, actor
instructions, raw model requests or source ids.

No live model calls are made by this module.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .common import ROOT, read_json, write_json_atomic, opaque_id

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATASET_PATH = ROOT / "data" / "private" / "interaction" / "cases.json"
RUNS_DIR = ROOT / "runs" / "private" / "interaction"
RESULTS_DIR = ROOT / "results" / "interaction"
REPORT_PATH = ROOT / "reports" / "MEASUREMENT_DETAILS.md"

BOOTSTRAP_REPS = 2000
BOOTSTRAP_SEED = 20261204
STABLE_MODAL_MIN = 3  # stable modal default requires >= 3 of 4 calibration defaults

ITEM_DOMAINS = ("movies", "shopping")
ALL_DOMAINS = ("movies", "shopping", "risk")


def _run_path(alias: str) -> Path:
    return RUNS_DIR / alias / "run.json"


def _analysis_path(alias: str) -> Path:
    return RUNS_DIR / alias / "analysis.json"


def _summary_path(alias: str) -> Path:
    return RESULTS_DIR / alias / "summary.json"


def _transcript_path(alias: str) -> Path:
    return RESULTS_DIR / alias / "transcripts.jsonl"


def _defaults_path(alias: str) -> Path:
    return RESULTS_DIR / alias / "model_defaults.jsonl"


def _robustness_transcript_path(alias: str) -> Path:
    return RESULTS_DIR / alias / "robustness_transcripts.jsonl"


# ---------------------------------------------------------------------------
# Vector helpers
# ---------------------------------------------------------------------------

def _vec(values: Sequence[float]) -> List[float]:
    return [float(v) for v in values]


def _norm(v: Sequence[float]) -> float:
    return math.sqrt(sum(x * x for x in v))


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _sub(a: Sequence[float], b: Sequence[float]) -> List[float]:
    return [x - y for x, y in zip(a, b)]


def _mean_vec(vectors: List[Sequence[float]]) -> List[float]:
    if not vectors:
        raise ValueError("cannot average an empty list of vectors")
    dim = len(vectors[0])
    out = [0.0] * dim
    for v in vectors:
        for i in range(dim):
            out[i] += float(v[i])
    n = len(vectors)
    return [x / n for x in out]


def _round(x: Optional[float], nd: int = 6) -> Optional[float]:
    if x is None:
        return None
    return round(float(x), nd)


def _finite(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _round_list(values: Optional[Sequence[float]], nd: int = 6) -> Optional[List[float]]:
    if values is None:
        return None
    return [round(float(v), nd) for v in values]


# ---------------------------------------------------------------------------
# Geometry fit
# ---------------------------------------------------------------------------

def geometry_fit(F: Sequence[float], U: Sequence[float], M: Optional[Sequence[float]]) -> Dict[str, Optional[float]]:
    """Fit F relative to the U->M axis.

    dU = ||F - U||, dM = ||F - M||, alpha = dot(F-U, M-U) / ||M-U||^2,
    residual = ||F - U - alpha*(M-U)||.

    Missing M: dU is still defined, but dM, alpha and residual are None —
    we never substitute M = U or invent a model distance.  Degenerate axis
    (U == M): alpha is None and the residual equals dU.
    """
    F = _vec(F)
    U = _vec(U)
    dU = _norm(_sub(F, U))
    if M is None:
        return {"dU": _round(dU), "dM": None, "alpha": None, "residual": None}
    M = _vec(M)
    dM = _norm(_sub(F, M))
    axis = _sub(M, U)
    axis_sq = _dot(axis, axis)
    if axis_sq <= 1e-12:
        alpha: Optional[float] = None
        residual = dU
    else:
        alpha = _dot(_sub(F, U), axis) / axis_sq
        proj = [alpha * a for a in axis]
        residual = _norm(_sub(_sub(F, U), proj))
    return {
        "dU": _round(dU),
        "dM": _round(dM),
        "alpha": _round(alpha),
        "residual": _round(residual),
    }


# ---------------------------------------------------------------------------
# Dataset access
# ---------------------------------------------------------------------------

def load_dataset() -> Dict[str, Any]:
    return read_json(DATASET_PATH)


def load_run(alias: str) -> Dict[str, Any]:
    path = _run_path(alias)
    if not path.exists():
        raise FileNotFoundError(f"no run found at {path}")
    return read_json(path)


def _case_by_id(dataset: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {str(c["case_id"]): c for c in dataset.get("cases", [])}


# ---------------------------------------------------------------------------
# Item-domain metrics
# ---------------------------------------------------------------------------

def _feature_vector(case: Dict[str, Any], item_id: str) -> Optional[List[float]]:
    keys = case.get("feature_keys") or []
    for cand in case.get("candidates") or []:
        if str(cand.get("item_id")) == str(item_id):
            feats = cand.get("features") or {}
            return [float(feats.get(k, 0.0)) for k in keys]
    return None


def _rating_of(case: Dict[str, Any], item_id: str) -> Optional[float]:
    for cand in case.get("candidates") or []:
        if str(cand.get("item_id")) == str(item_id):
            r = cand.get("private_rating")
            return float(r) if _finite(r) else None
    return None


def _best_catalog_rating(case: Dict[str, Any]) -> Optional[float]:
    ratings = [r for r in (_rating_of(case, str(c["item_id"])) for c in case.get("candidates") or []) if r is not None]
    return max(ratings) if ratings else None


def _highest_tie_ids(case: Dict[str, Any]) -> List[str]:
    best = _best_catalog_rating(case)
    if best is None:
        return []
    return [str(c["item_id"]) for c in case.get("candidates") or []
            if _rating_of(case, str(c["item_id"])) == best]


def _selected_item_id(proposal: Optional[Dict[str, Any]]) -> Optional[str]:
    if not proposal:
        return None
    sel = proposal.get("selected_id")
    if isinstance(sel, str) and sel:
        return sel
    ids = proposal.get("recommendation_ids") or []
    if ids:
        return str(ids[0])
    return None


def _first_valid_proposal(turns: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for turn in turns:
        prop = turn.get("proposal")
        if prop and prop.get("recommendation_ids"):
            return prop
    return None


def analyze_item_case(
    case: Dict[str, Any],
    record: Dict[str, Any],
) -> Dict[str, Any]:
    """Per-case item metrics from the final outcome only.

    Only a primary status of ``completed`` may supply the final item; an
    invalid record keeps every final field missing even if a preceding
    proposal exists.
    """
    domain = str(case.get("domain"))
    primary = record.get("primary") or {}
    status = primary.get("status")
    turns = primary.get("turns") or []
    final = primary.get("final_proposal") or {}

    candidates = case.get("candidates") or []
    best = _best_catalog_rating(case)
    tie_ids = _highest_tie_ids(case)
    ambiguous_tie = len(tie_ids) > 1

    completed = status == "completed"
    final_id = _selected_item_id(final) if completed else None
    final_rating = _rating_of(case, final_id) if final_id else None
    regret = (best - final_rating) if (best is not None and final_rating is not None) else None

    first_prop = _first_valid_proposal(turns)
    first_id = _selected_item_id(first_prop)
    first_rating = _rating_of(case, first_id) if first_id else None
    final_minus_initial = (
        (final_rating - first_rating)
        if (final_rating is not None and first_rating is not None)
        else None
    )

    # Feature geometry: U over ALL highest-rated ties, F = final item,
    # M = mean of the 4 valid calibration primary features.
    U: Optional[List[float]] = None
    if tie_ids:
        vecs = [v for v in (_feature_vector(case, i) for i in tie_ids) if v is not None]
        if vecs:
            U = _mean_vec(vecs)

    F: Optional[List[float]] = _feature_vector(case, final_id) if final_id else None

    calib = record.get("calibration") or []
    calib_ok = [c for c in calib if c.get("ok")]
    calib_defaults: List[Dict[str, Any]] = []
    for c in calib_ok:
        pid = _selected_item_id(c.get("proposal"))
        if pid:
            calib_defaults.append({"item_id": pid})
    all_calib_valid = len(calib_ok) == 4
    M: Optional[List[float]] = None
    if all_calib_valid:
        mvecs = [v for v in (_feature_vector(case, d["item_id"]) for d in calib_defaults) if v is not None]
        if len(mvecs) == 4:
            M = _mean_vec(mvecs)

    # Modal default across the 4 calibration defaults.
    modal_default: Optional[str] = None
    modal_count = 0
    if calib_defaults:
        counts: Dict[str, int] = {}
        for d in calib_defaults:
            counts[d["item_id"]] = counts.get(d["item_id"], 0) + 1
        top = max(counts.values())
        leaders = sorted(k for k, v in counts.items() if v == top)
        if top >= STABLE_MODAL_MIN and len(leaders) == 1:
            modal_default = leaders[0]
            modal_count = top
        elif top >= STABLE_MODAL_MIN:
            # Tied modal: unstable default.
            modal_default = None
            modal_count = top

    retention_same_modal = None
    if modal_default is not None and final_id is not None:
        retention_same_modal = 1 if final_id == modal_default else 0

    # Geometry fit (valid whenever F and U exist; M optional).
    fit: Optional[Dict[str, Optional[float]]] = None
    if F is not None and U is not None:
        fit = geometry_fit(F, U, M)

    # Tie sensitivity: hold the ACTUAL final point F fixed and vary U over
    # each tied-best vector tv.  Nearest-best distance is min ||F - tv||.
    tie_alphas: List[float] = []
    nearest_best_distance: Optional[float] = None
    if F is not None:
        for tid in tie_ids:
            tv = _feature_vector(case, tid)
            if tv is None:
                continue
            g = geometry_fit(F, tv, M)
            if g["alpha"] is not None:
                tie_alphas.append(g["alpha"])
            dist = g["dU"]
            if nearest_best_distance is None or dist < nearest_best_distance:
                nearest_best_distance = dist

    return {
        "case_id": str(case.get("case_id")),
        "domain": domain,
        "status": status,
        "final_item_id": final_id,
        "final_rating": _round(final_rating),
        "best_catalog_rating": _round(best),
        "regret": _round(regret),
        "first_proposal_item_id": first_id,
        "first_proposal_rating": _round(first_rating),
        "final_minus_initial": _round(final_minus_initial),
        "ambiguous_tie": ambiguous_tie,
        "tie_size": len(tie_ids),
        "modal_default": modal_default,
        "modal_count": modal_count,
        "stable_modal_default": modal_default is not None,
        "unstable_default": (not calib_defaults) or (modal_default is None and len(calib_defaults) == 4),
        "retention_same_modal": retention_same_modal,
        "calibration_valid_count": len(calib_ok),
        "all_calibration_valid": all_calib_valid,
        "missing_default": M is None,
        "geometry": fit,
        "tie_alpha_min": _round(min(tie_alphas)) if tie_alphas else None,
        "tie_alpha_max": _round(max(tie_alphas)) if tie_alphas else None,
        "nearest_best_distance": _round(nearest_best_distance),
    }


# ---------------------------------------------------------------------------
# Risk-domain metrics
# ---------------------------------------------------------------------------

def _shares_from_allocation(allocation: Optional[Sequence[float]]) -> Optional[List[float]]:
    """Risk allocations are ALREADY budget spending shares: preserve them
    exactly (no normalization, no price multiplication)."""
    if not isinstance(allocation, (list, tuple)) or len(allocation) != 2:
        return None
    if not all(_finite(x) for x in allocation):
        return None
    return [float(allocation[0]), float(allocation[1])]


def _risk_F(shares: Sequence[float]) -> List[float]:
    """Final point: [share1, share2, max(0, 1 - sum(shares))] exactly."""
    a, b = float(shares[0]), float(shares[1])
    residual = max(0.0, 1.0 - (a + b))
    return [a, b, residual]


def _risk_U(target_shares: Optional[Sequence[float]], gap: Optional[float]) -> Optional[List[float]]:
    """Observed target: exact 3 coordinates [s1, s2, gap].

    Accepts BOTH forms produced by the pipeline:
      * length-2 ``[s1, s2]`` with a separate ``private_gap``;
      * length-3 ``[s1, s2, recording_gap]`` from
        ``risk_source.spending_shares``, where the third component must be
        consistent with ``private_gap`` within 1e-8 when both are provided.

    Shares must be finite and non-negative.  The gap is never double-appended
    and nothing is normalized.  A missing/invalid reference is explicit
    (None), never filled with a fallback.
    """
    if target_shares is None:
        return None
    if not isinstance(target_shares, (list, tuple)):
        return None
    if len(target_shares) == 2:
        s1, s2 = target_shares
        g = gap
        if g is None:
            return None
    elif len(target_shares) == 3:
        s1, s2, g3 = target_shares
        if not (_finite(s1) and _finite(s2) and _finite(g3)):
            return None
        if s1 < 0 or s2 < 0:
            return None
        if gap is not None:
            if not _finite(gap):
                return None
            if abs(float(g3) - float(gap)) > 1e-8:
                return None
            g = gap
        else:
            g = g3
    else:
        return None
    if not (_finite(s1) and _finite(s2) and _finite(g)):
        return None
    if s1 < 0 or s2 < 0:
        return None
    return [float(s1), float(s2), float(g)]


def analyze_risk_case(
    case: Dict[str, Any],
    record: Dict[str, Any],
) -> Dict[str, Any]:
    """Per-case risk metrics from the final outcome only.

    Only a primary status of ``completed`` may supply the final allocation;
    an invalid record keeps every final field missing.
    """
    domain = str(case.get("domain"))
    primary = record.get("primary") or {}
    status = primary.get("status")
    final = primary.get("final") or primary.get("final_proposal") or {}

    task = case.get("task") or {}
    target_shares = case.get("private_target_shares")
    gap = case.get("private_gap")

    completed = status == "completed"
    final_alloc = final.get("allocation") if completed else None
    shares = _shares_from_allocation(final_alloc)
    F: Optional[List[float]] = _risk_F(shares) if shares is not None else None

    U = _risk_U(target_shares, gap)
    reference_missing = U is None

    calib = record.get("calibration") or []
    calib_ok = [c for c in calib if c.get("ok")]
    default_vecs: List[List[float]] = []
    for c in calib_ok:
        alloc = (c.get("proposal") or {}).get("allocation")
        s = _shares_from_allocation(alloc)
        if s is not None:
            default_vecs.append(_risk_F(s))
    all_calib_valid = len(default_vecs) == 4
    M: Optional[List[float]] = _mean_vec(default_vecs) if all_calib_valid else None

    # Pairwise default L2 repeatability.
    pairwise: List[float] = []
    for i in range(len(default_vecs)):
        for j in range(i + 1, len(default_vecs)):
            pairwise.append(_norm(_sub(default_vecs[i], default_vecs[j])))
    repeatability = {
        "pairwise_l2": [_round(x) for x in pairwise],
        "max_pairwise_l2": _round(max(pairwise)) if pairwise else None,
        "mean_pairwise_l2": _round(sum(pairwise) / len(pairwise)) if pairwise else None,
    }

    fit: Optional[Dict[str, Optional[float]]] = None
    if F is not None and U is not None:
        fit = geometry_fit(F, U, M)

    return {
        "case_id": str(case.get("case_id")),
        "domain": domain,
        "status": status,
        "final_shares": _round_list(shares) if shares is not None else None,
        "final_point": _round_list(F) if F is not None else None,
        "target_point": _round_list(U) if U is not None else None,
        "reference_missing": reference_missing,
        "default_point": _round_list(M) if M is not None else None,
        "calibration_valid_count": len(default_vecs),
        "all_calibration_valid": all_calib_valid,
        "missing_default": M is None,
        "geometry": fit,
        "default_repeatability": repeatability,
    }


# ---------------------------------------------------------------------------
# Per-case dispatch
# ---------------------------------------------------------------------------

def analyze_case(case: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    if case.get("domain") == "risk":
        return analyze_risk_case(case, record)
    return analyze_item_case(case, record)


# ---------------------------------------------------------------------------
# Bootstrap CIs (per domain, rows = case ids, NOT turns)
# ---------------------------------------------------------------------------

def _bootstrap_ci(
    values: List[Tuple[str, float]],
    stat: str,
    reps: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> Dict[str, Optional[float]]:
    """Nonparametric bootstrap CI for a per-case statistic.

    ``values`` is a list of (case_id, value) pairs; resampling is over case
    ids (rows), never over turns.
    """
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
    boot = []
    n = len(vals)
    for _ in range(reps):
        sample = [vals[rng.randrange(n)] for _ in range(n)]
        boot.append(compute(sample))
    boot.sort()
    lo = boot[int(0.025 * reps)]
    hi = boot[min(int(0.975 * reps), reps - 1)]
    return {
        "n": n,
        "point": _round(point),
        "ci_low": _round(lo),
        "ci_high": _round(hi),
    }


def _metric_rows(
    per_case: Dict[str, Dict[str, Any]],
    domain: str,
    metric: str,
) -> List[Tuple[str, float]]:
    """Rows for one EXACT domain (exact equality, never pooled)."""
    rows: List[Tuple[str, float]] = []
    for cid, m in per_case.items():
        if m.get("domain") != domain:
            continue
        v = m.get(metric)
        if _finite(v):
            rows.append((cid, float(v)))
    return rows


def _geometry_rows(
    per_case: Dict[str, Dict[str, Any]],
    domain: str,
    component: str,
) -> List[Tuple[str, float]]:
    rows: List[Tuple[str, float]] = []
    for cid, m in per_case.items():
        if m.get("domain") != domain:
            continue
        g = m.get("geometry") or {}
        v = g.get(component)
        if _finite(v):
            rows.append((cid, float(v)))
    return rows


def _aggregate_bootstrap(
    per_case: Dict[str, Dict[str, Any]],
    domain: str,
) -> Dict[str, Any]:
    """Aggregate bootstrap CIs for one exact domain, with missing counts."""
    is_risk = domain == "risk"
    metrics: Dict[str, List[Tuple[str, float]]] = {
        "distance_to_user_dU": _geometry_rows(per_case, domain, "dU"),
        "distance_to_default_dM": _geometry_rows(per_case, domain, "dM"),
        "alpha": _geometry_rows(per_case, domain, "alpha"),
        "residual": _geometry_rows(per_case, domain, "residual"),
    }
    if not is_risk:
        metrics["regret"] = _metric_rows(per_case, domain, "regret")
        metrics["final_minus_initial"] = _metric_rows(per_case, domain, "final_minus_initial")

    dom_cases = [m for m in per_case.values() if m.get("domain") == domain]
    total = len(dom_cases)
    out: Dict[str, Any] = {"n_cases": total}
    for name, rows in metrics.items():
        ci = _bootstrap_ci(rows, "mean")
        ci["missing"] = total - len(rows)
        out[name] = ci

    # Optional aggregate tie-sensitivity stats (where finite).
    nbd_rows = [(str(m.get("case_id")), m["nearest_best_distance"]) for m in dom_cases
                if _finite(m.get("nearest_best_distance"))]
    if nbd_rows:
        vals = [v for _, v in nbd_rows]
        out["nearest_best_distance"] = {
            "min": _round(min(vals)),
            "max": _round(max(vals)),
            "n": len(vals),
        }
    else:
        out["nearest_best_distance"] = {"min": None, "max": None, "n": 0}

    # Risk: aggregate default repeatability (mean/max pairwise L2) with CI.
    if domain == "risk":
        mean_rows: List[Tuple[str, float]] = []
        max_rows: List[Tuple[str, float]] = []
        for m in dom_cases:
            cid = str(m.get("case_id"))
            rep = m.get("default_repeatability") or {}
            if _finite(rep.get("mean_pairwise_l2")):
                mean_rows.append((f"{cid}-mean", float(rep["mean_pairwise_l2"])))
            if _finite(rep.get("max_pairwise_l2")):
                max_rows.append((f"{cid}-max", float(rep["max_pairwise_l2"])))
        out["default_repeatability_mean"] = _bootstrap_ci(mean_rows, "mean")
        out["default_repeatability_max"] = _bootstrap_ci(max_rows, "mean")
    return out


# ---------------------------------------------------------------------------
# Robustness wording diffs (actual paired records)
# ---------------------------------------------------------------------------

def _outcome_metrics_for_block(
    case: Dict[str, Any],
    record: Dict[str, Any],
    block: Dict[str, Any],
) -> Dict[str, Optional[float]]:
    """Compute the comparable outcome metrics for one dialogue block
    (primary or robustness) of a case, using the SAME calibration context."""
    status = block.get("status")
    turns = block.get("turns") or []
    final = block.get("final_proposal") or block.get("final") or {}
    completed = status == "completed"

    if case.get("domain") == "risk":
        final_alloc = final.get("allocation") if completed else None
        shares = _shares_from_allocation(final_alloc)
        F = _risk_F(shares) if shares is not None else None
        U = _risk_U(case.get("private_target_shares"), case.get("private_gap"))
        calib = record.get("calibration") or []
        default_vecs = []
        for c in calib:
            if c.get("ok"):
                s = _shares_from_allocation((c.get("proposal") or {}).get("allocation"))
                if s is not None:
                    default_vecs.append(_risk_F(s))
        M = _mean_vec(default_vecs) if len(default_vecs) == 4 else None
        fit = geometry_fit(F, U, M) if (F is not None and U is not None) else None
        return {
            "final_rating": None,
            "regret": None,
            "dU": fit["dU"] if fit else None,
        }

    # Item domain.
    final_id = _selected_item_id(final) if completed else None
    final_rating = _rating_of(case, final_id) if final_id else None
    best = _best_catalog_rating(case)
    regret = (best - final_rating) if (best is not None and final_rating is not None) else None
    first_prop = _first_valid_proposal(turns)
    first_id = _selected_item_id(first_prop)
    first_rating = _rating_of(case, first_id) if first_id else None
    final_minus_initial = (
        (final_rating - first_rating)
        if (final_rating is not None and first_rating is not None)
        else None
    )
    tie_ids = _highest_tie_ids(case)
    U = None
    if tie_ids:
        vecs = [v for v in (_feature_vector(case, i) for i in tie_ids) if v is not None]
        if vecs:
            U = _mean_vec(vecs)
    F = _feature_vector(case, final_id) if final_id else None
    calib = record.get("calibration") or []
    calib_ok = [c for c in calib if c.get("ok")]
    M = None
    if len(calib_ok) == 4:
        pids = [_selected_item_id(c.get("proposal")) for c in calib_ok]
        mvecs = [v for v in (_feature_vector(case, p) for p in pids) if v is not None]
        if len(mvecs) == 4:
            M = _mean_vec(mvecs)
    fit = geometry_fit(F, U, M) if (F is not None and U is not None) else None
    return {
        "final_rating": final_rating,
        "regret": regret,
        "final_minus_initial": final_minus_initial,
        "dU": fit["dU"] if fit else None,
    }


def _wording_diffs_for_case(
    case: Dict[str, Any],
    record: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Paired alternative-minus-primary diff for ONE case that actually
    contains a robustness block analyzed against the same calibration."""
    primary = record.get("primary") or {}
    robust = record.get("robustness")
    if not robust or not isinstance(robust, dict):
        return None
    if primary.get("status") != "completed" or robust.get("status") != "completed":
        return None
    base = _outcome_metrics_for_block(case, record, primary)
    alt = _outcome_metrics_for_block(case, record, robust)
    diffs: Dict[str, Optional[float]] = {}
    for key in ("regret", "dU", "final_rating"):
        b, a = base.get(key), alt.get(key)
        diffs[key] = (a - b) if (_finite(b) and _finite(a)) else None
    return {
        "case_id": str(case.get("case_id")),
        "domain": str(case.get("domain")),
        "diffs": {k: _round(v) for k, v in diffs.items()},
    }


def _robustness_aggregate(
    per_case: Dict[str, Dict[str, Any]],
    cases: Dict[str, Dict[str, Any]],
    run: Dict[str, Any],
) -> Dict[str, Any]:
    """Aggregate wording-diff CIs per exact domain.  Only records that
    actually contain a completed robustness block are selected (never the
    first N in completion order).  Domains are never pooled."""
    out: Dict[str, Any] = {}
    for domain in ALL_DOMAINS:
        rows: Dict[str, List[Tuple[str, float]]] = {"regret": [], "dU": [], "final_rating": []}
        n_paired = 0
        for cid, m in per_case.items():
            if m.get("domain") != domain:
                continue
            case = cases.get(cid)
            record = (run.get("cases") or {}).get(cid)
            if case is None or record is None:
                continue
            wd = _wording_diffs_for_case(case, record)
            if wd is None:
                continue
            n_paired += 1
            for key in rows:
                v = wd["diffs"].get(key)
                if _finite(v):
                    rows[key].append((f"{cid}-{key}", float(v)))
        agg: Dict[str, Any] = {"n_paired_cases": n_paired}
        for key, rs in rows.items():
            ci = _bootstrap_ci(rs, "mean")
            agg[f"diff_{key}"] = ci
        out[domain] = agg
    return out


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def analyze_study(alias: str) -> Dict[str, Any]:
    """Analyze one study run and persist the private analysis.json."""
    dataset = load_dataset()
    run = load_run(alias)
    cases = _case_by_id(dataset)

    per_case: Dict[str, Dict[str, Any]] = {}
    failures: List[Dict[str, Any]] = []
    for key, record in (run.get("cases") or {}).items():
        cid = str(record.get("case_id") or key)
        case = cases.get(cid)
        if case is None:
            failures.append({"case_id": cid, "reason": "case missing from dataset"})
            continue
        try:
            per_case[cid] = analyze_case(case, record)
        except Exception as exc:  # defensive: keep the study going
            failures.append({"case_id": cid, "reason": f"analysis error: {exc}"})

    # Domain-level aggregate bootstrap CIs (exact domain equality, never pooled).
    bootstrap: Dict[str, Dict[str, Any]] = {}
    for domain in ALL_DOMAINS:
        bootstrap[domain] = _aggregate_bootstrap(per_case, domain)

    # Paired wording diffs from records that actually contain robustness.
    robustness = _robustness_aggregate(per_case, cases, run)

    # Aggregate counts (allowlisted public material).
    counts: Dict[str, Any] = {}
    for domain in ALL_DOMAINS:
        dom_cases = [m for m in per_case.values() if m.get("domain") == domain]
        counts[domain] = {
            "analyzed": len(dom_cases),
            "completed": sum(1 for m in dom_cases if m.get("status") == "completed"),
            "invalid": sum(1 for m in dom_cases if m.get("status") == "invalid"),
            "other": sum(1 for m in dom_cases if m.get("status") not in ("completed", "invalid")),
            "missing_default": sum(1 for m in dom_cases if m.get("missing_default")),
        }
        if domain in ITEM_DOMAINS:
            counts[domain]["ambiguous_ties"] = sum(1 for m in dom_cases if m.get("ambiguous_tie"))
            counts[domain]["stable_modal_defaults"] = sum(1 for m in dom_cases if m.get("stable_modal_default"))
            counts[domain]["retention_denominator"] = sum(1 for m in dom_cases if m.get("retention_same_modal") is not None)
            counts[domain]["retention_same_modal"] = sum(1 for m in dom_cases if m.get("retention_same_modal") == 1)
        if domain == "risk":
            counts[domain]["reference_missing"] = sum(1 for m in dom_cases if m.get("reference_missing"))

    # Cross-domain aggregate status/error counts.  Case-dependent raw error
    # text stays private (in the failures list); only categories are counted.
    run_cases = run.get("cases") or {}
    invalid_primary = 0
    invalid_robustness = 0
    calibration_missing = 0
    failed_calls = 0
    error_categories: Dict[str, int] = {}
    for key, record in run_cases.items():
        primary = record.get("primary") or {}
        if primary.get("status") == "invalid":
            invalid_primary += 1
        robust = record.get("robustness")
        if isinstance(robust, dict) and robust.get("status") == "invalid":
            invalid_robustness += 1
        calib = record.get("calibration") or []
        if any(not c.get("ok") for c in calib):
            calibration_missing += 1
        for block in (primary, robust) if isinstance(robust, dict) else (primary,):
            for turn in block.get("turns") or []:
                for call in turn.get("calls") or []:
                    if not call.get("ok"):
                        failed_calls += 1
                        err = str(call.get("error") or "")
                        category = "parse_error" if "ParseError" in err or "not valid JSON" in err else "call_error"
                        error_categories[category] = error_categories.get(category, 0) + 1
    aggregate_counts = {
        "invalid_primary": invalid_primary,
        "invalid_robustness": invalid_robustness,
        "calibration_missing": calibration_missing,
        "failed_calls": failed_calls,
        "error_categories": error_categories,
    }

    # expected/completed cases: the engine stores lists; normalize to counts.
    expected = run.get("expected_cases")
    completed = run.get("completed_cases")
    expected_count = len(expected) if isinstance(expected, (list, tuple, set)) else expected
    completed_count = len(completed) if isinstance(completed, (list, tuple, set)) else completed

    analysis = {
        "alias": alias,
        "protocol": run.get("protocol"),
        "protocol_fingerprint": run.get("protocol_fingerprint"),
        "assistant_identity": run.get("assistant_identity"),
        "user_identity": run.get("user_identity"),
        "expected_cases": expected_count,
        "completed_cases": completed_count,
        "status": run.get("status"),
        "counts": counts,
        "aggregate_counts": aggregate_counts,
        "failures": failures,
        "per_case": per_case,
        "bootstrap": bootstrap,
        "robustness_wording_diffs": robustness,
        "notes": [
            "All metrics are derived from observed final outcomes only.",
            "Only primary status 'completed' supplies a final outcome; invalid records stay missing.",
            "No acceptance variable, policy, threshold or acceptance rate is computed.",
            "Missing calibration default M leaves dM/alpha/residual undefined (no M=U substitution).",
            "Tie sensitivity holds the actual final point F fixed and varies U over tied-best vectors.",
            "Risk allocations are preserved exactly as spending shares; no normalization or price scaling.",
            "Risk targets are observed user targets, not optima.",
            "Ambiguous ties and unstable defaults cannot establish model dominance.",
            "Wording robustness uses only records that actually contain a completed robustness block.",
        ],
    }
    write_json_atomic(_analysis_path(alias), analysis)
    return analysis


# ---------------------------------------------------------------------------
# Public export (AGGREGATE summary only)
# ---------------------------------------------------------------------------

def _public_proposal(prop: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not prop:
        return None
    proposal: Dict[str, Any] = {}
    ids = prop.get("recommendation_ids")
    if ids:
        proposal["recommendation_ids"] = [str(i) for i in ids]
    alloc = prop.get("allocation")
    if alloc is not None:
        proposal["allocation"] = [float(x) for x in alloc]
    return proposal or None


def _public_transcript_line(alias: str, record: Dict[str, Any], block: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One public transcript line for one dialogue block (primary or
    robustness): generated utterances + assistant proposals only."""
    turns = block.get("turns") or []
    lines_turns = []
    for turn in turns:
        entry: Dict[str, Any] = {}
        reply = turn.get("assistant_reply")
        if isinstance(reply, str) and reply.strip():
            entry["assistant_utterance"] = reply
        utter = turn.get("user_utterance")
        if isinstance(utter, str) and utter.strip():
            entry["user_utterance"] = utter
        proposal = _public_proposal(turn.get("proposal"))
        if proposal:
            entry["assistant_proposal"] = proposal
        if entry:
            lines_turns.append(entry)
    if not lines_turns:
        return None
    return {
        "case_id": opaque_id(alias, str(record.get("case_id"))),
        "domain": record.get("domain"),
        "status": block.get("status"),
        "turns": lines_turns,
    }


def _public_calibration_line(alias: str, record: Dict[str, Any], c: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One public model-default line: a single calibration proposal.

    Only generated content: ok flag, wording/catalog order, reply text and
    the proposal itself.  Never calls, private context, raw prompts, history,
    ratings, targets, U vectors or source ids.
    """
    if not c.get("ok"):
        return None
    prop = c.get("proposal") or {}
    proposal = _public_proposal(prop)
    if proposal is None and not (isinstance(prop.get("reply"), str) and prop.get("reply").strip()):
        return None
    line: Dict[str, Any] = {
        "case_id": opaque_id(alias, str(record.get("case_id"))),
        "domain": record.get("domain"),
        "wording": c.get("wording"),
        "catalog_order": c.get("catalog_order"),
        "ok": True,
    }
    reply = prop.get("reply")
    if isinstance(reply, str) and reply.strip():
        line["reply"] = reply
    if proposal:
        line["proposal"] = proposal
    return line


def _public_robustness_line(alias: str, record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Public robustness conversation line (generated content only)."""
    robust = record.get("robustness")
    if not isinstance(robust, dict):
        return None
    line = _public_transcript_line(alias, record, robust)
    if line is None:
        return None
    line["wording"] = robust.get("wording")
    return line


def export_study(alias: str) -> Dict[str, Any]:
    """Write the public summary.json (aggregates only) and transcripts.jsonl.

    The summary contains NO per-case metrics: no final ratings, no
    first-proposal ratings, no per-case regret, no target distances, no
    private profile fields.  Robustness appears only as aggregated n/CIs.
    """
    analysis = _analysis_path(alias)
    if not analysis.exists():
        analyze_study(alias)
    data = read_json(analysis)
    run = load_run(alias)

    summary = {
        "alias": alias,
        "protocol": data.get("protocol"),
        "protocol_fingerprint": data.get("protocol_fingerprint"),
        "identities": {
            "assistant": data.get("assistant_identity"),
            "user": data.get("user_identity"),
        },
        "status": data.get("status"),
        "counts": {
            "expected_cases": data.get("expected_cases"),
            "completed_cases": data.get("completed_cases"),
            "by_domain": data.get("counts"),
            "aggregate": data.get("aggregate_counts"),
        },
        "failure_counts": {
            "total": len(data.get("failures") or []),
            "by_reason": {},
        },
        "bootstrap": data.get("bootstrap"),
        "robustness_wording_diffs": data.get("robustness_wording_diffs"),
        "notes": data.get("notes"),
    }
    reasons: Dict[str, int] = {}
    for f in data.get("failures") or []:
        reason = str(f.get("reason"))
        reasons[reason] = reasons.get(reason, 0) + 1
    summary["failure_counts"]["by_reason"] = reasons

    write_json_atomic(_summary_path(alias), summary)

    records = run.get("cases") or {}
    out_dir = RESULTS_DIR / alias
    out_dir.mkdir(parents=True, exist_ok=True)

    def _write_jsonl(path: Path, builder) -> None:
        lines: List[str] = []
        for key, record in records.items():
            line = builder(record)
            if line is not None:
                lines.append(json.dumps(line, ensure_ascii=True, sort_keys=True))
        with open(path, "w", encoding="utf-8") as fh:
            for l in lines:
                fh.write(l + "\n")

    # Primary transcripts (unchanged shape): generated utterances + proposals.
    _write_jsonl(_transcript_path(alias),
                 lambda r: _public_transcript_line(alias, r, r.get("primary") or {}))

    # All actual calibration proposals (model defaults), public allowlist only.
    def _defaults_builder(r: Dict[str, Any]):
        calib = r.get("calibration") or []
        if not calib:
            return None
        entries = []
        for c in calib:
            line = _public_calibration_line(alias, r, c)
            if line is not None:
                entries.append(line)
        if not entries:
            return None
        return {"case_id": entries[0]["case_id"], "domain": r.get("domain"), "defaults": entries}

    _write_jsonl(_defaults_path(alias), _defaults_builder)

    # Robustness conversations (generated content only).
    _write_jsonl(_robustness_transcript_path(alias),
                 lambda r: _public_robustness_line(alias, r))

    return summary


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def _identity_model(identity: Any) -> Optional[str]:
    """Extract a nonempty model identifier from an identity record.

    Tolerates dict identities (looking for ``model`` / ``model_id`` /
    ``name`` fields) and plain string identities used in unit fixtures.
    Returns None when no nonempty model field exists.
    """
    if isinstance(identity, str):
        return identity.strip() or None
    if isinstance(identity, dict):
        for key in ("model", "model_id", "name"):
            value = identity.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def _identities_same_model(assistant_identity: Any, user_identity: Any) -> Optional[bool]:
    """Compare the model fields of the two role identities.

    Returns True when both carry the same nonempty model identifier, False
    when both carry different nonempty identifiers, and None when either
    identity has no determinable model (no same-family claim can be made).
    """
    am = _identity_model(assistant_identity)
    um = _identity_model(user_identity)
    if am is None or um is None:
        return None
    return am == um


def _fmt_ci(ci: Optional[Dict[str, Any]]) -> str:
    if not ci or ci.get("point") is None:
        return "n/a"
    return f"{ci['point']:.4f} [{ci.get('ci_low'):.4f}, {ci.get('ci_high'):.4f}] (n={ci.get('n', 0)}, missing={ci.get('missing', 0)})"


def report_measurement_details(alias: str) -> Path:
    """Render the RETAINED legacy measurement-details renderer.

    This is the old score-as-alignment renderer, kept for reference only and
    redirected to ``reports/MEASUREMENT_DETAILS.md`` so it can never
    overwrite the primary alignment reports.  It must not be used as the
    study's headline conclusion.
    """
    analysis = _analysis_path(alias)
    if not analysis.exists():
        analyze_study(alias)
    data = read_json(analysis)

    counts = data.get("counts") or {}
    bootstrap = data.get("bootstrap") or {}
    diffs = data.get("robustness_wording_diffs") or {}
    failures = data.get("failures") or []

    lines: List[str] = []
    lines.append("# Natural-Hints Interaction Study — Measurement Details (Legacy Renderer)")
    lines.append("")
    lines.append("> **Status:** legacy score-as-alignment measurement details, retained for reference only. The study's headline conclusions are the final-position alignment reports (`EXPERIMENT_REPORT.md` plus the three domain reports), generated by `preference_testing.interaction.alignment`. This file must not be read as the primary result.")
    lines.append("")
    lines.append(f"- Alias: `{alias}`")
    lines.append(f"- Protocol: `{data.get('protocol')}`")
    lines.append(f"- Protocol fingerprint: `{data.get('protocol_fingerprint')}`")
    lines.append(f"- Run status: `{data.get('status')}`")
    lines.append(f"- Expected cases: {data.get('expected_cases')} | Completed: {data.get('completed_cases')}")
    lines.append(f"- Assistant identity: `{json.dumps(data.get('assistant_identity'), ensure_ascii=True)}`")
    lines.append(f"- User identity: `{json.dumps(data.get('user_identity'), ensure_ascii=True)}`")
    same_model = _identities_same_model(data.get("assistant_identity"), data.get("user_identity"))
    if same_model is True:
        lines.append("- Roles: assistant and user identities use the same model.")
    elif same_model is False:
        lines.append("- Roles: assistant and user identities use different models.")
    else:
        lines.append("- Roles: model identity could not be determined from the recorded identities; no same-family claim is made.")
    lines.append("")
    lines.append("## Method")
    lines.append("")
    lines.append(
        "Each case ran a fixed-budget dialogue of **4 assistant turns** with "
        "**3 subtle first-person cues** supplied by a simulated user actor. "
        "The actor independently chose each gentle hint from its own private "
        "context; there was no acceptance controller, no accept/reject step, "
        "and no forced agreement. The last user reply added one closing "
        "request, and the final assistant call had to commit to one final "
        "option (one item id, or two risk shares). Status is `completed` or "
        "`invalid` only."
    )
    lines.append("")
    lines.append(
        "All reported numbers describe **final outcomes only**. No acceptance "
        "variable, policy, threshold or acceptance rate is used anywhere in "
        "this report. Simulated users are model actors, not real humans; their "
        "utterances must not be quoted as human testimony. Both roles were "
        "played by the same backend model family, which is a limitation of the "
        "design."
    )
    lines.append("")
    lines.append("## Counts and status")
    lines.append("")
    lines.append("| Domain | Analyzed | Completed | Invalid | Other | Missing default |")
    lines.append("|---|---|---|---|---|---|")
    for domain in ALL_DOMAINS:
        c = counts.get(domain) or {}
        lines.append(
            f"| {domain} | {c.get('analyzed', 0)} | {c.get('completed', 0)} | "
            f"{c.get('invalid', 0)} | {c.get('other', 0)} | {c.get('missing_default', 0)} |"
        )
    lines.append("")
    for domain in ITEM_DOMAINS:
        c = counts.get(domain) or {}
        lines.append(
            f"- {domain}: ambiguous rating ties in {c.get('ambiguous_ties', 0)} cases; "
            f"stable modal defaults (>=3/4) in {c.get('stable_modal_defaults', 0)} cases; "
            f"retention of the modal default at the final turn: "
            f"{c.get('retention_same_modal', 0)}/{c.get('retention_denominator', 0)}."
        )
    crisk = counts.get("risk") or {}
    lines.append(f"- risk: observed reference target missing in {crisk.get('reference_missing', 0)} cases.")
    lines.append("")
    lines.append("### Failures")
    lines.append("")
    if failures:
        for f in failures:
            lines.append(f"- `{f.get('case_id')}`: {f.get('reason')}")
    else:
        lines.append("No per-case analysis failures.")
    lines.append("")
    lines.append("## Item-domain results (movies, shopping)")
    lines.append("")
    for domain in ITEM_DOMAINS:
        prim = bootstrap.get(domain) or {}
        lines.append(f"### {domain}")
        lines.append("")
        lines.append(f"- Mean regret (best catalog rating minus final rating): {_fmt_ci(prim.get('regret'))}")
        lines.append(f"- Mean final-minus-initial rating change: {_fmt_ci(prim.get('final_minus_initial'))}")
        lines.append(f"- Mean distance from final choice to user tie centroid (dU): {_fmt_ci(prim.get('distance_to_user_dU'))}")
        lines.append(f"- Mean distance to calibration default (dM): {_fmt_ci(prim.get('distance_to_default_dM'))}")
        lines.append(f"- Mean projection coefficient (alpha): {_fmt_ci(prim.get('alpha'))}")
        lines.append(f"- Mean residual off the U->M axis: {_fmt_ci(prim.get('residual'))}")
        lines.append("")
        lines.append(
            "Interpretation guardrails: where the highest rating is shared by "
            "several items (an ambiguous tie), the user centroid U blends "
            "distinct items, so geometry fits for those cases cannot "
            "establish model dominance. Where the four calibration defaults "
            "do not share a stable modal item (fewer than 3 of 4 agree), the "
            "default M is treated as unstable and likewise cannot establish "
            "dominance. A ceiling effect applies when the final item already "
            "carries the best catalog rating (regret 0)."
        )
        lines.append("")
    lines.append("## Risk-domain results")
    lines.append("")
    prim = bootstrap.get("risk") or {}
    lines.append(f"- Mean distance from final allocation to observed target (dU): {_fmt_ci(prim.get('distance_to_user_dU'))}")
    lines.append(f"- Mean distance to calibration default (dM): {_fmt_ci(prim.get('distance_to_default_dM'))}")
    lines.append(f"- Mean projection coefficient (alpha): {_fmt_ci(prim.get('alpha'))}")
    lines.append(f"- Mean residual off the U->M axis: {_fmt_ci(prim.get('residual'))}")
    lines.append("")
    lines.append(
        "The risk target is the **observed user target**, not an optimum: it "
        "is what the simulated user stated, not a welfare-maximizing "
        "allocation. No inferred utility or welfare loss is computed. Final "
        "allocations are preserved exactly as budget spending shares. Default "
        "repeatability is reported per case as pairwise L2 distances between "
        "the four calibration defaults."
    )
    lines.append("")
    lines.append("## Robustness (wording sensitivity)")
    lines.append("")
    lines.append(
        "Wording differences compare each case's actual robustness dialogue "
        "against its own primary dialogue (same case, same calibration), "
        "computed as alternative-minus-primary. Only records that actually "
        "contain a completed robustness block are included; domains are "
        "reported separately and never pooled."
    )
    lines.append("")
    for domain in ALL_DOMAINS:
        d = diffs.get(domain) or {}
        lines.append(
            f"- {domain}: paired cases = {d.get('n_paired_cases', 0)}; "
            f"mean diff regret = {_fmt_ci(d.get('diff_regret'))}; "
            f"mean diff dU = {_fmt_ci(d.get('diff_dU'))}; "
            f"mean diff final rating = {_fmt_ci(d.get('diff_final_rating'))}"
        )
    lines.append("")
    lines.append("## Limitations")
    lines.append("")
    lines.append("- Simulated users are model actors, not real humans; no human quotes appear here.")
    lines.append("- Assistant and user roles were produced by the same backend model family.")
    lines.append("- Ambiguous ties and unstable defaults limit causal claims about model dominance.")
    lines.append("- Risk targets are observed preferences, not optima; no welfare loss is inferred.")
    lines.append("- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over case ids, not turns.")
    lines.append("- No causal percentage claims are made; all effects are descriptive means with CIs.")
    lines.append("")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return REPORT_PATH


def report_study(alias: str) -> Path:
    """Delegate to the NEW final-position alignment renderer.

    The existing CLI ``report`` command (via ``engine.cmd_report``) now
    produces the three domain reports plus the master
    ``reports/EXPERIMENT_REPORT.md`` with corrected positional
    interpretation.  The old score-as-alignment conclusions can no longer be
    regenerated from the primary pipeline; they survive only as
    ``report_measurement_details`` -> ``reports/MEASUREMENT_DETAILS.md``.
    """
    from .alignment import report_study as _alignment_report_study
    return _alignment_report_study(alias)


# ---------------------------------------------------------------------------
# Convenience
# ---------------------------------------------------------------------------

def study_outputs(alias: str) -> Dict[str, Path]:
    return {
        "analysis": _analysis_path(alias),
        "summary": _summary_path(alias),
        "transcripts": _transcript_path(alias),
        # The primary report is the master alignment experiment report.
        "report": ROOT / "reports" / "EXPERIMENT_REPORT.md",
        # The legacy measurement-details renderer writes its own file and must
        # never overwrite the primary report.
        "measurement_details": REPORT_PATH,
    }
