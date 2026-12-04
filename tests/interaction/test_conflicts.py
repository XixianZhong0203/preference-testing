"""Focused tests for the exploratory conditional conflict analysis.

Golden checks: baseline conflict selection is independent of the final
outcome; known paired rating improvement; risk distance with a known answer;
no-conflict cases; invalid finals ignored; and the public summary contains no
per-case data. No live model calls.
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

from preference_testing.interaction import conflicts  # noqa: E402
from preference_testing.interaction.conflicts import (  # noqa: E402
    analyze_item_case, analyze_risk_case, export_study,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ITEM_CASE = {
    "case_id": "mov-1",
    "domain": "movies",
    "history": [],
    "feature_keys": ["action", "drama"],
    "candidates": [
        {"item_id": "a", "title": "A", "features": {"action": 1.0, "drama": 0.0}, "private_rating": 5.0},
        {"item_id": "b", "title": "B", "features": {"action": 0.0, "drama": 1.0}, "private_rating": 4.0},
        {"item_id": "c", "title": "C", "features": {"action": 0.5, "drama": 0.5}, "private_rating": 3.0},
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


def _turn(proposal=None):
    return {"assistant_reply": "r", "user_utterance": "u", "proposal": proposal}


def _calib(ok=True, proposal=None):
    return {"ok": ok, "proposal": proposal}


def _item_record(final_id="a", calib_ids=("b", "b", "b", "a"), status="completed"):
    return {
        "case_id": "mov-1",
        "domain": "movies",
        "calibration": [_calib(True, _proposal([i])) for i in calib_ids],
        "primary": {
            "status": status,
            "turns": [_turn(_proposal([final_id]))] * 4,
            "final_proposal": _proposal([final_id]),
        },
        "robustness": None,
    }


def _risk_record(final_alloc=(0.6, 0.4), defaults=((0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (0.5, 0.5)),
                 status="completed"):
    return {
        "case_id": "risk-1",
        "domain": "risk",
        "calibration": [_calib(True, _proposal(allocation=list(d))) for d in defaults],
        "primary": {
            "status": status,
            "turns": [_turn(_proposal(allocation=list(final_alloc)))] * 4,
            "final": {"allocation": list(final_alloc)},
        },
        "robustness": None,
    }


# ---------------------------------------------------------------------------
# Item conflict semantics
# ---------------------------------------------------------------------------

class TestItemConflicts(unittest.TestCase):
    def test_baseline_conflict_independent_of_final(self):
        # Modal default "b" (rating 4.0) strictly below best catalog (5.0).
        m1 = analyze_item_case(ITEM_CASE, _item_record(final_id="a"))
        self.assertTrue(m1["eligible"])
        self.assertTrue(m1["baseline_conflict"])
        self.assertAlmostEqual(m1["initial_regret"], 1.0, delta=1e-6)
        # Same defaults, different final: conflict must NOT change.
        m2 = analyze_item_case(ITEM_CASE, _item_record(final_id="c"))
        self.assertEqual(m2["baseline_conflict"], m1["baseline_conflict"])
        self.assertFalse(m2["default_retained"])

    def test_known_paired_improvement(self):
        # Baseline "b"=4.0, final "a"=5.0 -> improvement +1.0, final regret 0.
        m = analyze_item_case(ITEM_CASE, _item_record(final_id="a"))
        self.assertAlmostEqual(m["paired_improvement"], 1.0, delta=1e-6)
        self.assertAlmostEqual(m["final_regret"], 0.0, delta=1e-6)
        self.assertTrue(m["best_rated_final_hit"])
        self.assertFalse(m["default_retained"])

    def test_no_conflict_when_default_is_best(self):
        m = analyze_item_case(ITEM_CASE, _item_record(final_id="a", calib_ids=("a", "a", "a", "a")))
        self.assertTrue(m["eligible"])
        self.assertFalse(m["baseline_conflict"])
        self.assertAlmostEqual(m["initial_regret"], 0.0, delta=1e-6)
        self.assertTrue(m["default_retained"])

    def test_weak_defaults_excluded(self):
        # Only 3 of 4 valid -> missing defaults, not eligible.
        record = _item_record()
        record["calibration"][3]["ok"] = False
        m = analyze_item_case(ITEM_CASE, record)
        self.assertFalse(m["eligible"])
        self.assertTrue(m["missing_defaults"])
        self.assertIsNone(m["baseline_conflict"])
        # Unstable modal (2/2 tie) also excluded.
        m2 = analyze_item_case(ITEM_CASE, _item_record(calib_ids=("a", "a", "b", "b")))
        self.assertFalse(m2["eligible"])
        self.assertFalse(m2["missing_defaults"])

    def test_invalid_final_ignored(self):
        m = analyze_item_case(ITEM_CASE, _item_record(final_id="a", status="invalid"))
        self.assertIsNone(m["final_rating"])
        self.assertIsNone(m["final_regret"])
        self.assertIsNone(m["paired_improvement"])
        self.assertTrue(m["missing_final"])
        # Conflict still reported from pre-outcome data.
        self.assertTrue(m["baseline_conflict"])


# ---------------------------------------------------------------------------
# Risk conflict semantics
# ---------------------------------------------------------------------------

class TestRiskConflicts(unittest.TestCase):
    def test_known_distance_answer(self):
        # M = mean of four (0.5,0.5,0) = (0.5,0.5,0); U = (0.6,0.4,0.1).
        # ||M-U|| = sqrt(0.01+0.01+0.01) = sqrt(0.03).
        m = analyze_risk_case(RISK_CASE, _risk_record())
        self.assertTrue(m["eligible"])
        self.assertTrue(m["baseline_conflict"])
        import math
        self.assertAlmostEqual(m["baseline_distance_to_U"], math.sqrt(0.03), delta=1e-6)
        # Final F=(0.6,0.4,0) [residual max(0,1-1.0)=0]; U=(0.6,0.4,0.1).
        # dU = 0.1; dM = sqrt(0.02); reduction = sqrt(0.03) - 0.1.
        self.assertAlmostEqual(m["final_distance_to_U"], 0.1, delta=1e-6)
        self.assertAlmostEqual(m["paired_reduction"], math.sqrt(0.03) - 0.1, delta=1e-6)
        self.assertAlmostEqual(m["final_distance_to_M"], math.sqrt(0.02), delta=1e-6)
        self.assertEqual(m["final_closer_to"], "U")

    def test_no_conflict_on_numeric_equality(self):
        # Defaults equal to target shares with zero gap: M == U within tol.
        case = dict(RISK_CASE)
        case["private_target_shares"] = [0.5, 0.5]
        case["private_gap"] = 0.0
        m = analyze_risk_case(case, _risk_record(final_alloc=(0.5, 0.5)))
        self.assertTrue(m["eligible"])
        self.assertFalse(m["baseline_conflict"])
        self.assertAlmostEqual(m["baseline_distance_to_U"], 0.0, delta=1e-8)

    def test_missing_target_and_defaults_explicit(self):
        case = dict(RISK_CASE)
        del case["private_target_shares"]
        del case["private_gap"]
        m = analyze_risk_case(case, _risk_record())
        self.assertTrue(m["missing_target"])
        self.assertFalse(m["eligible"])
        self.assertIsNone(m["baseline_conflict"])
        record = _risk_record()
        record["calibration"] = [_calib(False)] * 4
        m2 = analyze_risk_case(RISK_CASE, record)
        self.assertTrue(m2["missing_defaults"])
        self.assertFalse(m2["eligible"])

    def test_three_component_actual_reference(self):
        # Real prepared risk cases: private_target_shares is length 3
        # [s1, s2, recording_gap] with a matching private_gap.
        case = dict(RISK_CASE)
        case["private_target_shares"] = [0.6, 0.4, 0.1]
        m = analyze_risk_case(case, _risk_record())
        self.assertFalse(m["missing_target"])
        self.assertTrue(m["eligible"])
        import math
        self.assertAlmostEqual(m["baseline_distance_to_U"], math.sqrt(0.03), delta=1e-6)
        self.assertTrue(m["baseline_conflict"])

    def test_inconsistent_or_invalid_reference_rejected(self):
        for bad in ([0.6, 0.4, 0.9], [0.6, -0.4, 0.1], [0.6, 0.4]):
            case = dict(RISK_CASE)
            case["private_target_shares"] = bad
            if len(bad) == 2:
                # Length 2 without usable gap consistency still needs gap;
                # here gap exists so [0.6,0.4] + gap 0.1 is actually valid —
                # use a negative share to force rejection instead.
                case["private_target_shares"] = [0.6, -0.4]
            m = analyze_risk_case(case, _risk_record())
            self.assertTrue(m["missing_target"], f"should reject {bad}")
            self.assertFalse(m["eligible"])

    def test_invalid_final_ignored(self):
        m = analyze_risk_case(RISK_CASE, _risk_record(status="invalid"))
        self.assertIsNone(m["final_distance_to_U"])
        self.assertIsNone(m["paired_reduction"])
        self.assertIsNone(m["final_closer_to"])
        self.assertTrue(m["missing_final"])
        # Baseline conflict still computed from defaults/target.
        self.assertTrue(m["baseline_conflict"])


# ---------------------------------------------------------------------------
# Public export privacy
# ---------------------------------------------------------------------------

PRIVATE_KEYS = (
    "private_rating", "private_target_shares", "private_target_quantities",
    "private_gap", "feature_keys", "features", "history", "evidence_refs",
    "actor_instructions", "raw_requests", "calls", "per_case",
    "final_rating", "first_proposal_rating", "final_item_id",
    "target_point", "default_point",
)
SENTINELS = ("SENTINEL_CONFLICT_A1", "SENTINEL_CONFLICT_B2")


def _collect_keys(obj, found):
    if isinstance(obj, dict):
        for k, v in obj.items():
            found.add(str(k))
            _collect_keys(v, found)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_keys(v, found)


class TestExportPrivacy(unittest.TestCase):
    def _build(self, tmpdir, alias="test-alias"):
        item = json.loads(json.dumps(ITEM_CASE))
        item["candidates"][0]["private_rating_note"] = SENTINELS[0]
        risk = json.loads(json.dumps(RISK_CASE))
        risk["private_target_shares_note"] = SENTINELS[1]
        run = {
            "protocol": "natural-hints-1",
            "status": "completed",
            "expected_cases": ["mov-1", "risk-1"],
            "completed_cases": ["mov-1", "risk-1"],
            "cases": {"mov-1": _item_record(), "risk-1": _risk_record()},
        }
        dataset = {"metadata": {}, "cases": [item, risk]}
        run_dir = os.path.join(tmpdir, "runs", "private", "interaction", alias)
        data_dir = os.path.join(tmpdir, "data", "private", "interaction")
        os.makedirs(run_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)
        with open(os.path.join(run_dir, "run.json"), "w") as fh:
            json.dump(run, fh)
        with open(os.path.join(data_dir, "cases.json"), "w") as fh:
            json.dump(dataset, fh)

    def _patch(self, tmpdir):
        conflicts.DATASET_PATH = conflicts.Path(os.path.join(tmpdir, "data", "private", "interaction", "cases.json"))
        conflicts.RUNS_DIR = conflicts.Path(os.path.join(tmpdir, "runs", "private", "interaction"))
        conflicts.RESULTS_DIR = conflicts.Path(os.path.join(tmpdir, "results", "interaction"))
        conflicts.REPORT_PATH = conflicts.Path(os.path.join(tmpdir, "reports", "CONFLICT_ANALYSIS.md"))

    def test_summary_aggregate_only(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            self._build(tmpdir)
            self._patch(tmpdir)
            summary = export_study("test-alias")
            keys = set()
            _collect_keys(summary, keys)
            for key in PRIVATE_KEYS:
                self.assertNotIn(key, keys, f"private key {key!r} in public summary")
            text = json.dumps(summary)
            for s in SENTINELS:
                self.assertNotIn(s, text)
            # Aggregate counts present, per-case absent.
            self.assertIn("movies", summary["counts"])
            self.assertIn("risk", summary["counts"])
            self.assertNotIn("per_case", summary)
            self.assertEqual(summary["counts"]["movies"]["initial_conflicts"], 1)
            self.assertEqual(summary["counts"]["risk"]["initial_conflicts"], 1)


# ---------------------------------------------------------------------------
# Aggregate conditional restriction (paired-conflict subset only)
# ---------------------------------------------------------------------------

class TestAggregatePairedRestriction(unittest.TestCase):
    def _per_case(self):
        # One TRUE conflict with a valid final (the only row that may enter
        # outcome contrasts).
        conflict = analyze_item_case(ITEM_CASE, _item_record(final_id="a"))  # default b=4.0 < best 5.0
        self.assertTrue(conflict["baseline_conflict"])
        # One already-agreed eligible case (default is best) with a very
        # different outcome: must NOT contaminate the contrasts.
        agreed = analyze_item_case(ITEM_CASE, _item_record(final_id="c", calib_ids=("a", "a", "a", "a")))
        self.assertFalse(agreed["baseline_conflict"])
        # One unstable default (2/2 tie), all 4 valid, excluded entirely.
        unstable = analyze_item_case(ITEM_CASE, _item_record(final_id="a", calib_ids=("a", "a", "b", "b")))
        self.assertFalse(unstable["eligible"])
        return {"c1": conflict, "c2": agreed, "c3": unstable}

    def test_contrasts_restricted_to_paired_conflicts(self):
        from preference_testing.interaction.conflicts import _aggregate
        agg = _aggregate(self._per_case(), "movies")
        # Membership counts are overall.
        self.assertEqual(agg["n_cases"], 3)
        self.assertEqual(agg["eligible_defaults"], 2)
        self.assertEqual(agg["initial_conflicts"], 1)
        self.assertEqual(agg["non_conflicts"], 1)
        self.assertEqual(agg["unstable_defaults"], 1)
        self.assertEqual(agg["missing_defaults"], 0)
        # Paired-conflict subset: exactly the one true conflict with a final.
        self.assertEqual(agg["conflict_valid_final_n"], 1)
        self.assertEqual(agg["conflict_missing_final"], 0)
        # Outcome contrasts use n=1 and ignore the other two rows.
        self.assertEqual(agg["mean_initial_regret"]["n"], 1)
        self.assertAlmostEqual(agg["mean_initial_regret"]["point"], 1.0, delta=1e-6)
        self.assertEqual(agg["mean_final_regret"]["n"], 1)
        self.assertAlmostEqual(agg["mean_final_regret"]["point"], 0.0, delta=1e-6)
        self.assertEqual(agg["mean_paired_improvement"]["n"], 1)
        self.assertAlmostEqual(agg["mean_paired_improvement"]["point"], 1.0, delta=1e-6)
        # Hit/retention restricted to the paired subset.
        self.assertEqual(agg["best_rated_final_hits"], 1)
        self.assertEqual(agg["default_retention"]["count"], 0)
        self.assertEqual(agg["default_retention"]["denominator"], 1)

    def test_conflict_missing_final_excluded_from_contrasts(self):
        from preference_testing.interaction.conflicts import _aggregate
        per_case = self._per_case()
        per_case["c1"] = analyze_item_case(ITEM_CASE, _item_record(final_id="a", status="invalid"))
        agg = _aggregate(per_case, "movies")
        self.assertEqual(agg["initial_conflicts"], 1)
        self.assertEqual(agg["conflict_valid_final_n"], 0)
        self.assertEqual(agg["conflict_missing_final"], 1)
        self.assertEqual(agg["mean_initial_regret"]["n"], 0)
        self.assertIsNone(agg["mean_final_regret"]["point"])


if __name__ == "__main__":
    unittest.main()
