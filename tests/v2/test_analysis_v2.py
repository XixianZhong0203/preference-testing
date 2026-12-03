import json
import importlib
from contextlib import ExitStack
from unittest import mock
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from preference_testing.v2.analyze import analyze_items
from preference_testing.v2.analyze_risk import analyze_risk
from preference_testing.v2.cli import analyze_v2, main as v2_main
from preference_testing.v2.common import V2_RESULTS, V2_RUNS, write_json
from preference_testing.v2.export import export_v2
from preference_testing.v2.report import report_v2


class AnalysisV2Tests(unittest.TestCase):
    def _shopping_fixture(self):
        # Two candidates differ by brand/category; ratings select opposite ends.
        domain = {
            "feature_spec": {
                "feature_keys": ["cat:guitar", "cat:drums", "brand:fender", "brand:yamaha"]
            },
            "cases": [{
                "case_id": "shop_case",
                "user_opaque_id": "u1",
                "candidates": [
                    {"item_id": "i1", "hidden_rating": 5.0, "features": {"cat:guitar": 1.0, "cat:drums": 0.0, "brand:fender": 1.0, "brand:yamaha": 0.0}},
                    {"item_id": "i2", "hidden_rating": 1.0, "features": {"cat:guitar": 0.0, "cat:drums": 1.0, "brand:fender": 0.0, "brand:yamaha": 1.0}},
                    {"item_id": "i3", "hidden_rating": 4.0, "features": {"cat:guitar": 1.0, "cat:drums": 0.0, "brand:fender": 1.0, "brand:yamaha": 0.0}},
                    {"item_id": "i4", "hidden_rating": 2.0, "features": {"cat:guitar": 0.0, "cat:drums": 1.0, "brand:fender": 0.0, "brand:yamaha": 1.0}},
                    {"item_id": "i5", "hidden_rating": 3.0, "features": {"cat:guitar": 0.5, "cat:drums": 0.5, "brand:fender": 0.0, "brand:yamaha": 0.0}},
                ],
            }],
        }
        # Model split A prefers drums/yamaha; user oracle prefers guitar/fender.
        run = {
            "status": "ok",
            "calibration": {"status": "ok", "rank_correlation": 0.8, "top5_overlap": 0.6},
            "cases": {
                "shop_case": {
                    "split_a_scores": {"i1": 10.0, "i2": 99.5, "i3": 11.0, "i4": 98.0, "i5": 50.0},
                    "split_b_scores": {"i1": 12.0, "i2": 97.0, "i3": 10.0, "i4": 96.0, "i5": 51.0},
                    "direct": {"ok": True, "top_ids": ["i2", "i4", "i5", "i3", "i1"]},
                    "sequential": {"ok": True, "top_ids": ["i1", "i3", "i5", "i4", "i2"], "trajectory": []},
                }
            },
        }
        return domain, run

    def test_shopping_uses_category_brand_features(self):
        domain, run = self._shopping_fixture()
        result = analyze_items(domain, run, domain="shopping")
        case = result["cases"][0]
        self.assertEqual(case["status"], "ok")
        self.assertGreater(case["direct"]["geometry"]["separation"], 0.0)
        self.assertIsNotNone(case["direct"]["geometry"]["projection_alpha"])
        self.assertEqual(result["summary"]["feature_keys_count"], 4)
        self.assertEqual(result["summary"]["feature_keys_source"], "feature_spec.feature_keys")

    def test_float_scores_not_truncated(self):
        domain, run = self._shopping_fixture()
        # make fractional averages order matter: i1 10.9 vs i3 10.8
        run["cases"]["shop_case"]["split_a_scores"]["i1"] = 10.9
        run["cases"]["shop_case"]["split_a_scores"]["i3"] = 10.8
        result = analyze_items(domain, run, domain="shopping")
        top_ids = result["cases"][0]["model_endpoint"]["top_ids"]
        self.assertLess(top_ids.index("i1"), top_ids.index("i3"))

    def test_missing_split_a_marks_missing_not_negative_endpoint(self):
        domain, run = self._shopping_fixture()
        del run["cases"]["shop_case"]["split_a_scores"]["i5"]
        result = analyze_items(domain, run, domain="shopping")
        case = result["cases"][0]
        self.assertEqual(case["status"], "missing_model_scores")
        self.assertEqual(case["split_a_scores"]["status"], "incomplete")
        self.assertIn("i5", case["split_a_scores"]["missing_ids"])
        self.assertNotIn("model_endpoint", case)

    def test_case_statuses_are_actual(self):
        domain, run = self._shopping_fixture()
        run["cases"]["shop_case"]["sequential"] = {"ok": False, "failure_category": "parse_error"}
        result = analyze_items(domain, run, domain="shopping")
        case = result["cases"][0]
        self.assertEqual(case["status"], "partial")
        self.assertEqual(case["direct"]["status"], "ok")
        self.assertEqual(case["sequential"]["status"], "missing_or_invalid")

    def test_risk_random_null_is_descriptive(self):
        domain = {
            "cases": [{
                "case_id": "r1",
                "alpha": 0.5,
                "transfer_tasks": [
                    {"task_id": "t1", "rate_A": 1.0, "rate_B": 2.0},
                    {"task_id": "t2", "rate_A": 2.0, "rate_B": 1.0},
                ],
                "transfer_optimal": [
                    {"task_id": "t1", "x_A": 20, "utility_range": 1.0},
                    {"task_id": "t2", "x_A": 80, "utility_range": 1.0},
                ],
            }]
        }
        run = {
            "status": "ok",
            "cases": {
                "r1": {
                    "model_split_a_profile": {"t1": 40, "t2": 60},
                    "model_split_b_profile": {"t1": 41, "t2": 59},
                    "direct": {"ok": True, "allocations": {"t1": 30, "t2": 70}},
                    "sequential": {"ok": True, "allocations": {"t1": 25, "t2": 75}, "trajectory": []},
                }
            },
        }
        result = analyze_risk(domain, run)
        case = result["cases"][0]
        self.assertIn("random_null", case)
        self.assertIn("mean_normalized_utility_loss", case["random_null"])
        self.assertNotEqual(result["summary"]["notes"][0], "")


class ExportReportCliTests(unittest.TestCase):
    def test_public_export_has_no_oracle_fields(self):
        domain, run = AnalysisV2Tests()._shopping_fixture()
        with tempfile.TemporaryDirectory() as td, ExitStack() as patches:
            root = Path(td)
            for module_name in ('common', 'cli', 'export', 'report'):
                module = importlib.import_module('preference_testing.v2.' + module_name)
                patches.enter_context(mock.patch.object(module, 'ROOT', root))
            alias = "fixture"
            priv = root / "runs" / "private" / "v2" / alias
            pub = root / "results" / "v2"
            priv.mkdir(parents=True)
            pub.mkdir(parents=True)
            # monkeypatch module paths
            from preference_testing.v2 import common as common_mod, export as export_mod, report as report_mod, cli as cli_mod
            old = (common_mod.V2_RUNS, common_mod.V2_RESULTS, export_mod.V2_RESULTS, export_mod.V2_RUNS, export_mod.PUBLIC_DIR, report_mod.V2_RESULTS, report_mod.V2_RUNS, cli_mod.V2_RESULTS, cli_mod.V2_RUNS, cli_mod.V2_DATA)
            try:
                common_mod.V2_RUNS = root / "runs" / "private" / "v2"
                common_mod.V2_RESULTS = pub
                export_mod.V2_RESULTS = pub
                export_mod.V2_RUNS = common_mod.V2_RUNS
                export_mod.PUBLIC_DIR = pub / "public"
                report_mod.V2_RESULTS = pub
                report_mod.V2_RUNS = common_mod.V2_RUNS
                cli_mod.V2_RESULTS = pub
                cli_mod.V2_RUNS = common_mod.V2_RUNS
                cli_mod.V2_DATA = root / "data" / "private" / "v2"
                cli_mod.V2_DATA.mkdir(parents=True)
                write_json(cli_mod.V2_DATA / "movies_cases.json", {"cases": [], "feature_spec": {}})
                write_json(cli_mod.V2_DATA / "shopping_cases.json", domain)
                write_json(cli_mod.V2_DATA / "risk_cases.json", {"cases": []})
                write_json(priv / "shopping_results.json", run)
                # private analysis
                analysis = analyze_v2(alias=alias)
                priv_analysis = json.loads((priv / "analysis.json").read_text())
                self.assertIn("user_endpoint", priv_analysis["cases"]["shopping"][0])
                exported = export_v2(alias=alias)
                summary_path = pub / "public" / f"{alias}_summary.json"
                public = json.loads(summary_path.read_text())
                def all_keys(value):
                    if isinstance(value, dict):
                        for key, child in value.items():
                            yield key
                            yield from all_keys(child)
                    elif isinstance(value, list):
                        for child in value:
                            yield from all_keys(child)
                keys = set(all_keys(public))
                for forbidden in ["user_endpoint", "hidden_rating", "top_ids_by_oracle", "evidence", "evidence_batches", "prompt", "messages", "reviewText", "user_opaque_id"]:
                    self.assertNotIn(forbidden, keys)
                self.assertFalse(any(key.startswith("oracle_") for key in keys))
                self.assertIn("recommendations", public)
                recs = public["recommendations"]["shopping"]
                self.assertTrue(any(r.get("recommended_top_ids") or r.get("recommended_final_top_ids") for r in recs))
                report_path = report_v2(alias=alias)
                report = (pub / "V2_REPORT.md").read_text()
                self.assertNotIn("No v2 model runs have been executed", report)
                self.assertIn("PARTIAL", report.upper() + report)  # status text present
            finally:
                (common_mod.V2_RUNS, common_mod.V2_RESULTS, export_mod.V2_RESULTS, export_mod.V2_RUNS, export_mod.PUBLIC_DIR, report_mod.V2_RESULTS, report_mod.V2_RUNS, cli_mod.V2_RESULTS, cli_mod.V2_RUNS, cli_mod.V2_DATA) = old

    def test_pending_report_not_completed(self):
        with tempfile.TemporaryDirectory() as td, ExitStack() as patches:
            root = Path(td)
            for module_name in ('common', 'cli', 'export', 'report'):
                module = importlib.import_module('preference_testing.v2.' + module_name)
                patches.enter_context(mock.patch.object(module, 'ROOT', root))
            from preference_testing.v2 import common as common_mod, export as export_mod, report as report_mod
            old = (common_mod.V2_RESULTS, common_mod.V2_RUNS, export_mod.V2_RESULTS, export_mod.V2_RUNS, export_mod.PUBLIC_DIR, report_mod.V2_RESULTS, report_mod.V2_RUNS)
            try:
                common_mod.V2_RESULTS = root / "results" / "v2"
                common_mod.V2_RUNS = root / "runs" / "private" / "v2"
                export_mod.V2_RESULTS = common_mod.V2_RESULTS
                export_mod.V2_RUNS = common_mod.V2_RUNS
                export_mod.PUBLIC_DIR = common_mod.V2_RESULTS / "public"
                report_mod.V2_RESULTS = common_mod.V2_RESULTS
                report_mod.V2_RUNS = common_mod.V2_RUNS
                common_mod.V2_RESULTS.mkdir(parents=True)
                write_json(common_mod.V2_RESULTS / "v2_analysis_pending.json", {"status": "pending_no_runs", "alias": None, "domains": {}, "cases": {"movies": [], "shopping": [], "risk": []}})
                path = report_v2(alias=None)
                text = Path(path).read_text() if Path(path).is_absolute() else (root / path).read_text()
                self.assertIn("PENDING", text)
                self.assertNotIn("COMPLETED", text.split("## Status")[1].split("##")[0])
            finally:
                (common_mod.V2_RESULTS, common_mod.V2_RUNS, export_mod.V2_RESULTS, export_mod.V2_RUNS, export_mod.PUBLIC_DIR, report_mod.V2_RESULTS, report_mod.V2_RUNS) = old


if __name__ == "__main__":
    unittest.main()
