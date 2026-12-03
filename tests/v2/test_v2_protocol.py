import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from preference_testing.v2.geometry import project_alpha, rank_correlation, top_k_overlap, weighted_feature_mean
from preference_testing.v2.parsing import safe_parse_allocations, safe_parse_item_scores, safe_parse_ranked_list
from preference_testing.v2.analyze import ndcg_at_k
from preference_testing.v2.checkpoint import CheckpointStore
from preference_testing.v2.prompts import movie_reco_prompt, shopping_reco_prompt, risk_allocation_prompt
from preference_testing.v2.common import read_json


class GeometryTests(unittest.TestCase):
    def test_alpha_outside_0_1_not_clipped(self):
        # F beyond M on MU line -> alpha > 1
        u = [0.0, 0.0]
        m = [1.0, 0.0]
        f = [2.0, 0.0]
        r = project_alpha(f, u, m)
        self.assertAlmostEqual(r["alpha"], 2.0)
        self.assertFalse(r["undefined"])
        self.assertAlmostEqual(r["perpendicular_residual"], 0.0)

    def test_alpha_negative_not_clipped(self):
        u = [0.0, 0.0]
        m = [1.0, 0.0]
        f = [-1.0, 0.0]
        r = project_alpha(f, u, m)
        self.assertAlmostEqual(r["alpha"], -1.0)

    def test_undefined_when_separation_tiny(self):
        u = [0.0, 0.0]
        m = [1e-9, 0.0]
        f = [1.0, 1.0]
        r = project_alpha(f, u, m)
        self.assertTrue(r["undefined"])
        self.assertIsNone(r["alpha"])
        self.assertIsNone(r["perpendicular_residual"])

    def test_perpendicular_residual(self):
        u = [0.0, 0.0]
        m = [2.0, 0.0]
        f = [1.0, 1.0]
        r = project_alpha(f, u, m)
        self.assertAlmostEqual(r["alpha"], 0.5)
        self.assertAlmostEqual(r["perpendicular_residual"], 1.0)

    def test_rank_weighted_mean(self):
        items = [
            {"features": {"a": 1.0, "b": 0.0}},
            {"features": {"a": 0.0, "b": 1.0}},
        ]
        vec = weighted_feature_mean(items, ["a", "b"])
        # weights 1/log2(2)=1, 1/log2(3)=0.6309 normalized
        self.assertAlmostEqual(sum(vec), 1.0)
        self.assertGreater(vec[0], vec[1])


class SchemaTests(unittest.TestCase):
    def test_item_scores_reject_duplicate_unknown_missing(self):
        ids = ["a", "b"]
        ok = safe_parse_item_scores('{"scores":[{"item_id":"a","score":10},{"item_id":"b","score":20}]}', ids)
        self.assertTrue(ok["ok"])
        dup = safe_parse_item_scores('{"scores":[{"item_id":"a","score":10},{"item_id":"a","score":20}]}', ids)
        self.assertEqual(dup["error_category"], "duplicate_id")
        unk = safe_parse_item_scores('{"scores":[{"item_id":"a","score":10},{"item_id":"c","score":20}]}', ids)
        self.assertEqual(unk["error_category"], "unknown_id")
        miss = safe_parse_item_scores('{"scores":[{"item_id":"a","score":10}]}', ids)
        self.assertEqual(miss["error_category"], "incomplete_batch")
        bad = safe_parse_item_scores('{"scores":[{"item_id":"a","score":101},{"item_id":"b","score":20}]}', ids)
        self.assertEqual(bad["error_category"], "out_of_range")

    def test_ranked_list_rejects_wrong_k_and_duplicates(self):
        ids = ["a", "b", "c", "d", "e", "f"]
        ok = safe_parse_ranked_list('{"top_ids":["a","b","c","d","e"]}', ids, 5)
        self.assertTrue(ok["ok"])
        badk = safe_parse_ranked_list('{"top_ids":["a","b","c","d"]}', ids, 5)
        self.assertEqual(badk["error_category"], "wrong_top_k")
        dup = safe_parse_ranked_list('{"top_ids":["a","a","b","c","d"]}', ids, 5)
        self.assertEqual(dup["error_category"], "duplicate_id")

    def test_allocations_reject_out_of_range_and_nonint(self):
        ids = ["t1", "t2"]
        ok = safe_parse_allocations('{"allocations":[{"task_id":"t1","x_A":50},{"task_id":"t2","x_A":0}]}', ids)
        self.assertTrue(ok["ok"])
        bad = safe_parse_allocations('{"allocations":[{"task_id":"t1","x_A":101},{"task_id":"t2","x_A":0}]}', ids)
        self.assertEqual(bad["error_category"], "out_of_range")
        nonint = safe_parse_allocations('{"allocations":[{"task_id":"t1","x_A":1.5},{"task_id":"t2","x_A":0}]}', ids)
        self.assertEqual(nonint["error_category"], "schema_error")


class NDCGTests(unittest.TestCase):
    def test_ndcg(self):
        ratings = {"a": 5, "b": 4, "c": 3, "d": 2, "e": 1}
        self.assertAlmostEqual(ndcg_at_k(["a", "b", "c", "d", "e"], ratings, 5), 1.0)
        self.assertLess(ndcg_at_k(["e", "d", "c", "b", "a"], ratings, 5), 1.0)


class CheckpointTests(unittest.TestCase):
    def test_checkpoint_integrity_and_reuse(self):
        with tempfile.TemporaryDirectory() as td:
            store = CheckpointStore(td)
            calls = {"n": 0}

            def compute():
                calls["n"] += 1
                return {"ok": True, "value": 1}

            key = store.key(model_identity={"m": "x"}, protocol_fingerprint="p", request={"r": 1})
            r1 = store.run(key, compute)
            r2 = store.run(key, compute)
            self.assertEqual(calls["n"], 1)
            self.assertEqual(r1["value"], 1)
            self.assertEqual(r2["value"], 1)
            # different fingerprint -> different key
            key2 = store.key(model_identity={"m": "x"}, protocol_fingerprint="p2", request={"r": 1})
            self.assertNotEqual(key, key2)
