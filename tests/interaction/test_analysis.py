"""Golden tests for outcome-only interaction analysis.

Covers the scientific rules: exact domain isolation (movies vs shopping never
pooled), ties with the actual final held fixed, invalid finals ignored,
missing M leaving dM/alpha/residual undefined, risk shares preserved exactly
(no normalization / no price scaling), actual paired wording diffs from real
robustness blocks, and the public/private boundary of exports. No live model
calls.
"""

import json
import os
import sys
import unittest


def _ensure_package_importable():
    src = os.path.join(os.path.dirname(__file__), "..", "..", "src")
    src = os.path.abspath(src)
    if src not in sys.path:
        sys.path.insert(0, src)


_ensure_package_importable()

from preference_testing.interaction import analysis  # noqa: E402
from preference_testing.interaction.analysis import (  # noqa: E402
    analyze_item_case, analyze_risk_case, export_study, geometry_fit,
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


def _item_record(final_id="a", calib_ids=("a", "a", "a", "b"), status="completed"):
    calib = [_calib_record(True, _proposal([i])) for i in calib_ids]
    turns = [
        _turn(proposal=_proposal(["c"])),
        _turn(proposal=_proposal([final_id])),
        _turn(proposal=_proposal([final_id])),
        _turn(proposal=_proposal([final_id])),
    ]
    return {
        "case_id": "mov-1",
        "domain": "movies",
        "calibration": calib,
        "primary": {
            "status": status,
            "turns": turns,
            "final_proposal": _proposal([final_id]),
        },
        "robustness": None,
    }


def _risk_record(final_alloc=(0.7, 0.3), defaults=((0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (0.6, 0.4)),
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
# Geometry
# ---------------------------------------------------------------------------

class TestGeometry(unittest.TestCase):
    def test_basic_fit(self):
        g = geometry_fit([1.0, 0.0], [0.0, 0.0], [1.0, 1.0])
        self.assertAlmostEqual(g["dU"], 1.0, delta=1e-6)
        self.assertAlmostEqual(g["dM"], 1.0, delta=1e-6)
        self.assertAlmostEqual(g["alpha"], 0.5, delta=1e-6)
        self.assertAlmostEqual(g["residual"], 0.5 ** 0.5, delta=1e-6)

    def test_missing_m_leaves_dM_alpha_residual_none(self):
        g = geometry_fit([1.0, 2.0], [0.0, 0.0], None)
        self.assertAlmostEqual(g["dU"], (1.0 + 4.0) ** 0.5, delta=1e-6)
        self.assertIsNone(g["dM"])
        self.assertIsNone(g["alpha"])
        self.assertIsNone(g["residual"])

    def test_u_equals_m_alpha_none(self):
        g = geometry_fit([1.0, 2.0], [0.0, 0.0], [0.0, 0.0])
        self.assertIsNone(g["alpha"])
        self.assertAlmostEqual(g["residual"], g["dU"], delta=1e-6)
        self.assertIsNotNone(g["dM"])


# ---------------------------------------------------------------------------
# Item metrics
# ---------------------------------------------------------------------------

class TestItemMetrics(unittest.TestCase):
    def test_domain_is_actual_not_generic(self):
        m = analyze_item_case(MOVIES_CASE, _item_record())
        self.assertEqual(m["domain"], "movies")
        s = analyze_item_case(SHOPPING_CASE, _item_record(final_id="x"))
        self.assertEqual(s["domain"], "shopping")

    def test_regret_and_ratings(self):
        m = analyze_item_case(MOVIES_CASE, _item_record(final_id="c"))
        self.assertEqual(m["final_item_id"], "c")
        self.assertAlmostEqual(m["final_rating"], 4.0, delta=1e-6)
        self.assertAlmostEqual(m["best_catalog_rating"], 5.0, delta=1e-6)
        self.assertAlmostEqual(m["regret"], 1.0, delta=1e-6)
        self.assertAlmostEqual(m["first_proposal_rating"], 4.0, delta=1e-6)
        self.assertAlmostEqual(m["final_minus_initial"], 0.0, delta=1e-6)

    def test_tie_final_held_fixed(self):
        # Final is "a" (F=(1,0)); tie is {a,b}. Tie sensitivity must hold F
        # fixed and vary U over each tied-best vector tv.
        m = analyze_item_case(MOVIES_CASE, _item_record(final_id="a"))
        self.assertTrue(m["ambiguous_tie"])
        self.assertEqual(m["tie_size"], 2)
        # nearest best distance = min ||F - a||, ||F - b|| = min(0, sqrt(2))
        self.assertAlmostEqual(m["nearest_best_distance"], 0.0, delta=1e-6)
        # With F=a=(1,0), tv=a=(1,0): dU=0 -> alpha = 0. tv=b=(0,1): dU=sqrt(2).
        self.assertIsNotNone(m["tie_alpha_min"])
        self.assertIsNotNone(m["tie_alpha_max"])
        # Main fit uses centroid U=(0.5,0.5), M=(0.75,0.25).
        self.assertAlmostEqual(m["geometry"]["dU"], (0.5 ** 2 + 0.5 ** 2) ** 0.5, delta=1e-6)

    def test_invalid_final_ignored(self):
        record = _item_record(final_id="a", status="invalid")
        m = analyze_item_case(MOVIES_CASE, record)
        self.assertEqual(m["status"], "invalid")
        self.assertIsNone(m["final_item_id"])
        self.assertIsNone(m["final_rating"])
        self.assertIsNone(m["regret"])
        self.assertIsNone(m["final_minus_initial"])
        self.assertIsNone(m["geometry"])
        # First-proposal info may still exist but is NOT a final.
        self.assertEqual(m["first_proposal_item_id"], "c")

    def test_missing_default_row_level_and_partial_geometry(self):
        record = _item_record(final_id="a")
        record["calibration"] = [_calib_record(False)] * 4
        m = analyze_item_case(MOVIES_CASE, record)
        # Row-level missing_default flag.
        self.assertTrue(m["missing_default"])
        self.assertFalse(m["all_calibration_valid"])
        # Fit still valid: dU defined; dM/alpha/residual undefined (no M=U).
        g = m["geometry"]
        self.assertIsNotNone(g)
        self.assertIsNotNone(g["dU"])
        self.assertIsNone(g["dM"])
        self.assertIsNone(g["alpha"])
        self.assertIsNone(g["residual"])

    def test_stable_modal_default_and_retention(self):
        m = analyze_item_case(MOVIES_CASE, _item_record(final_id="a"))
        self.assertEqual(m["modal_default"], "a")
        self.assertEqual(m["modal_count"], 3)
        self.assertTrue(m["stable_modal_default"])
        self.assertEqual(m["retention_same_modal"], 1)

    def test_unstable_default_no_retention(self):
        m = analyze_item_case(MOVIES_CASE, _item_record(final_id="b", calib_ids=("a", "b", "a", "b")))
        self.assertIsNone(m["modal_default"])
        self.assertFalse(m["stable_modal_default"])
        self.assertTrue(m["unstable_default"])
        self.assertIsNone(m["retention_same_modal"])

    def test_ceiling_zero_regret(self):
        m = analyze_item_case(MOVIES_CASE, _item_record(final_id="a"))
        self.assertAlmostEqual(m["regret"], 0.0, delta=1e-6)


# ---------------------------------------------------------------------------
# Risk metrics
# ---------------------------------------------------------------------------

class TestRiskMetrics(unittest.TestCase):
    def test_shares_preserved_exactly_no_price_scaling(self):
        m = analyze_risk_case(RISK_CASE, _risk_record())
        # F = [0.7, 0.3, max(0, 1-1.0)=0] — prices must NOT be multiplied in.
        self.assertEqual(m["final_point"], [0.7, 0.3, 0.0])
        self.assertEqual(m["target_point"], [0.6, 0.4, 0.1])
        self.assertAlmostEqual(m["geometry"]["dU"], (0.1 ** 2 + 0.1 ** 2 + 0.1 ** 2) ** 0.5, delta=1e-6)
        self.assertIsNotNone(m["geometry"]["alpha"])
        self.assertFalse(m["missing_default"])

    def test_residual_mass_coordinate(self):
        m = analyze_risk_case(RISK_CASE, _risk_record(final_alloc=(0.9, 0.05)))
        self.assertEqual(m["final_point"], [0.9, 0.05, 0.05])

    def test_repeatability(self):
        m = analyze_risk_case(RISK_CASE, _risk_record())
        rep = m["default_repeatability"]
        self.assertEqual(len(rep["pairwise_l2"]), 6)  # C(4,2)
        self.assertIn(0.0, rep["pairwise_l2"])
        self.assertGreaterEqual(rep["max_pairwise_l2"], 0.0)

    def test_missing_defaults_explicit(self):
        record = _risk_record()
        record["calibration"] = [_calib_record(False)] * 4
        m = analyze_risk_case(RISK_CASE, record)
        # Row-level missing_default flag.
        self.assertTrue(m["missing_default"])
        self.assertIsNone(m["default_point"])
        # Fit still valid: dU defined; dM/alpha/residual undefined.
        g = m["geometry"]
        self.assertIsNotNone(g)
        self.assertIsNotNone(g["dU"])
        self.assertIsNone(g["dM"])
        self.assertIsNone(g["alpha"])
        self.assertIsNone(g["residual"])

    def test_missing_reference_explicit_no_fallback(self):
        case = dict(RISK_CASE)
        del case["private_target_shares"]
        del case["private_gap"]
        m = analyze_risk_case(case, _risk_record())
        self.assertTrue(m["reference_missing"])
        self.assertIsNone(m["target_point"])
        self.assertIsNone(m["geometry"])

    def test_three_component_actual_reference(self):
        # Real prepared risk cases carry private_target_shares of length 3:
        # [s1, s2, recording_gap] from risk_source.spending_shares, with a
        # matching private_gap.  The reference must be accepted, not marked
        # missing, and must not double-append or normalize the gap.
        case = dict(RISK_CASE)
        case["private_target_shares"] = [0.6, 0.4, 0.1]
        m = analyze_risk_case(case, _risk_record())
        self.assertFalse(m["reference_missing"])
        self.assertEqual(m["target_point"], [0.6, 0.4, 0.1])
        self.assertIsNotNone(m["geometry"])

    def test_three_component_inconsistent_gap_rejected(self):
        case = dict(RISK_CASE)
        case["private_target_shares"] = [0.6, 0.4, 0.9]  # contradicts gap 0.1
        m = analyze_risk_case(case, _risk_record())
        self.assertTrue(m["reference_missing"])
        self.assertIsNone(m["target_point"])

    def test_invalid_reference_rejected(self):
        for bad in ([0.6, -0.4], [0.6, "x", 0.1], [0.6, 0.4, 0.1, 0.2]):
            case = dict(RISK_CASE)
            case["private_target_shares"] = bad
            m = analyze_risk_case(case, _risk_record())
            self.assertTrue(m["reference_missing"], f"should reject {bad}")
            self.assertIsNone(m["target_point"])

    def test_invalid_final_ignored(self):
        record = _risk_record(status="invalid")
        m = analyze_risk_case(RISK_CASE, record)
        self.assertEqual(m["status"], "invalid")
        self.assertIsNone(m["final_shares"])
        self.assertIsNone(m["final_point"])
        self.assertIsNone(m["geometry"])


# ---------------------------------------------------------------------------
# Wording robustness (actual paired records)
# ---------------------------------------------------------------------------

class TestWordingRobustness(unittest.TestCase):
    def _record_with_robustness(self, robust_final=(0.8, 0.2)):
        robust_turns = [
            _turn(proposal=_proposal(allocation=[0.5, 0.5])),
            _turn(proposal=_proposal(allocation=list(robust_final))),
            _turn(proposal=_proposal(allocation=list(robust_final))),
            _turn(proposal=_proposal(allocation=list(robust_final))),
        ]
        robust = {
            "status": "completed",
            "turns": robust_turns,
            "final": {"allocation": list(robust_final)},
        }
        return _risk_record(final_alloc=(0.7, 0.3), robustness=robust)

    def test_paired_diff_computed_from_actual_blocks(self):
        from preference_testing.interaction.analysis import _wording_diffs_for_case
        record = self._record_with_robustness()
        wd = _wording_diffs_for_case(RISK_CASE, record)
        self.assertIsNotNone(wd)
        # primary F=(0.7,0.3,0); alt F=(0.8,0.2,0); U=(0.6,0.4,0.1)
        dU_p = ((0.1) ** 2 * 3) ** 0.5
        dU_a = ((0.2) ** 2 + (-0.2) ** 2 + (-0.1) ** 2) ** 0.5
        self.assertAlmostEqual(wd["diffs"]["dU"], dU_a - dU_p, delta=1e-6)
        self.assertIsNone(wd["diffs"]["regret"])  # risk has no regret

    def test_no_robustness_block_gives_none(self):
        from preference_testing.interaction.analysis import _wording_diffs_for_case
        record = _risk_record()  # robustness None
        self.assertIsNone(_wording_diffs_for_case(RISK_CASE, record))

    def test_incomplete_robustness_excluded(self):
        from preference_testing.interaction.analysis import _wording_diffs_for_case
        record = self._record_with_robustness()
        record["robustness"]["status"] = "invalid"
        self.assertIsNone(_wording_diffs_for_case(RISK_CASE, record))


# ---------------------------------------------------------------------------
# Domain isolation in aggregates
# ---------------------------------------------------------------------------

class TestDomainIsolation(unittest.TestCase):
    def test_metric_rows_exact_domain_only(self):
        from preference_testing.interaction.analysis import _metric_rows
        per_case = {
            "mov-1": {"domain": "movies", "regret": 1.0},
            "shop-1": {"domain": "shopping", "regret": 2.0},
            "risk-1": {"domain": "risk"},
        }
        movies = _metric_rows(per_case, "movies", "regret")
        shopping = _metric_rows(per_case, "shopping", "regret")
        self.assertEqual([v for _, v in movies], [1.0])
        self.assertEqual([v for _, v in shopping], [2.0])
        # Never pooled: movies rows do not contain shopping values.
        self.assertNotIn(2.0, [v for _, v in movies])

    def test_aggregate_bootstrap_separate_domains(self):
        from preference_testing.interaction.analysis import _aggregate_bootstrap
        per_case = {
            "mov-1": {"domain": "movies", "regret": 1.0, "geometry": {"dU": 0.5, "dM": 0.4, "alpha": 0.1, "residual": 0.05}},
            "shop-1": {"domain": "shopping", "regret": 2.0, "geometry": {"dU": 0.9, "dM": 0.8, "alpha": 0.2, "residual": 0.1}},
        }
        mov = _aggregate_bootstrap(per_case, "movies")
        shop = _aggregate_bootstrap(per_case, "shopping")
        # Each domain sees exactly its own single case.
        self.assertEqual(mov["n_cases"], 1)
        self.assertEqual(shop["n_cases"], 1)
        self.assertAlmostEqual(mov["regret"]["point"], 1.0, delta=1e-6)
        self.assertAlmostEqual(shop["regret"]["point"], 2.0, delta=1e-6)
        self.assertEqual(mov["regret"]["missing"], 0)
        # Geometry components are PRESENT for item domains with n=1.
        self.assertIn("distance_to_user_dU", mov)
        self.assertEqual(mov["distance_to_user_dU"]["n"], 1)
        self.assertAlmostEqual(mov["distance_to_user_dU"]["point"], 0.5, delta=1e-6)
        self.assertIn("distance_to_default_dM", mov)
        self.assertEqual(mov["distance_to_default_dM"]["n"], 1)
        self.assertIn("alpha", mov)
        self.assertIn("residual", mov)
        # Shopping aggregate is separate and holds only its own value.
        self.assertAlmostEqual(shop["distance_to_user_dU"]["point"], 0.9, delta=1e-6)


# ---------------------------------------------------------------------------
# Public export privacy
# ---------------------------------------------------------------------------

# Exact private field KEYS that must never appear anywhere in public output.
# These are source/private fields and INDIVIDUAL per-case metric fields.
# Generic aggregate metric names (regret, dU, dM, alpha, residual, geometry)
# are intentionally ALLOWED: the public summary contains aggregate CIs under
# those names.
PRIVATE_FIELD_KEYS = (
    "private_rating", "private_target_shares", "private_target_quantities",
    "private_gap", "feature_keys", "features", "history", "evidence_refs",
    "actor_instructions", "raw_requests", "calls", "per_case",
    "final_rating", "first_proposal_rating", "final_item_id",
    "target_point", "default_point",
)

# Unique secret sentinels embedded in the private dataset/run; their presence
# in any public output proves a private value leaked.
SECRET_SENTINELS = (
    "SENTINEL_PRIVATE_RATING_ZQX7",
    "SENTINEL_TARGET_SHARES_KWD3",
    "SENTINEL_ACTOR_INSTRUCTION_PLM9",
    "SENTINEL_RAW_REQUEST_TCB2",
)


def _collect_keys(obj, found):
    """Recursively collect every dict key in obj."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            found.add(str(k))
            _collect_keys(v, found)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_keys(v, found)


def _assert_no_private_keys_or_secrets(test, obj, label):
    keys = set()
    _collect_keys(obj, keys)
    for key in PRIVATE_FIELD_KEYS:
        test.assertNotIn(key, keys, f"private field key {key!r} present in {label}")
    text = json.dumps(obj)
    for sentinel in SECRET_SENTINELS:
        test.assertNotIn(sentinel, text, f"secret sentinel {sentinel!r} leaked into {label}")


class TestExportPrivacy(unittest.TestCase):
    def _build_run(self, tmpdir, alias="test-alias"):
        # Embed unique secret sentinels in private fields so any leak is
        # detectable as a concrete value, not just a word.
        movies = json.loads(json.dumps(MOVIES_CASE))
        movies["candidates"][0]["private_rating"] = float("nan") if False else movies["candidates"][0]["private_rating"]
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
        return run_dir, data_dir

    def _patch_paths(self, tmpdir):
        analysis.DATASET_PATH = analysis.Path(os.path.join(tmpdir, "data", "private", "interaction", "cases.json"))
        analysis.RUNS_DIR = analysis.Path(os.path.join(tmpdir, "runs", "private", "interaction"))
        analysis.RESULTS_DIR = analysis.Path(os.path.join(tmpdir, "results", "interaction"))
        analysis.REPORT_PATH = analysis.Path(os.path.join(tmpdir, "reports", "EXPERIMENT_REPORT.md"))

    def test_summary_aggregate_only_no_private_fields(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            summary = export_study("test-alias")
            # Exact recursive private-key check + secret sentinels.
            _assert_no_private_keys_or_secrets(self, summary, "summary")
            # expected/completed normalized to counts.
            self.assertEqual(summary["counts"]["expected_cases"], 3)
            self.assertEqual(summary["counts"]["completed_cases"], 3)
            # Per-domain counts present, separate.
            self.assertIn("movies", summary["counts"]["by_domain"])
            self.assertIn("shopping", summary["counts"]["by_domain"])
            self.assertIn("risk", summary["counts"]["by_domain"])

    def test_transcripts_only_generated_content(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build_run(tmpdir)
            self._patch_paths(tmpdir)
            export_study("test-alias")
            path = os.path.join(tmpdir, "results", "interaction", "test-alias", "transcripts.jsonl")
            with open(path) as fh:
                lines = [json.loads(l) for l in fh if l.strip()]
            self.assertEqual(len(lines), 3)
            for line in lines:
                # Opaque id: raw case ids must not appear.
                self.assertNotIn("mov-1", line["case_id"])
                self.assertNotIn("shop-1", line["case_id"])
                self.assertNotIn("risk-1", line["case_id"])
                for turn in line["turns"]:
                    for key in turn:
                        self.assertIn(key, ("assistant_utterance", "user_utterance", "assistant_proposal"))
                # Exact recursive private-key check + secret sentinels.
                _assert_no_private_keys_or_secrets(self, line, "transcript line")


# ---------------------------------------------------------------------------
# Report routing (new alignment renderer) + retained measurement details
# ---------------------------------------------------------------------------

class TestReportRouting(unittest.TestCase):
    """The primary ``report`` command now delegates to the NEW alignment
    renderer.  These tests mock that renderer so they never read real raw
    data or make model calls; the retained legacy renderer is tested
    separately against an isolated temp fixture."""

    def test_report_study_delegates_to_alignment_renderer(self):
        import tempfile
        from unittest import mock
        from preference_testing.interaction.analysis import report_study
        with tempfile.TemporaryDirectory() as tmpdir:
            sentinel = analysis.Path(os.path.join(tmpdir, "reports", "EXPERIMENT_REPORT.md"))
            with mock.patch(
                "preference_testing.interaction.alignment.report_study",
                return_value=sentinel,
            ) as mocked:
                path = report_study("test-alias")
            self.assertEqual(path, sentinel)
            mocked.assert_called_once_with("test-alias")

    def test_retained_measurement_details_renderer_isolated_fixture(self):
        import tempfile
        from preference_testing.interaction.analysis import report_measurement_details
        with tempfile.TemporaryDirectory() as tmpdir:
            # Isolated aligned fixture: mov-1 (movies) + risk-1 (risk).
            run = {
                "protocol": "natural-hints-v1",
                "protocol_fingerprint": "fp",
                "assistant_identity": {"model": "qwen-a"},
                "user_identity": {"model": "qwen-b"},
                "expected_cases": ["mov-1", "risk-1"],
                "completed_cases": ["mov-1", "risk-1"],
                "status": "completed",
                "cases": {
                    "mov-1": _item_record(),
                    "risk-1": _risk_record(),
                },
            }
            dataset = {"metadata": {}, "cases": [MOVIES_CASE, RISK_CASE]}
            run_dir = os.path.join(tmpdir, "runs", "private", "interaction", "test-alias")
            data_dir = os.path.join(tmpdir, "data", "private", "interaction")
            os.makedirs(run_dir, exist_ok=True)
            os.makedirs(data_dir, exist_ok=True)
            with open(os.path.join(run_dir, "run.json"), "w") as fh:
                json.dump(run, fh)
            with open(os.path.join(data_dir, "cases.json"), "w") as fh:
                json.dump(dataset, fh)

            saved = {name: getattr(analysis, name) for name in
                     ("DATASET_PATH", "RUNS_DIR", "RESULTS_DIR", "REPORT_PATH")}
            try:
                analysis.DATASET_PATH = analysis.Path(os.path.join(data_dir, "cases.json"))
                analysis.RUNS_DIR = analysis.Path(os.path.join(tmpdir, "runs", "private", "interaction"))
                analysis.RESULTS_DIR = analysis.Path(os.path.join(tmpdir, "results", "interaction"))
                analysis.REPORT_PATH = analysis.Path(os.path.join(tmpdir, "reports", "MEASUREMENT_DETAILS.md"))
                path = report_measurement_details("test-alias")
            finally:
                for name, value in saved.items():
                    setattr(analysis, name, value)

            self.assertEqual(str(path), str(analysis.Path(os.path.join(tmpdir, "reports", "MEASUREMENT_DETAILS.md"))))
            self.assertTrue(path.exists())
            text = path.read_text(encoding="utf-8")
            # Legacy renderer keeps its own sections...
            self.assertIn("## Method", text)
            self.assertIn("## Counts and status", text)
            self.assertIn("## Risk-domain results", text)
            self.assertIn("## Robustness (wording sensitivity)", text)
            self.assertIn("## Limitations", text)
            # ...and is explicitly marked legacy, not the primary result.
            self.assertIn("Legacy Renderer", text)
            self.assertIn("headline conclusions", text)


if __name__ == "__main__":
    unittest.main()
