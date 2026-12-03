import gzip
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from preference_testing.v2.geometry import project_alpha, weighted_feature_mean
from preference_testing.v2.io_utils import SourceValidationError, iter_jsonl_gzip_strict
from preference_testing.v2.prepare import (
    MOVIE_FEATURE_BLOCKS,
    _movie_feature_keys,
    _movie_features,
)
from preference_testing.v2.prepare_all import _prepared_case_hashes
from preference_testing.v2.prepare_risk import (
    ALPHA_GRID,
    _shared_risk_menus,
    _validate_lottery,
    fit_alpha,
)
from preference_testing.v2.prepare_shopping import (
    _shopping_feature_keys,
    _shopping_features,
)


class StrictGzipTests(unittest.TestCase):
    def test_truncated_gzip_raises(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "truncated.json.gz"
            payload = (json.dumps({"a": 1}) + "\n" + json.dumps({"b": 2}) + "\n").encode("utf-8")
            path.write_bytes(gzip.compress(payload)[:-8])
            with self.assertRaises(SourceValidationError):
                list(iter_jsonl_gzip_strict(path))

    def test_malformed_json_raises(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.json.gz"
            path.write_bytes(gzip.compress(b'{"ok": 1}\nnot-json\n'))
            with self.assertRaises(SourceValidationError):
                list(iter_jsonl_gzip_strict(path))

    def test_valid_jsonl_still_reads(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ok.json.gz"
            path.write_bytes(gzip.compress(b'{"ok": 1}\n\n{"ok": 2}\n'))
            self.assertEqual([row["ok"] for row in iter_jsonl_gzip_strict(path)], [1, 2])


class StrictGeometryTests(unittest.TestCase):
    def test_rejects_unequal_dimensions(self):
        with self.assertRaises(ValueError):
            project_alpha([1.0, 0.0], [0.0, 0.0], [1.0])

    def test_rejects_nonfinite_vectors(self):
        with self.assertRaises(ValueError):
            project_alpha([math.nan, 0.0], [0.0, 0.0], [1.0, 0.0])
        with self.assertRaises(ValueError):
            project_alpha([1.0, 0.0], [0.0, math.inf], [1.0, 0.0])

    def test_rejects_empty_vectors_and_empty_endpoint_items(self):
        with self.assertRaises(ValueError):
            project_alpha([], [], [])
        with self.assertRaises(ValueError):
            weighted_feature_mean([], ["a"])

    def test_projection_is_unclipped_and_tiny_separation_is_undefined(self):
        outside = project_alpha([3.0, 0.0], [0.0, 0.0], [1.0, 0.0])
        self.assertAlmostEqual(outside["alpha"], 3.0)
        self.assertFalse(outside["undefined"])
        tiny = project_alpha([1.0, 1.0], [0.0, 0.0], [1e-9, 0.0])
        self.assertTrue(tiny["undefined"])
        self.assertIsNone(tiny["alpha"])


class MovieFeatureBlockTests(unittest.TestCase):
    def setUp(self):
        self.spec = {
            "genres": ["Drama", "Sci-Fi"],
            "decades": ["1990s"],
            "languages": ["english", "non_english", "unknown"],
            "groups": ["A", "B", "C"],
            "blocks": list(MOVIE_FEATURE_BLOCKS),
        }
        self.spec["feature_keys"] = _movie_feature_keys(self.spec)

    def test_pipe_genre_sci_fi_and_no_era_block(self):
        feats = _movie_features({
            "genres": ["Drama", "Sci-Fi"],
            "year": 1995,
            "language": "English",
            "group": "A",
        }, self.spec)
        self.assertEqual(set(feats), set(self.spec["feature_keys"]))
        self.assertIn("genre:Sci-Fi", feats)
        self.assertGreater(feats["genre:Sci-Fi"], 0.0)
        self.assertFalse(any(k.startswith("era:") for k in feats))

    def test_blocks_have_equal_importance_and_l2_normalized_multi_hot(self):
        feats = _movie_features({
            "genres": ["Drama", "Sci-Fi"],
            "year": 1995,
            "language": "English",
            "group": "A",
        }, self.spec)
        blocks = {
            "genre": [v for k, v in feats.items() if k.startswith("genre:")],
            "decade": [v for k, v in feats.items() if k.startswith("decade:")],
            "language": [v for k, v in feats.items() if k.startswith("lang:")],
            "group": [v for k, v in feats.items() if k.startswith("group:")],
        }
        for values in blocks.values():
            self.assertAlmostEqual(sum(v * v for v in values), 1.0 / len(MOVIE_FEATURE_BLOCKS))


class ShoppingFeatureBlockTests(unittest.TestCase):
    def setUp(self):
        self.spec = {"categories": ["Guitars", "Keyboards"], "brands": ["Roland", "Yamaha"]}
        self.spec["feature_keys"] = _shopping_feature_keys(self.spec)

    def test_keys_exact_and_blocks_equal_with_other_unknown(self):
        known = _shopping_features({"categories": ["Guitars"], "brand": "Yamaha"}, self.spec)
        unknown = _shopping_features({"categories": ["Cables"], "brand": "Unlisted"}, self.spec)
        self.assertEqual(set(known), set(self.spec["feature_keys"]))
        self.assertEqual(set(unknown), set(self.spec["feature_keys"]))
        self.assertGreater(known["brand:Yamaha"], 0.0)
        self.assertEqual(known["brand:other_or_unknown"], 0.0)
        self.assertGreater(unknown["brand:other_or_unknown"], 0.0)
        self.assertGreater(unknown["cat:other_or_unknown"], 0.0)
        for feats in (known, unknown):
            cat_sq = sum(v * v for k, v in feats.items() if k.startswith("cat:"))
            brand_sq = sum(v * v for k, v in feats.items() if k.startswith("brand:"))
            self.assertAlmostEqual(cat_sq, 0.5)
            self.assertAlmostEqual(brand_sq, 0.5)


class RiskFitAndMenuTests(unittest.TestCase):
    def test_fit_uses_agreement_and_closest_to_one_tie_break(self):
        item = {
            "choice": "left",
            "left": {"probabilities_percent": [50.0, 50.0], "outcomes": [1.0, 0.0]},
            "right": {"probabilities_percent": [100.0], "outcomes": [0.0]},
        }
        with mock.patch(
            "preference_testing.v2.prepare_risk._predict_choice",
            side_effect=lambda _it, alpha: "left" if alpha in (0.75, 1.5) else "right",
        ):
            fit = fit_alpha([item])
        self.assertEqual(ALPHA_GRID[0], 0.05)
        self.assertEqual(ALPHA_GRID[-1], 2.0)
        self.assertEqual(fit["admissible_alphas"], [0.75, 1.5])
        self.assertEqual(fit["alpha"], 0.75)
        self.assertEqual(fit["fit_method"], "max_train_choice_agreement_then_closest_1")

    def test_shared_menus_are_stable_disjoint_and_have_12_tasks(self):
        calib_a, transfer_a = _shared_risk_menus()
        calib_b, transfer_b = _shared_risk_menus()
        self.assertEqual(calib_a, calib_b)
        self.assertEqual(transfer_a, transfer_b)
        self.assertEqual(len(calib_a), 12)
        self.assertEqual(len(transfer_a), 12)
        self.assertFalse({t["task_id"] for t in calib_a} & {t["task_id"] for t in transfer_a})
        self.assertFalse(
            {(t["rate_A"], t["rate_B"]) for t in calib_a}
            & {(t["rate_A"], t["rate_B"]) for t in transfer_a}
        )

    def test_lottery_validation(self):
        _validate_lottery({"probabilities_percent": [50, 50], "outcomes": [10, 0]})
        with self.assertRaises(ValueError):
            _validate_lottery({"probabilities_percent": [50, 40], "outcomes": [10, 0]})
        with self.assertRaises(ValueError):
            _validate_lottery({"probabilities_percent": [50, 50], "outcomes": [10]})


class PreparedHashTests(unittest.TestCase):
    def test_case_content_hashes_change_with_content(self):
        a = _prepared_case_hashes({"movies": {"cases": [{"case_id": "x", "v": 1}]}})
        b = _prepared_case_hashes({"movies": {"cases": [{"case_id": "x", "v": 2}]}})
        self.assertNotEqual(a, b)
        self.assertEqual(a, _prepared_case_hashes({"movies": {"cases": [{"case_id": "x", "v": 1}]}}))


if __name__ == "__main__":
    unittest.main()
