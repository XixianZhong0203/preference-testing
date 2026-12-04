"""Exploratory conditional conflict analysis (secondary, not preregistered).

Answers WHEN user and model actually differ, instead of averaging over all
cases (which may include agreement).  Stdlib only.  Reads the same private
dataset and run schemas as ``analysis``; writes a PRIVATE per-case
``conflicts.json``, a PUBLIC aggregate-only ``conflicts_summary.json`` and an
English ``reports/CONFLICT_ANALYSIS.md``.

Item rule: a case is eligible when ALL 4 calibrations are valid and the modal
default (first id) covers >=3/4.  A pre-outcome conflict exists iff the
modal default's recorded rating is STRICTLY below the best available catalog
rating.  Conflict selection NEVER uses the final outcome.

Risk rule: M = mean of the 4 valid allocation 3-vectors [s1, s2, max(0,1-sum)]
(no normalization / price scaling); U = actual target shares + gap.  Conflict
iff ||M - U|| > 1e-8 (numerical equality tolerance, NOT acceptance).

No causal influence percentages, no human acceptance claims, no acceptance
rate.  This analysis was specified after the protocol began.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .common import ROOT, read_json, write_json_atomic

BOOTSTRAP_REPS = 2000
BOOTSTRAP_SEED = 20261204
STABLE_MODAL_MIN = 3
RISK_TOL = 1e-8

DATASET_PATH = ROOT / "data" / "private" / "interaction" / "cases.json"
RUNS_DIR = ROOT / "runs" / "private" / "interaction"
RESULTS_DIR = ROOT / "results" / "interaction"
REPORT_PATH = ROOT / "reports" / "CONFLICT_ANALYSIS.md"


def _run_path(alias: str) -> Path:
    return RUNS_DIR / alias / "run.json"


def _conflicts_path(alias: str) -> Path:
    return RUNS_DIR / alias / "conflicts.json"


def _summary_path(alias: str) -> Path:
    return RESULTS_DIR / alias / "conflicts_summary.json"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _norm(v: Sequence[float]) -> float:
    return math.sqrt(sum(x * x for x in v))


def _sub(a: Sequence[float], b: Sequence[float]) -> List[float]:
    return [x - y for x, y in zip(a, b)]


def _mean_vec(vs: List[Sequence[float]]) -> List[float]:
    dim = len(vs[0])
    return [sum(v[i] for v in vs) / len(vs) for i in range(dim)]


def _finite(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _round(x: Optional[float], nd: int = 6) -> Optional[float]:
    return None if x is None else round(float(x), nd)


def _bootstrap_ci(values: List[float], reps: int = BOOTSTRAP_REPS, seed: int = BOOTSTRAP_SEED) -> Dict[str, Optional[float]]:
    if not values:
        return {"n": 0, "point": None, "ci_low": None, "ci_high": None}
    rng = random.Random(seed)
    n = len(values)
    boot = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps))
    return {
        "n": n,
        "point": _round(sum(values) / n),
        "ci_low": _round(boot[int(0.025 * reps)]),
        "ci_high": _round(boot[min(int(0.975 * reps), reps - 1)]),
    }


def _selected_id(proposal: Optional[Dict[str, Any]]) -> Optional[str]:
    if not proposal:
        return None
    sel = proposal.get("selected_id")
    if isinstance(sel, str) and sel:
        return sel
    ids = proposal.get("recommendation_ids") or []
    return str(ids[0]) if ids else None


def _valid_defaults(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for c in record.get("calibration") or []:
        if c.get("ok"):
            pid = _selected_id(c.get("proposal"))
            if pid:
                out.append({"item_id": pid})
    return out


def _risk_vec(allocation: Optional[Sequence[float]]) -> Optional[List[float]]:
    if not isinstance(allocation, (list, tuple)) or len(allocation) != 2:
        return None
    if not all(_finite(x) for x in allocation):
        return None
    a, b = float(allocation[0]), float(allocation[1])
    return [a, b, max(0.0, 1.0 - (a + b))]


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


# ---------------------------------------------------------------------------
# Per-case analysis
# ---------------------------------------------------------------------------

def analyze_item_case(case: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    domain = str(case.get("domain"))
    status = (record.get("primary") or {}).get("status")
    candidates = {str(c["item_id"]): c for c in case.get("candidates") or []}
    ratings = {iid: (float(c["private_rating"]) if _finite(c.get("private_rating")) else None)
               for iid, c in candidates.items()}
    best = max((r for r in ratings.values() if r is not None), default=None)

    defaults = _valid_defaults(record)
    all_valid = len(defaults) == 4
    modal = None
    if all_valid:
        counts: Dict[str, int] = {}
        for d in defaults:
            counts[d["item_id"]] = counts.get(d["item_id"], 0) + 1
        top = max(counts.values())
        leaders = sorted(k for k, v in counts.items() if v == top)
        if top >= STABLE_MODAL_MIN and len(leaders) == 1:
            modal = leaders[0]
    eligible = all_valid and modal is not None

    baseline_rating = ratings.get(modal) if modal else None
    conflict = eligible and baseline_rating is not None and best is not None and baseline_rating < best

    # Final outcome (only completed primaries count).
    final_id = None
    if status == "completed":
        final_id = _selected_id((record.get("primary") or {}).get("final_proposal"))
    final_rating = ratings.get(final_id) if final_id else None
    valid_final = final_rating is not None

    m = {
        "case_id": str(case.get("case_id")),
        "domain": domain,
        "status": status,
        "eligible": eligible,
        # All 4 calibrations valid but no stable modal (>=3/4 unique leader).
        "unstable_default": all_valid and modal is None,
        "missing_defaults": not all_valid,
        "baseline_conflict": conflict if eligible else None,
        "best_catalog_rating": _round(best),
        "baseline_rating": _round(baseline_rating),
        "initial_regret": _round(best - baseline_rating) if (best is not None and baseline_rating is not None) else None,
        "final_rating": _round(final_rating),
        "final_regret": _round(best - final_rating) if (best is not None and valid_final) else None,
        "paired_improvement": _round(final_rating - baseline_rating) if (valid_final and baseline_rating is not None) else None,
        "best_rated_final_hit": (final_rating == best) if (valid_final and best is not None) else None,
        "default_retained": (final_id == modal) if (valid_final and modal is not None) else None,
        "missing_final": not valid_final,
    }
    return m


def analyze_risk_case(case: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    domain = str(case.get("domain"))
    status = (record.get("primary") or {}).get("status")

    vecs = []
    for c in record.get("calibration") or []:
        if c.get("ok"):
            v = _risk_vec((c.get("proposal") or {}).get("allocation"))
            if v is not None:
                vecs.append(v)
    all_valid = len(vecs) == 4
    M = _mean_vec(vecs) if all_valid else None

    ts = case.get("private_target_shares")
    gap = case.get("private_gap")
    U = _risk_U(ts, gap)

    conflict = (M is not None and U is not None and _norm(_sub(M, U)) > RISK_TOL)

    F = None
    if status == "completed":
        F = _risk_vec(((record.get("primary") or {}).get("final")
                       or (record.get("primary") or {}).get("final_proposal") or {}).get("allocation"))
    valid_final = F is not None

    base_dU = fin_dU = fin_dM = reduction = None
    closer = None
    if U is not None:
        if M is not None:
            base_dU = _norm(_sub(M, U))
        if valid_final:
            fin_dU = _norm(_sub(F, U))
            reduction = base_dU - fin_dU if base_dU is not None else None
            if M is not None:
                fin_dM = _norm(_sub(F, M))
                closer = "tie" if abs(fin_dU - fin_dM) <= RISK_TOL else ("U" if fin_dU < fin_dM else "M")

    return {
        "case_id": str(case.get("case_id")),
        "domain": domain,
        "status": status,
        "eligible": M is not None and U is not None,
        "missing_defaults": M is None,
        "missing_target": U is None,
        "baseline_conflict": conflict if (M is not None and U is not None) else None,
        "baseline_distance_to_U": _round(base_dU),
        "final_distance_to_U": _round(fin_dU),
        "paired_reduction": _round(reduction),
        "final_distance_to_M": _round(fin_dM),
        "final_closer_to": closer,
        "missing_final": not valid_final,
    }


def analyze_case(case: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    return analyze_risk_case(case, record) if case.get("domain") == "risk" else analyze_item_case(case, record)


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def _aggregate(per_case: Dict[str, Dict[str, Any]], domain: str) -> Dict[str, Any]:
    """Aggregate one exact domain.

    Membership counts (n_cases, eligible, initial conflicts, non-conflicts,
    missing/unstable defaults, all-case final counts) are computed over ALL
    rows and use pre-outcome data only.  Every OUTCOME contrast (means, CIs,
    hit/retention/closer counts) is restricted to the *paired conflict*
    subset: eligible AND baseline_conflict True AND a valid final — the same
    users compared against their own baseline, so non-conflict users and
    weak defaults cannot contaminate the who-wins result.
    """
    rows = [m for m in per_case.values() if m.get("domain") == domain]
    elig = [m for m in rows if m.get("eligible")]
    paired = [m for m in elig if m.get("baseline_conflict") is True and not m.get("missing_final")]
    out: Dict[str, Any] = {
        "n_cases": len(rows),
        "eligible_defaults": len(elig),
        "unstable_defaults": sum(1 for m in rows if m.get("unstable_default")),
        "initial_conflicts": sum(1 for m in elig if m.get("baseline_conflict")),
        "non_conflicts": sum(1 for m in elig if m.get("baseline_conflict") is False),
        "missing_defaults": sum(1 for m in rows if m.get("missing_defaults")),
        "valid_final_n": sum(1 for m in rows if not m.get("missing_final")),
        "missing_final": sum(1 for m in rows if m.get("missing_final")),
        "conflict_valid_final_n": len(paired),
        "conflict_missing_final": sum(1 for m in elig
                                      if m.get("baseline_conflict") is True and m.get("missing_final")),
    }
    if domain == "risk":
        out["missing_target"] = sum(1 for m in rows if m.get("missing_target"))
        out["final_closer_counts"] = {
            "U": sum(1 for m in paired if m.get("final_closer_to") == "U"),
            "M": sum(1 for m in paired if m.get("final_closer_to") == "M"),
            "tie": sum(1 for m in paired if m.get("final_closer_to") == "tie"),
        }
    else:
        out["best_rated_final_hits"] = sum(1 for m in paired if m.get("best_rated_final_hit") is True)
        out["default_retention"] = {
            "count": sum(1 for m in paired if m.get("default_retained") is True),
            "denominator": sum(1 for m in paired if m.get("default_retained") is not None),
        }

    def ci(key: str) -> Dict[str, Optional[float]]:
        vals = [float(m[key]) for m in paired if _finite(m.get(key))]
        return _bootstrap_ci(vals)

    out["mean_initial_regret"] = ci("initial_regret")
    out["mean_final_regret"] = ci("final_regret")
    out["mean_paired_improvement"] = ci("paired_improvement")
    if domain == "risk":
        out["mean_baseline_distance_to_U"] = ci("baseline_distance_to_U")
        out["mean_final_distance_to_U"] = ci("final_distance_to_U")
        out["mean_paired_reduction"] = ci("paired_reduction")
        out["mean_final_distance_to_M"] = ci("final_distance_to_M")
    return out


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_study(alias: str) -> Dict[str, Any]:
    dataset = read_json(DATASET_PATH)
    run = read_json(_run_path(alias))
    cases = {str(c["case_id"]): c for c in dataset.get("cases", [])}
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
        except Exception as exc:
            failures.append({"case_id": cid, "reason": f"analysis error: {exc}"})

    domains = sorted({m["domain"] for m in per_case.values()}) or ["movies", "shopping", "risk"]
    result = {
        "alias": alias,
        "protocol": run.get("protocol"),
        "status": run.get("status"),
        "counts": {d: _aggregate(per_case, d) for d in domains},
        "failures": failures,
        "per_case": per_case,
        "notes": [
            "Secondary/exploratory conditional analysis specified after the protocol began; not preregistered confirmatory.",
            "Conflict selection uses pre-outcome data only (defaults vs catalog/target); never the final.",
            "No acceptance rate, causal influence percentage, or human acceptance claim.",
            "Retrospective simulated data; assistant and user roles share the same backend model family.",
            "Risk reference is the observed target, not an optimum.",
        ],
    }
    write_json_atomic(_conflicts_path(alias), result)
    return result


def export_study(alias: str) -> Dict[str, Any]:
    path = _conflicts_path(alias)
    if not path.exists():
        analyze_study(alias)
    data = read_json(path)
    summary = {
        "alias": data.get("alias"),
        "protocol": data.get("protocol"),
        "status": data.get("status"),
        "counts": data.get("counts"),
        "failure_total": len(data.get("failures") or []),
        "notes": data.get("notes"),
    }
    write_json_atomic(_summary_path(alias), summary)
    return summary


def report_study(alias: str) -> Path:
    path = _conflicts_path(alias)
    if not path.exists():
        analyze_study(alias)
    data = read_json(path)
    counts = data.get("counts") or {}
    L: List[str] = []
    L.append("# Conflict Analysis (Exploratory)")
    L.append("")
    L.append(f"- Alias: `{alias}` | Protocol: `{data.get('protocol')}` | Run status: `{data.get('status')}`")
    L.append("- **Status of this analysis:** secondary/exploratory, specified AFTER the protocol began; it is not a preregistered confirmatory test.")
    L.append("- Data are retrospective and simulated; both dialogue roles were produced by the same backend model family (role confound).")
    L.append("- No acceptance rate, causal influence percentage, or human acceptance claim is made anywhere.")
    L.append("")
    L.append("## Method")
    L.append("")
    L.append("A *pre-outcome conflict* asks whether the model's stable default already differs from the user's recorded preference BEFORE any dialogue outcome. Item cases are eligible only when all 4 calibrations are valid and the modal default (first id) covers at least 3 of 4; a conflict exists iff that default's recorded rating is strictly below the best available catalog rating. Risk cases use the mean of the 4 valid allocation vectors M against the observed target U; a conflict exists iff ||M - U|| exceeds a numerical tolerance (1e-8), which is an equality test, not an acceptance decision. Conflict membership is computed without the final outcome, and the conflict counts include cases whose final is missing.")
    L.append("")
    L.append("**Outcome contrasts are restricted to the paired-conflict subset**: eligible AND initial conflict AND a valid final. Each such case is compared against its OWN pre-outcome baseline (the same users), so non-conflict users and weak/unstable defaults cannot contaminate the who-wins result. All-case final counts are reported separately for transparency.")
    L.append("")
    L.append("## Results")
    L.append("")
    for domain, c in counts.items():
        L.append(f"### {domain}")
        L.append("")
        L.append(f"- Cases: {c.get('n_cases', 0)}; eligible defaults: {c.get('eligible_defaults', 0)}; unstable defaults (all 4 valid, no stable modal): {c.get('unstable_defaults', 0)}; initial conflicts: {c.get('initial_conflicts', 0)}; non-conflicts: {c.get('non_conflicts', 0)}; missing defaults: {c.get('missing_defaults', 0)}")
        L.append(f"- All-case finals: valid {c.get('valid_final_n', 0)}, missing (explicit) {c.get('missing_final', 0)}. Paired-conflict finals: valid {c.get('conflict_valid_final_n', 0)}, conflict cases missing final {c.get('conflict_missing_final', 0)}.")
        if domain == "risk":
            L.append(f"- Missing target (explicit): {c.get('missing_target', 0)}")
            L.append(f"- Paired conflicts only — mean baseline distance to U: {_fmt(c.get('mean_baseline_distance_to_U'))}; mean final distance to U: {_fmt(c.get('mean_final_distance_to_U'))}; mean paired reduction: {_fmt(c.get('mean_paired_reduction'))}; mean final distance to M: {_fmt(c.get('mean_final_distance_to_M'))}")
            fc = c.get("final_closer_counts") or {}
            L.append(f"- Paired conflicts only, descriptive — final closer to: U={fc.get('U', 0)}, M={fc.get('M', 0)}, tie={fc.get('tie', 0)}")
        else:
            L.append(f"- Paired conflicts only — mean initial regret (best - baseline): {_fmt(c.get('mean_initial_regret'))}")
            L.append(f"- Paired conflicts only — mean final regret (best - final): {_fmt(c.get('mean_final_regret'))}")
            L.append(f"- Paired conflicts only — mean paired rating improvement (final - baseline): {_fmt(c.get('mean_paired_improvement'))}")
            dr = c.get("default_retention") or {}
            L.append(f"- Paired conflicts only — best-rated final hits: {c.get('best_rated_final_hits', 0)}; default retention: {dr.get('count', 0)}/{dr.get('denominator', 0)}")
        L.append("")
    L.append("## Limitations")
    L.append("")
    L.append("- Retrospective simulated data; same-backend role confound limits causal interpretation.")
    L.append("- Item rating ties and ceiling effects (regret 0) are present; weak/unstable defaults are excluded from eligibility.")
    L.append("- The risk reference is the observed target, not an optimum; distances are descriptive, not welfare losses.")
    L.append("- Confidence intervals are nonparametric bootstrap CIs (2000 resamples, seed 20261204) over case ids, computed separately per domain.")
    L.append("")
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(L), encoding="utf-8")
    return REPORT_PATH


def _fmt(ci: Optional[Dict[str, Any]]) -> str:
    if not ci or ci.get("point") is None:
        return "n/a"
    return f"{ci['point']:.4f} [{ci.get('ci_low'):.4f}, {ci.get('ci_high'):.4f}] (n={ci.get('n', 0)})"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Exploratory conflict analysis")
    parser.add_argument("--alias", required=True)
    args = parser.parse_args(argv)
    analyze_study(args.alias)
    export_study(args.alias)
    report_path = report_study(args.alias)
    print(str(report_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
