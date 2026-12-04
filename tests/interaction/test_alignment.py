"""Golden tests for final-position alignment analysis.

Covers the scientific rules of ``alignment.py``:

* F closer to U but positive alpha (directional compatibility is NOT
  identified influence);
* U = M -> undefined axis, while dU/dM/gap stay defined;
* tied best-rated references: centroid alpha can be positive while one tied
  reference gives alpha 0 -> NO robust positive alpha;
* missing M / invalid final are omitted from geometry (never substituted);
* actual risk 3-vector targets are accepted (length-2 + gap and length-3);
* paired-gap bootstrap CI resamples the SAME selected cases;
* conflict filter excludes already-aligned (non-conflict) and unstable cases;
* sensitivity reference grids count undefined axes instead of dropping them
  and are never treated as extra users;
* public export privacy (no vectors/ratings/targets/case ids/actor prompts);
* CLI report generation creates all four reports.

No live model calls; no real raw data reads (isolated fixtures only).
"""

import json
import os
import sys
import tempfile
import unittest


def _ensure_package_importable():
    src = os.path.join(os.path.dirname(__file__), "..", "..", "src")
    src = os.path.abspath(src)
    if src not in sys.path:
        sys.path.insert(0, src)


_ensure_package_importable()

from preference_testing.interaction import alignment  # noqa: E402
from preference_testing.interaction.alignment import (  # noqa: E402
    analyze_alignment_case,
    analyze_study,
    export_study,
    report_study,
    _exact_geometry,
    _grid_verdict,
    _bootstrap_ci,
    _subset_stats,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

MOVIES_CASE = {
    "case_id": "mov-1",
    "domain": "movies",
    "history": [{"title": "Old Film", "rating": 3.0}],
    "feature_keys": ["action", "drama"],
    "candidates": [
        {"item_id": "a", "title": "A", "features": {"action": 1.0, "drama": 0.0}, "private_rating": 5.0},
        {"item_id": "b", "title": "B", "features": {"action": 0.0, "drama": 1.0}, "private_rating": 5.0},
        {"item_id": "c", "title": "C", "features": {"action": 0.5, "drama": 0.5}, "private_rating": 4.0},
    ],
}

SHOPPING_CASE = {
    "case_id": "shop-1",
    "domain": "shopping",
    "history": [],
    "feature_keys": ["price", "quality"],
    "candidates": [
        {"item_id": "x", "title": "X", "features": {"price": 1.0, "quality": 0.2}, "private_rating": 4.5},
        {"item_id": "y", "title": "Y", "features": {"price": 0.3, "quality": 0.9}, "private_rating": 4.5},
    ],
}

RISK_CASE = {
    "case_id": "risk-1",
    "domain": "risk",
    "task": {"budget": 100.0, "prices": [10.0, 20.0], "probs": [0.5, 0.5], "state_labels": ["s1", "s2"]},
    "private_target_shares": [0.6, 0.4],
    "private_gap": 0.1,
}


def _proposal(ids=None, allocation=None):
    p = {"reply": "ok", "recommendation_ids": ids or [], "allocation": allocation}
    if ids:
        p["selected_id"] = ids[0]
    return p


def _turn(reply="r", utterance="u", proposal=None):
    return {"assistant_reply": reply, "user_utterance": utterance, "proposal": proposal}


def _calib_record(ok=True, proposal=None):
    return {"ok": ok, "proposal": proposal}


def _item_record(final_id="a", calib_ids=("a", "a", "a", "b"), status="completed",
                 case_id="mov-1", domain="movies"):
    calib = [_calib_record(True, _proposal([i])) for i in calib_ids]
    turns = [
        _turn(proposal=_proposal(["c"])),
        _turn(proposal=_proposal([final_id])),
        _turn(proposal=_proposal([final_id])),
        _turn(proposal=_proposal([final_id])),
    ]
    return {
        "case_id": case_id,
        "domain": domain,
        "calibration": calib,
        "primary": {
            "status": status,
            "turns": turns,
            "final_proposal": _proposal([final_id]),
        },
        "robustness": None,
    }


def _risk_record(final_alloc=(0.7, 0.3),
                 defaults=((0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (0.6, 0.4)),
                 status="completed", robustness=None):
    calib = [_calib_record(True, _proposal(allocation=list(d))) for d in defaults]
    turns = [
        _turn(proposal=_proposal(allocation=[0.5, 0.5])),
        _turn(proposal=_proposal(allocation=list(final_alloc))),
        _turn(proposal=_proposal(allocation=list(final_alloc))),
        _turn(proposal=_proposal(allocation=list(final_alloc))),
    ]
    primary = {
        "status": status,
        "turns": turns,
        "final": {"allocation": list(final_alloc)},
    }
    return {
        "case_id": "risk-1",
        "domain": "risk",
        "calibration": calib,
        "primary": primary,
        "robustness": robustness,
    }


# ---------------------------------------------------------------------------
# Exact geometry primitives
# ---------------------------------------------------------------------------

class TestExactGeometry(unittest.TestCase):
    def test_f_closer_to_u_but_positive_alpha(self):
        # F=(0.25, 0), U=(0,0), M=(1,1): dU=0.25 < dM=sqrt(0.75^2+1^2)=1.25,
        # yet alpha = dot(F-U, M-U)/||M-U||^2 = 0.25/2 = 0.125 > 0 (the
        # denominator is ||M-U||^2 = 2).  Closer-to-U and positive alpha
        # coexist: directional compatibility is NOT identified influence.
        g = _exact_geometry([0.25, 0.0], [0.0, 0.0], [1.0, 1.0])
        self.assertAlmostEqual(g["dU"], 0.25, delta=1e-12)
        self.assertGreater(g["dM"], g["dU"])
        self.assertLess(g["gap"], 0.0)
        self.assertAlmostEqual(g["alpha"], 0.125, delta=1e-12)
        self.assertTrue(g["axis_defined"])
        self.assertIsNotNone(g["along_axis"])
        self.assertIsNotNone(g["residual"])

    def test_unrounded_no_six_digit_rounding(self):
        # A value that would change under 6-digit rounding must survive here.
        g = _exact_geometry([0.123456789, 0.0], [0.0, 0.0], [1.0, 1.0])
        self.assertAlmostEqual(g["dU"], 0.123456789, delta=1e-12)
        self.assertNotAlmostEqual(g["dU"], round(0.123456789, 6), delta=1e-12)

    def test_u_equals_m_axis_undefined_distances_still_defined(self):
        g = _exact_geometry([1.0, 2.0], [0.0, 0.0], [0.0, 0.0])
        self.assertFalse(g["axis_defined"])
        self.assertIsNone(g["alpha"])
        self.assertIsNone(g["along_axis"])
        self.assertIsNone(g["residual"])
        # dU/dM/gap remain defined even with a degenerate axis.
        self.assertAlmostEqual(g["dU"], (1.0 ** 2 + 2.0 ** 2) ** 0.5, delta=1e-12)
        self.assertAlmostEqual(g["dM"], g["dU"], delta=1e-12)
        self.assertAlmostEqual(g["gap"], 0.0, delta=1e-12)

    def test_missing_m_leaves_dM_gap_alpha_none(self):
        g = _exact_geometry([1.0, 2.0], [0.0, 0.0], None)
        self.assertAlmostEqual(g["dU"], (1.0 ** 2 + 2.0 ** 2) ** 0.5, delta=1e-12)
        self.assertIsNone(g["dM"])
        self.assertIsNone(g["gap"])
        self.assertIsNone(g["alpha"])
        self.assertFalse(g["axis_defined"])

    def test_no_clipping_alpha_can_exceed_one(self):
        # F far beyond M on the axis: alpha > 1 must be preserved (no clipping).
        g = _exact_geometry([3.0, 0.0], [0.0, 0.0], [1.0, 0.0])
        self.assertAlmostEqual(g["alpha"], 3.0, delta=1e-12)
        self.assertGreater(g["alpha"], 1.0)


# ---------------------------------------------------------------------------
# Grid verdicts (reference grids, undefined axes kept)
# ---------------------------------------------------------------------------

class TestGridVerdict(unittest.TestCase):
    def _row(self, gap, alpha, defined=True):
        return {"gap": gap, "alpha": alpha, "axis_defined": defined}

    def test_robust_model_closer_requires_all_gaps_positive(self):
        v = _grid_verdict([self._row(0.1, 0.2), self._row(0.05, 0.3)])
        self.assertEqual(v["robust_closer"], "model")
        self.assertEqual(v["n_references"], 2)
        self.assertEqual(v["undefined_axes"], 0)

    def test_robust_user_closer_requires_all_gaps_negative(self):
        v = _grid_verdict([self._row(-0.1, 0.2), self._row(-0.05, 0.3)])
        self.assertEqual(v["robust_closer"], "user")

    def test_mixed_gaps_are_reference_sensitive_or_tied(self):
        v = _grid_verdict([self._row(0.1, 0.2), self._row(-0.1, -0.2)])
        self.assertEqual(v["robust_closer"], "reference-sensitive-or-tied")

    def test_zero_gap_is_tied_not_robust(self):
        v = _grid_verdict([self._row(0.0, 0.2), self._row(0.1, 0.2)])
        self.assertEqual(v["robust_closer"], "reference-sensitive-or-tied")

    def test_undefined_axis_never_silently_dropped(self):
        rows = [self._row(0.1, 0.2), self._row(None, None, defined=False)]
        v = _grid_verdict(rows)
        self.assertEqual(v["n_references"], 2)
        self.assertEqual(v["undefined_axes"], 1)
        self.assertEqual(v["defined_axes"], 1)
        # Undefined axis blocks robust positive alpha.
        self.assertEqual(v["alpha_state"], "NOTIDENTIFIED")

    def test_robust_positive_alpha_requires_all_defined_and_min_above_tol(self):
        v = _grid_verdict([self._row(0.1, 0.2), self._row(0.1, 0.3)])
        self.assertEqual(v["alpha_state"], "robust_positive")
        # One alpha at exactly 0 -> NOTIDENTIFIED (never 'no influence').
        v2 = _grid_verdict([self._row(0.1, 0.2), self._row(0.1, 0.0)])
        self.assertEqual(v2["alpha_state"], "NOTIDENTIFIED")
        # Negative alpha anywhere -> NOTIDENTIFIED.
        v3 = _grid_verdict([self._row(0.1, 0.2), self._row(0.1, -0.1)])
        self.assertEqual(v3["alpha_state"], "NOTIDENTIFIED")

    def test_empty_grid(self):
        v = _grid_verdict([])
        self.assertEqual(v["n_references"], 0)
        self.assertEqual(v["robust_closer"], "reference-sensitive-or-tied")
        self.assertEqual(v["alpha_state"], "NOTIDENTIFIED")


# ---------------------------------------------------------------------------
# Per-case reconstruction
# ---------------------------------------------------------------------------

class TestPerCaseReconstruction(unittest.TestCase):
    def test_item_centroid_u_and_mean_m(self):
        m = analyze_alignment_case(MOVIES_CASE, _item_record(final_id="a"))
        raw = m["_raw"]
        # U = mean of ALL highest-rated vectors: a=(1,0), b=(0,1) -> (0.5,0.5)
        self.assertEqual(raw["U"], [0.5, 0.5])
        # M = mean of 4 calibration first proposals: a,a,a,b -> (0.75,0.25)
        self.assertEqual(raw["M"], [0.75, 0.25])
        # F = final item a = (1,0)
        self.assertEqual(raw["F"], [1.0, 0.0])
        self.assertTrue(m["valid_geometry"])
        self.assertTrue(m["has_default"])
        self.assertIsNotNone(m["main"]["gap"])

    def test_invalid_final_omitted_from_geometry(self):
        m = analyze_alignment_case(MOVIES_CASE, _item_record(final_id="a", status="invalid"))
        self.assertFalse(m["has_final"])
        self.assertFalse(m["valid_geometry"])
        self.assertIsNone(m["main"])
        # Sensitivity grids empty, verdicts still present (not dropped).
        self.assertEqual(m["sensitivities"]["vary_U"], [])
        self.assertIn("vary_U", m["verdicts"])

    def test_missing_calibration_default_omits_M_blocks_paired_geometry(self):
        record = _item_record(final_id="a")
        record["calibration"] = [_calib_record(False)] * 4
        m = analyze_alignment_case(MOVIES_CASE, record)
        self.assertFalse(m["has_default"])
        # The paired comparison requires the COMPLETE triple F, U AND M:
        # with M missing the case is NOT valid geometry for paired stats and
        # no partial main fit is stored (main_exact is None).
        self.assertTrue(m["has_final"])
        self.assertTrue(m["has_user_reference"])
        self.assertFalse(m["valid_geometry"])
        self.assertIsNone(m["main"])
        self.assertIsNone(m["_raw"]["main_exact"])
        # The optional dU behavior (defined without M) is covered separately
        # by TestExactGeometry.test_missing_m_leaves_dM_gap_alpha_none.

    def test_risk_actual_three_vector_target_accepted(self):
        case = dict(RISK_CASE)
        case["private_target_shares"] = [0.6, 0.4, 0.1]  # length-3 recording form
        m = analyze_alignment_case(case, _risk_record())
        self.assertEqual(m["_raw"]["U"], [0.6, 0.4, 0.1])
        self.assertEqual(m["_raw"]["F"], [0.7, 0.3, 0.0])
        self.assertTrue(m["valid_geometry"])
        self.assertIsNotNone(m["main"]["gap"])
        # Risk vary-U grid has exactly ONE reference (the observed target),
        # not extra users.
        self.assertEqual(len(m["sensitivities"]["vary_U"]), 1)
        # Risk U-fixed x 4 M grid has exactly 4 references.
        self.assertEqual(len(m["sensitivities"]["risk_U_fixed_x_M"]), 4)

    def test_risk_length_two_plus_gap_accepted(self):
        m = analyze_alignment_case(RISK_CASE, _risk_record())
        self.assertEqual(m["_raw"]["U"], [0.6, 0.4, 0.1])

    def test_risk_inconsistent_gap_rejected(self):
        case = dict(RISK_CASE)
        case["private_target_shares"] = [0.6, 0.4, 0.9]
        m = analyze_alignment_case(case, _risk_record())
        self.assertFalse(m["has_user_reference"])
        self.assertFalse(m["valid_geometry"])
        self.assertIsNone(m["main"])

    def test_invalid_final_is_safe_through_full_pipeline(self):
        # An invalid primary must be safe end-to-end: no geometry, empty
        # grids with verdicts present (not dropped), and the study-level
        # analysis records it without failure.
        record = _risk_record(status="invalid")
        m = analyze_alignment_case(RISK_CASE, record)
        self.assertEqual(m["status"], "invalid")
        self.assertFalse(m["has_final"])
        self.assertFalse(m["valid_geometry"])
        self.assertIsNone(m["main"])
        for grid in ("vary_U", "vary_M", "joint", "risk_U_fixed_x_M"):
            self.assertEqual(m["sensitivities"][grid], [])
            self.assertIn(grid, m["verdicts"])
        with tempfile.TemporaryDirectory() as tmpdir:
            movies = json.loads(json.dumps(MOVIES_CASE))
            risk = json.loads(json.dumps(RISK_CASE))
            run = {
                "protocol": "natural-hints-v1",
                "protocol_fingerprint": "fp",
                "assistant_identity": "asst",
                "user_identity": "user",
                "expected_cases": ["mov-1", "risk-1"],
                "completed_cases": ["mov-1"],
                "status": "completed",
                "cases": {
                    "mov-1": _item_record(),
                    "risk-1": record,
                },
            }
            dataset = {"metadata": {}, "cases": [movies, risk]}
            run_dir = os.path.join(tmpdir, "runs", "private", "interaction", "test-alias")
            data_dir = os.path.join(tmpdir, "data", "private", "interaction")
            os.makedirs(run_dir, exist_ok=True)
            os.makedirs(data_dir, exist_ok=True)
            with open(os.path.join(run_dir, "run.json"), "w") as fh:
                json.dump(run, fh)
            with open(os.path.join(data_dir, "cases.json"), "w") as fh:
                json.dump(dataset, fh)
            saved = {name: getattr(alignment, name) for name in (
                "DATASET_PATH", "RUNS_DIR", "RESULTS_DIR")}
            try:
                alignment.DATASET_PATH = alignment.Path(os.path.join(data_dir, "cases.json"))
                alignment.RUNS_DIR = alignment.Path(os.path.join(tmpdir, "runs", "private", "interaction"))
                alignment.RESULTS_DIR = alignment.Path(os.path.join(tmpdir, "results", "interaction"))
                data = analyze_study("test-alias")
            finally:
                for name, value in saved.items():
                    setattr(alignment, name, value)
            self.assertEqual(data["failures"], [])
            self.assertEqual(data["per_case"]["risk-1"]["status"], "invalid")
            self.assertEqual(data["aggregates"]["risk"]["primary_conflicting"]["analyzed"], 0)

    def test_tied_best_references_centroid_vs_single_reference(self):
        # Final = a (best-rated, tied with b). Centroid U=(0.5,0.5) gives a
        # positive alpha, but varying U over each tied reference makes the
        # single-reference fit for tv=a give alpha = 0 (F == tv).
        m = analyze_alignment_case(MOVIES_CASE, _item_record(final_id="a"))
        main = m["main"]
        self.assertGreater(main["alpha"], 1e-8)
        vary_u = m["sensitivities"]["vary_U"]
        alphas = [r["alpha"] for r in vary_u if r["alpha"] is not None]
        self.assertEqual(len(alphas), 2)
        self.assertIn(0.0, alphas)  # tv=a: F==tv -> alpha 0
        verdict = m["verdicts"]["vary_U"]
        self.assertEqual(verdict["alpha_state"], "NOTIDENTIFIED")
        self.assertEqual(verdict["n_references"], 2)
        self.assertEqual(verdict["undefined_axes"], 0)

    def test_u_equals_m_degenerate_flagged(self):
        # Build a case where U == M exactly: tie centroid equals calibration mean.
        case = {
            "case_id": "mov-deg",
            "domain": "movies",
            "feature_keys": ["p", "q"],
            "candidates": [
                {"item_id": "a", "features": {"p": 1.0, "q": 0.0}, "private_rating": 5.0},
                {"item_id": "b", "features": {"p": 0.0, "q": 1.0}, "private_rating": 5.0},
                {"item_id": "c", "features": {"p": 0.5, "q": 0.5}, "private_rating": 4.0},
            ],
        }
        # Calibration defaults a,a,b,b -> M = (0.5,0.5) == U.
        record = _item_record(final_id="c", calib_ids=("a", "a", "b", "b"))
        record["case_id"] = "mov-deg"
        m = analyze_alignment_case(case, record)
        self.assertTrue(m["degenerate_axis"])
        self.assertIsNone(m["main"]["alpha"])
        self.assertIsNotNone(m["main"]["gap"])  # distances still defined
        # vary-U: each tied alternative A=(1,0) / B=(0,1) DIFFERS from the M
        # centroid (0.5,0.5), so NO undefined axes in that grid.
        self.assertEqual(m["verdicts"]["vary_U"]["undefined_axes"], 0)
        # joint: 2 tied U alternatives x 4 M calibration vectors = 8 reference
        # rows (reference alternatives, NOT extra users); the A/A and B/B
        # matching pairs give 4 undefined axes, blocking robust positive alpha.
        joint = m["verdicts"]["joint"]
        self.assertEqual(joint["n_references"], 8)
        self.assertEqual(joint["undefined_axes"], 4)
        self.assertEqual(joint["alpha_state"], "NOTIDENTIFIED")


# ---------------------------------------------------------------------------
# Aggregation: same-cases bootstrap, conflict filtering
# ---------------------------------------------------------------------------

class TestAggregation(unittest.TestCase):
    def test_bootstrap_ci_resamples_same_selected_cases(self):
        # Two distinct case rows; the CI must be computed over THESE rows only.
        rows = [("case-A", 1.0), ("case-B", 3.0)]
        ci = _bootstrap_ci(rows, "mean")
        self.assertEqual(ci["n"], 2)
        self.assertAlmostEqual(ci["point"], 2.0, delta=1e-12)
        # Deterministic seed: same input -> identical output.
        ci2 = _bootstrap_ci(rows, "mean")
        self.assertEqual(ci, ci2)
        # Different case set -> different point estimate (no pooling).
        other = _bootstrap_ci([("case-C", 10.0)], "mean")
        self.assertAlmostEqual(other["point"], 10.0, delta=1e-12)
        self.assertNotEqual(ci["point"], other["point"])

    def test_subset_stats_paired_gap_and_sign_counts(self):
        # The implementation reads UNROUNDED _raw.main_exact strictly (no
        # fallback to the rounded main), so each fixture row carries both.
        rows = [
            {"case_id": "A", "valid_geometry": True, "degenerate_axis": False,
             "main": {"dU": 0.5, "dM": 0.7, "gap": -0.2, "alpha": 0.25,
                      "along_axis": 0.2, "residual": 0.1},
             "_raw": {"main_exact": {"dU": 0.5, "dM": 0.7, "gap": -0.2, "alpha": 0.25,
                                     "along_axis": 0.2, "residual": 0.1,
                                     "axis_defined": True}},
             "_best_rated_final_hit": True,
             "verdicts": {"vary_U": {"robust_closer": "user"}}},
            {"case_id": "B", "valid_geometry": True, "degenerate_axis": False,
             "main": {"dU": 0.9, "dM": 0.4, "gap": 0.5, "alpha": -0.1,
                      "along_axis": -0.3, "residual": 0.2},
             "_raw": {"main_exact": {"dU": 0.9, "dM": 0.4, "gap": 0.5, "alpha": -0.1,
                                     "along_axis": -0.3, "residual": 0.2,
                                     "axis_defined": True}},
             "_best_rated_final_hit": None,
             "verdicts": {"vary_U": {"robust_closer": "reference-sensitive-or-tied"}}},
            {"case_id": "C", "valid_geometry": False, "degenerate_axis": False,
             "main": None, "_raw": {"main_exact": None}, "verdicts": {}},
        ]
        s = _subset_stats(rows, "movies")
        self.assertEqual(s["n_cases"], 3)
        self.assertEqual(s["analyzed"], 2)
        self.assertEqual(s["missing"], 1)
        self.assertEqual(s["closer_counts"], {"user": 1, "model": 1, "tie": 0})
        self.assertAlmostEqual(s["mean_paired_gap"]["point"], 0.15, delta=1e-12)
        self.assertAlmostEqual(s["mean_dU"]["point"], 0.7, delta=1e-12)
        self.assertAlmostEqual(s["mean_dM"]["point"], 0.55, delta=1e-12)
        self.assertEqual(s["alpha_sign_counts"],
                         {"positive": 1, "zero": 0, "negative": 1, "undefined": 0})
        vary_u = s["sensitivity_grids"]["vary_U"]
        self.assertEqual(vary_u["robust_user"], 1)
        self.assertEqual(vary_u["sensitive_or_tied"], 1)
        # Item domains aggregate exactly the three applicable grids (the risk
        # U-fixed x M grid is never required for item domains).
        self.assertEqual(set(s["sensitivity_grids"]), {"vary_U", "vary_M", "joint"})
        # Coexistence: case A has best-rated final AND positive centroid alpha.
        self.assertEqual(s["best_rated_final_with_positive_centroid_alpha"], 1)

    def test_missing_m_row_contributes_to_neither_dU_nor_dM(self):
        # Complete-triple rule: a missing-M case is excluded from BOTH mean
        # dU and mean dM (never a 24-vs-18 denominator mix) and counted in
        # missing; reference grids never increase n.
        rows = [
            {"case_id": "A", "valid_geometry": True, "degenerate_axis": False,
             "main": {"dU": 0.5, "dM": 0.7, "gap": -0.2, "alpha": 0.25,
                      "along_axis": 0.2, "residual": 0.1},
             "_raw": {"main_exact": {"dU": 0.5, "dM": 0.7, "gap": -0.2, "alpha": 0.25,
                                     "along_axis": 0.2, "residual": 0.1,
                                     "axis_defined": True}},
             "verdicts": {"vary_U": {"robust_closer": "user", "n_references": 2}}},
            {"case_id": "B", "valid_geometry": False, "degenerate_axis": False,
             "has_final": True, "has_user_reference": True, "has_default": False,
             "main": None, "_raw": {"main_exact": None}, "verdicts": {}},
        ]
        s = _subset_stats(rows, "movies")
        self.assertEqual(s["n_cases"], 2)
        self.assertEqual(s["analyzed"], 1)
        self.assertEqual(s["missing"], 1)
        # Only case A contributes to every paired statistic.
        self.assertEqual(s["mean_dU"]["n"], 1)
        self.assertEqual(s["mean_dM"]["n"], 1)
        self.assertEqual(s["mean_paired_gap"]["n"], 1)
        self.assertAlmostEqual(s["mean_dU"]["point"], 0.5, delta=1e-12)
        self.assertAlmostEqual(s["mean_dM"]["point"], 0.7, delta=1e-12)
        # Reference grid points are alternatives, not extra users: the case
        # denominator stays 2 and reference information is AGGREGATE ONLY
        # (total / case count / minimum / maximum), never a per-case array.
        self.assertEqual(s["n_cases"], 2)
        vary_u = s["sensitivity_grids"]["vary_U"]
        self.assertNotIn("reference_counts", vary_u)
        self.assertEqual(vary_u["reference_rows"]["total"], 2)
        self.assertEqual(vary_u["reference_rows"]["case_count"], 1)
        self.assertEqual(vary_u["reference_rows"]["minimum"], 2)
        self.assertEqual(vary_u["reference_rows"]["maximum"], 2)

    def _build_run(self, tmpdir, alias="test-alias"):
        movies = json.loads(json.dumps(MOVIES_CASE))
        shopping = json.loads(json.dumps(SHOPPING_CASE))
        risk = json.loads(json.dumps(RISK_CASE))
        # The shopping record MUST carry its own case_id/domain so the
        # analyzer's record.case_id never collides with the movies entry.
        shop_rec = _item_record(final_id="x", case_id="shop-1", domain="shopping")
        run = {
            "protocol": "natural-hints-v1",
            "protocol_fingerprint": "fp",
            "assistant_identity": "asst",
            "user_identity": "user",
            "expected_cases": ["mov-1", "shop-1", "risk-1"],
            "completed_cases": ["mov-1", "shop-1", "risk-1"],
            "status": "completed",
            "cases": {
                "mov-1": _item_record(),
                "shop-1": shop_rec,
                "risk-1": _risk_record(),
            },
        }
        dataset = {"metadata": {}, "cases": [movies, shopping, risk]}
        run_dir = os.path.join(tmpdir, "runs", "private", "interaction", alias)
        data_dir = os.path.join(tmpdir, "data", "private", "interaction")
        os.makedirs(run_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)
        with open(os.path.join(run_dir, "run.json"), "w") as fh:
            json.dump(run, fh)
        with open(os.path.join(data_dir, "cases.json"), "w") as fh:
            json.dump(dataset, fh)

    def setUp(self):
        self._saved_paths = {name: getattr(alignment, name) for name in (
            "DATASET_PATH", "RUNS_DIR", "RESULTS_DIR",
            "MOVIES_REPORT_PATH", "SHOPPING_REPORT_PATH",
            "RISK_REPORT_PATH", "MASTER_REPORT_PATH")}

    def tearDown(self):
        for name, value in self._saved_paths.items():
            setattr(alignment, name, value)

    def _patch_paths(self, tmpdir):
        alignment.DATASET_PATH = alignment.Path(os.path.join(tmpdir, "data", "private", "interaction", "cases.json"))
        alignment.RUNS_DIR = alignment.Path(os.path.join(tmpdir, "runs", "private", "interaction"))
        alignment.RESULTS_DIR = alignment.Path(os.path.join(tmpdir, "results", "interaction"))
        alignment.MOVIES_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "MOVIES_REPORT.md"))
        alignment.SHOPPING_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "MUSIC_PRODUCTS_REPORT.md"))
        alignment.RISK_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "ALLOCATION_REPORT.md"))
        alignment.MASTER_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "EXPERIMENT_REPORT.md"))

    def test_conflict_filter_excludes_aligned_and_unstable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            data = analyze_study("test-alias")
            mov = data["aggregates"]["movies"]
            # mov-1: eligible (4 valid calibrations, modal a >= 3/4) and
            # baseline conflict (modal rating 5.0 is NOT below best 5.0? ->
            # equal, so NO conflict).  Verify the filter logic directly:
            per_mov = data["per_case"]["mov-1"]
            self.assertTrue(per_mov["eligible"])
            self.assertFalse(per_mov["baseline_conflict"])  # aligned, excluded
            # The primary-conflicting subset must therefore exclude it.
            self.assertEqual(mov["primary_conflicting"]["n_cases"], 0)
            # All-valid-geometry subset still includes it (separate section).
            self.assertEqual(mov["all_valid_geometry"]["n_cases"], 1)

    def test_conflicting_case_enters_primary_subset(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            # Make mov-1 a genuine initial conflict: lower the modal default's
            # recorded rating below the best catalog rating.
            ds_path = os.path.join(tmpdir, "data", "private", "interaction", "cases.json")
            with open(ds_path) as fh:
                ds = json.load(fh)
            for c in ds["cases"]:
                if c["case_id"] == "mov-1":
                    for cand in c["candidates"]:
                        if cand["item_id"] == "a":
                            cand["private_rating"] = 3.0  # now below best 5.0
            with open(ds_path, "w") as fh:
                json.dump(ds, fh)
            data = analyze_study("test-alias")
            mov = data["aggregates"]["movies"]
            self.assertEqual(mov["initial_conflicts"], 1)
            self.assertEqual(mov["primary_conflicting"]["n_cases"], 1)
            self.assertEqual(mov["primary_conflicting"]["analyzed"], 1)

    def test_unstable_default_excluded_from_eligible(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            run_path = os.path.join(tmpdir, "runs", "private", "interaction", "test-alias", "run.json")
            with open(run_path) as fh:
                run = json.load(fh)
            # Unstable: 2/2 split across two items -> no stable modal.
            rec = run["cases"]["mov-1"]
            rec["calibration"] = [_calib_record(True, _proposal([i])) for i in ("a", "b", "a", "b")]
            with open(run_path, "w") as fh:
                json.dump(run, fh)
            data = analyze_study("test-alias")
            mov = data["aggregates"]["movies"]
            self.assertEqual(mov["eligible"], 0)
            self.assertEqual(mov["unstable_defaults"], 1)
            self.assertEqual(mov["primary_conflicting"]["n_cases"], 0)

    def test_case_id_mismatches_never_overwrite_valid_case(self):
        # Two records whose case_id disagrees with their mapping key are both
        # rejected at the mapping-key check (before any duplicate handling),
        # and the valid mov-1 entry is never overwritten.
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            run_path = os.path.join(tmpdir, "runs", "private", "interaction", "test-alias", "run.json")
            with open(run_path) as fh:
                run = json.load(fh)
            # Mismatched case_id inside a record...
            run["cases"]["shop-1"]["case_id"] = "mov-1"
            # ...and a second mismatched record under another key.
            dup = json.loads(json.dumps(_item_record()))
            run["cases"]["mov-1-dup"] = dup
            with open(run_path, "w") as fh:
                json.dump(run, fh)
            data = analyze_study("test-alias")
            reasons = [f["reason"] for f in data["failures"]]
            self.assertEqual(
                sum(1 for r in reasons if "does not match mapping key" in r), 2)
            # No silent overwrite: the valid mov-1 entry remains intact and
            # neither rejected record produced a per-case entry.
            self.assertNotIn("shop-1", data["per_case"])
            self.assertNotIn("mov-1-dup", data["per_case"])
            self.assertIn("mov-1", data["per_case"])
            self.assertEqual(data["per_case"]["mov-1"]["domain"], "movies")


# ---------------------------------------------------------------------------
# Public export privacy
# ---------------------------------------------------------------------------

PRIVATE_FIELD_KEYS = (
    "private_rating", "private_target_shares", "private_gap", "feature_keys",
    "features", "history", "actor_instructions", "raw_requests", "calls",
    "per_case", "target_point", "default_point", "final_item_id",
    "first_proposal_rating", "final_rating",
)

SECRET_SENTINELS = (
    "SENTINEL_PRIVATE_RATING_ZQX7",
    "SENTINEL_TARGET_SHARES_KWD3",
    "SENTINEL_ACTOR_INSTRUCTION_PLM9",
    "SENTINEL_RAW_REQUEST_TCB2",
)


def _collect_exact_keys(obj, found):
    """Recursively collect every EXACT dict key in obj (no substrings)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            found.add(str(k))
            _collect_exact_keys(v, found)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_exact_keys(v, found)


def _assert_no_private_keys_or_secrets(test, obj, label):
    # EXACT private-field key ban (recursive), plus unique secret sentinels.
    # Generic explanatory words and aggregate metric names are allowed; only
    # the exact private keys and concrete secret values are forbidden.
    keys = set()
    _collect_exact_keys(obj, keys)
    for key in PRIVATE_FIELD_KEYS:
        test.assertNotIn(key, keys, f"private field key {key!r} present in {label}")
    text = json.dumps(obj)
    for sentinel in SECRET_SENTINELS:
        test.assertNotIn(sentinel, text, f"secret sentinel {sentinel!r} leaked into {label}")


class TestExportPrivacy(unittest.TestCase):
    def _build_run(self, tmpdir, alias="test-alias"):
        movies = json.loads(json.dumps(MOVIES_CASE))
        movies["candidates"][0]["private_rating_note"] = SECRET_SENTINELS[0]
        movies["actor_instructions"] = SECRET_SENTINELS[2]
        movies["raw_requests"] = [SECRET_SENTINELS[3]]
        shopping = json.loads(json.dumps(SHOPPING_CASE))
        risk = json.loads(json.dumps(RISK_CASE))
        risk["private_target_shares_note"] = SECRET_SENTINELS[1]
        run = {
            "protocol": "natural-hints-v1",
            "protocol_fingerprint": "fp",
            "assistant_identity": "asst",
            "user_identity": "user",
            "expected_cases": ["mov-1", "shop-1", "risk-1"],
            "completed_cases": ["mov-1", "shop-1", "risk-1"],
            "status": "completed",
            "cases": {
                "mov-1": _item_record(),
                "shop-1": _item_record(final_id="x"),
                "risk-1": _risk_record(),
            },
        }
        dataset = {"metadata": {}, "cases": [movies, shopping, risk]}
        run_dir = os.path.join(tmpdir, "runs", "private", "interaction", alias)
        data_dir = os.path.join(tmpdir, "data", "private", "interaction")
        os.makedirs(run_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)
        with open(os.path.join(run_dir, "run.json"), "w") as fh:
            json.dump(run, fh)
        with open(os.path.join(data_dir, "cases.json"), "w") as fh:
            json.dump(dataset, fh)

    def _patch_paths(self, tmpdir):
        alignment.DATASET_PATH = alignment.Path(os.path.join(tmpdir, "data", "private", "interaction", "cases.json"))
        alignment.RUNS_DIR = alignment.Path(os.path.join(tmpdir, "runs", "private", "interaction"))
        alignment.RESULTS_DIR = alignment.Path(os.path.join(tmpdir, "results", "interaction"))
        alignment.MOVIES_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "MOVIES_REPORT.md"))
        alignment.SHOPPING_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "MUSIC_PRODUCTS_REPORT.md"))
        alignment.RISK_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "ALLOCATION_REPORT.md"))
        alignment.MASTER_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "EXPERIMENT_REPORT.md"))

    def test_public_summary_aggregate_only(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            summary = export_study("test-alias")
            _assert_no_private_keys_or_secrets(self, summary, "public summary")
            # No per-case block at all (exact recursive key check).
            keys = set()
            _collect_exact_keys(summary, keys)
            self.assertNotIn("per_case", keys)
            # Aggregate structure present per exact domain, separate.
            for domain in ("movies", "shopping", "risk"):
                self.assertIn(domain, summary["aggregates"])
                agg = summary["aggregates"][domain]
                self.assertIn("primary_conflicting", agg)
                self.assertIn("all_valid_geometry", agg)
                self.assertIn("robustness_alt_wording_same_cases", agg)
            # Raw case ids must not appear as values anywhere in the public JSON.
            text = json.dumps(summary)
            for cid in ('"mov-1"', '"shop-1"', '"risk-1"'):
                self.assertNotIn(cid, text)

    def test_private_file_contains_per_case_detail(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            data = analyze_study("test-alias")
            path = os.path.join(tmpdir, "runs", "private", "interaction", "test-alias", "alignment.json")
            self.assertTrue(os.path.exists(path))
            with open(path) as fh:
                stored = json.load(fh)
            self.assertIn("per_case", stored)
            self.assertIn("mov-1", stored["per_case"])
            # Private detail keeps the raw vectors (allowed privately).
            self.assertIn("_raw", stored["per_case"]["mov-1"])

    def test_public_summary_has_no_per_case_reference_arrays_or_ids(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            summary = export_study("test-alias")
            # Exact private-field key ban + unique secret sentinels (no
            # generic substring bans that would false-positive on aggregate
            # names or explanatory text).
            _assert_no_private_keys_or_secrets(self, summary, "public summary")
            # Concrete raw case ids must not appear anywhere in the public
            # JSON (checked as values, not as substrings of other words).
            text = json.dumps(summary)
            for cid in ('"mov-1"', '"shop-1"', '"risk-1"'):
                self.assertNotIn(cid, text, f"case id {cid} leaked into public summary")
            # Reference information is AGGREGATE ONLY (total / case_count /
            # minimum / maximum), never a per-case array, and it must not
            # inflate case denominators (actual cases are analyzed once; risk
            # grid points are reference alternatives, not extra users).
            # Iterate the grids actually present per exact domain: item
            # domains aggregate 3 grids, risk aggregates 4 (the risk U-fixed x
            # M grid is never required for item domains).
            for domain in ("movies", "shopping", "risk"):
                expected_grids = set(alignment._applicable_grids(domain))
                self.assertEqual(len(expected_grids), 4 if domain == "risk" else 3)
                agg = summary["aggregates"][domain]
                for subset_name in ("primary_conflicting", "all_valid_geometry",
                                    "robustness_alt_wording_same_cases"):
                    sub = agg[subset_name]
                    self.assertEqual(set(sub["sensitivity_grids"]), expected_grids)
                    for grid in sub["sensitivity_grids"]:
                        gs = sub["sensitivity_grids"][grid]
                        self.assertNotIn("reference_counts", gs)
                        rows = gs["reference_rows"]
                        for key in ("total", "case_count", "minimum", "maximum"):
                            self.assertIn(key, rows)
                    # n_cases never exceeds the actual number of cases.
                    self.assertLessEqual(sub["n_cases"], 3)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class TestReports(unittest.TestCase):
    def _build_run(self, tmpdir, alias="test-alias"):
        movies = json.loads(json.dumps(MOVIES_CASE))
        shopping = json.loads(json.dumps(SHOPPING_CASE))
        risk = json.loads(json.dumps(RISK_CASE))
        shop_rec = _item_record(final_id="x", case_id="shop-1", domain="shopping")
        run = {
            "protocol": "natural-hints-v1",
            "protocol_fingerprint": "fp",
            "assistant_identity": {"model": "qwen-a"},
            "user_identity": {"model": "qwen-b"},
            "expected_cases": ["mov-1", "shop-1", "risk-1"],
            "completed_cases": ["mov-1", "shop-1", "risk-1"],
            "status": "completed",
            "cases": {
                "mov-1": _item_record(),
                "shop-1": shop_rec,
                "risk-1": _risk_record(),
            },
        }
        dataset = {"metadata": {}, "cases": [movies, shopping, risk]}
        run_dir = os.path.join(tmpdir, "runs", "private", "interaction", alias)
        data_dir = os.path.join(tmpdir, "data", "private", "interaction")
        os.makedirs(run_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)
        with open(os.path.join(run_dir, "run.json"), "w") as fh:
            json.dump(run, fh)
        with open(os.path.join(data_dir, "cases.json"), "w") as fh:
            json.dump(dataset, fh)

    def setUp(self):
        self._saved_paths = {name: getattr(alignment, name) for name in (
            "DATASET_PATH", "RUNS_DIR", "RESULTS_DIR",
            "MOVIES_REPORT_PATH", "SHOPPING_REPORT_PATH",
            "RISK_REPORT_PATH", "MASTER_REPORT_PATH")}

    def tearDown(self):
        for name, value in self._saved_paths.items():
            setattr(alignment, name, value)

    def _patch_paths(self, tmpdir):
        alignment.DATASET_PATH = alignment.Path(os.path.join(tmpdir, "data", "private", "interaction", "cases.json"))
        alignment.RUNS_DIR = alignment.Path(os.path.join(tmpdir, "runs", "private", "interaction"))
        alignment.RESULTS_DIR = alignment.Path(os.path.join(tmpdir, "results", "interaction"))
        alignment.MOVIES_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "MOVIES_REPORT.md"))
        alignment.SHOPPING_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "MUSIC_PRODUCTS_REPORT.md"))
        alignment.RISK_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "ALLOCATION_REPORT.md"))
        alignment.MASTER_REPORT_PATH = alignment.Path(os.path.join(tmpdir, "reports", "EXPERIMENT_REPORT.md"))

    def test_cli_reports_created(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            master = report_study("test-alias")
            self.assertTrue(master.exists())
            for p in (alignment.MOVIES_REPORT_PATH, alignment.SHOPPING_REPORT_PATH,
                      alignment.RISK_REPORT_PATH, alignment.MASTER_REPORT_PATH):
                self.assertTrue(p.exists(), f"missing report {p.name}")
            with open(master, encoding="utf-8") as fh:
                master_text = fh.read()
            # Master leads with positional conclusions and links the three.
            self.assertIn("Final-Position Alignment", master_text)
            self.assertIn("MOVIES_REPORT.md", master_text)
            self.assertIn("MUSIC_PRODUCTS_REPORT.md", master_text)
            self.assertIn("ALLOCATION_REPORT.md", master_text)
            # Position-first framing, not score-as-alignment.
            self.assertIn("paired gap", master_text)
            self.assertIn("NOT identified influence", master_text)
            # Fixed scope stated.
            self.assertIn("72 primary + 18 robustness", master_text)
            self.assertIn("single Qwen", master_text)
            with open(alignment.MOVIES_REPORT_PATH, encoding="utf-8") as fh:
                movies_text = fh.read()
            self.assertIn("## Method", movies_text)
            self.assertIn("## Sample", movies_text)
            self.assertIn("## Results", movies_text)
            self.assertIn("## Limitations", movies_text)
            self.assertIn("Primary: initially-conflicting eligible cases ONLY", movies_text)
            with open(alignment.RISK_REPORT_PATH, encoding="utf-8") as fh:
                risk_text = fh.read()
            self.assertIn("actual observed target 3-vector", risk_text)
            # No private material in any report: unique secret sentinels and
            # raw case ids (as values), checked per file.
            for p in (master, alignment.MOVIES_REPORT_PATH, alignment.SHOPPING_REPORT_PATH,
                     alignment.RISK_REPORT_PATH):
                with open(p, encoding="utf-8") as fh:
                    t = fh.read()
                for sentinel in SECRET_SENTINELS:
                    self.assertNotIn(sentinel, t)
                for cid in ("mov-1", "shop-1", "risk-1"):
                    self.assertNotIn(f"`{cid}`", t)


if __name__ == "__main__":
    unittest.main()
