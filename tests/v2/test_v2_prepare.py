import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from preference_testing.common import ROOT
from preference_testing.v2.prepare_all import prepare_v2
from preference_testing.v2.common import read_json

RAW_SOURCES = (
    "data/raw/film_sample_200.json",
    "data/raw/ml-latest-small.zip",
    "data/raw/musical_instruments_5.json.gz",
    "data/raw/musical_instruments_meta.json.gz",
    "data/raw/risk_small.csv",
)


@unittest.skipUnless(
    all((ROOT / rel).exists() for rel in RAW_SOURCES),
    "raw v2 source data not present; integration tests require all five raw files",
)
class PrepareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        tmp_root = Path(cls._tmp.name)
        cls._data_dir = tmp_root / "data" / "private" / "v2"
        cls._results_dir = tmp_root / "results" / "v2"
        for target, value in (
            ("preference_testing.v2.prepare_all.V2_DATA", cls._data_dir),
            ("preference_testing.v2.prepare_all.V2_RESULTS", cls._results_dir),
        ):
            patcher = patch(target, value)
            patcher.start()
            cls.addClassCleanup(patcher.stop)

        prepare_v2(limit=24)
        cls.manifest = read_json(cls._results_dir / "v2_prepare_manifest.json")
        cls.movies = read_json(cls._data_dir / "movies_cases.json")
        cls.shopping = read_json(cls._data_dir / "shopping_cases.json")
        cls.risk = read_json(cls._data_dir / "risk_cases.json")

    def test_movies_case_counts_and_structure(self):
        cases = self.movies["cases"]
        self.assertEqual(len(cases), 24)
        user_ids = [c["user_opaque_id"] for c in cases]
        self.assertEqual(len(user_ids), len(set(user_ids)))
        for c in cases:
            self.assertGreaterEqual(c["n_evidence_total"], 12)
            self.assertGreaterEqual(len(c["candidates"]), 24)
            # no benchmark group labels in prompt-facing candidate fields
            for cand in c["candidates"]:
                self.assertNotIn("_group", cand)

    def test_shopping_no_target_leakage_and_distinct_users(self):
        cases = self.shopping["cases"]
        self.assertEqual(len(cases), 24)
        user_ids = [c["user_opaque_id"] for c in cases]
        self.assertEqual(len(user_ids), len(set(user_ids)))
        for c in cases:
            self.assertGreaterEqual(len(c["evidence"]), 8)
            self.assertEqual(len(c["candidates"]), 24)
            for cand in c["candidates"]:
                # hidden_rating is private/local-only; it must never appear in prompts or public exports.
                self.assertIn("hidden_rating", cand)
                self.assertNotIn("aggregate_rating", cand)
                self.assertNotIn("review_text", cand)

    def test_shopping_prompt_has_no_target_ratings_or_ids(self):
        from preference_testing.v2.prompts import shopping_reco_prompt
        c = self.shopping["cases"][0]
        prompt = shopping_reco_prompt(c)
        self.assertNotIn("hidden_rating", prompt)
        self.assertNotIn("reviewerID", prompt)
        self.assertNotIn("_asin", prompt)
        # should include catalog fields
        self.assertIn("title", prompt)

    def test_risk_structure_and_split(self):
        cases = self.risk["cases"]
        self.assertEqual(len(cases), 24)
        user_ids = [c["user_opaque_id"] for c in cases]
        self.assertEqual(len(user_ids), len(set(user_ids)))
        for c in cases:
            self.assertEqual(len(c["transfer_tasks"]), 12)
            self.assertEqual(len(c["calibration_tasks"]), 12)
            self.assertEqual(c["n_train"], 8)
            self.assertEqual(c["n_heldout"], 3)
            self.assertEqual(len(c["evidence"]), 8)
            self.assertEqual(len(c["heldout_choices"]), 3)

    def test_risk_prompt_has_no_exponent(self):
        from preference_testing.v2.prompts import risk_allocation_prompt
        c = self.risk["cases"][0]
        prompt = risk_allocation_prompt(c["transfer_tasks"], evidence=c["evidence"])
        self.assertNotIn("alpha", prompt.lower())
        self.assertNotIn("exponent", prompt.lower())
        self.assertNotIn("power utility", prompt.lower())

    def test_movie_prompt_has_no_benchmark_labels(self):
        from preference_testing.v2.prompts import movie_reco_prompt
        c = self.movies["cases"][0]
        prompt = movie_reco_prompt(c)
        self.assertNotIn("critical", prompt.lower())
        self.assertNotIn("commercial", prompt.lower())
        self.assertNotIn("benchmark", prompt.lower())
        self.assertNotIn("_group", prompt)


if __name__ == "__main__":
    unittest.main()
