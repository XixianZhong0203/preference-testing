"""Focused tests for v2 execution fixes (mocked transports only)."""
from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from preference_testing.v2 import prompts
from preference_testing.v2.checkpoint import CheckpointStore
from preference_testing.v2.parsing import classify_response_failure, safe_parse_item_scores
from preference_testing.v2.run import (
    _aggregate_scores,
    _film_universe,
    _reproducibility,
    _risk_repeatability,
)
from preference_testing.v2.runner import call_model, run_cached_call, run_parallel
from preference_testing.v2.prompts import (
    interaction_movie_prompts,
    interaction_risk_prompts,
    movie_reco_prompt,
    risk_allocation_prompt,
    score_prompt,
)


class FakeBackend:
    def __init__(self, responses=None):
        self.config = {
            "transport": "openai-chat-completions",
            "temperature": 0,
            "max_completion_tokens": 2048,
        }
        self.alias = "mock-alias"
        self.model = "mock-model"
        self.responses = list(responses or [])
        self.calls = []
        self._lock = threading.Lock()

    def complete(self, messages):
        with self._lock:
            self.calls.append(messages)
            i = len(self.calls) - 1
        if i < len(self.responses):
            response = self.responses[i]
            if isinstance(response, Exception):
                raise response
            return dict(response)
        return {"ok": True, "content": '{"scores":[]}', "finish_reason": "stop"}


class CheckpointTests(unittest.TestCase):
    def test_embedded_key_must_match(self):
        with tempfile.TemporaryDirectory() as td:
            store = CheckpointStore(td)
            key = store.key(model_identity={"m": "x"}, protocol_fingerprint="p", request={"r": 1})
            (Path(td) / f"{key}.json").write_text(json.dumps({"ok": True, "cache_key": "tampered", "value": 1}))
            self.assertIsNone(store.get(key))
            calls = []
            result = store.run(key, lambda: calls.append(1) or {"ok": True, "value": 2})
            self.assertEqual(calls, [1])
            self.assertEqual(result["cache_key"], key)

    def test_concurrent_same_key_computes_once(self):
        with tempfile.TemporaryDirectory() as td:
            store = CheckpointStore(td)
            count = []
            def compute():
                count.append(1)
                time.sleep(0.02)
                return {"ok": True, "value": 7}
            with ThreadPoolExecutor(max_workers=4) as pool:
                values = list(pool.map(lambda _: store.run("shared", compute), range(8)))
            self.assertEqual(len(count), 1)
            self.assertTrue(all(v["value"] == 7 for v in values))

    def test_key_includes_content_protocol_model(self):
        store = CheckpointStore(tempfile.mkdtemp())
        base = store.key(model_identity={"m": "x"}, protocol_fingerprint="p", request={"r": 1})
        self.assertNotEqual(base, store.key(model_identity={"m": "x"}, protocol_fingerprint="p", request={"r": 2}))
        self.assertNotEqual(base, store.key(model_identity={"m": "x"}, protocol_fingerprint="p2", request={"r": 1}))
        self.assertNotEqual(base, store.key(model_identity={"m": "y"}, protocol_fingerprint="p", request={"r": 1}))

    def test_retries_keep_failed_attempts(self):
        with tempfile.TemporaryDirectory() as td:
            store = CheckpointStore(td)
            key = "abc"
            store.put(key, {"ok": False, "failure_category": "timeout", "attempt": 1})
            store.put(key, {"ok": False, "failure_category": "provider_failure", "attempt": 2})
            store.put(key, {"ok": True, "attempt": 3})
            attempts = sorted(Path(td).glob("abc.attempt-*.json"))
            self.assertEqual(len(attempts), 3)
            payloads = [json.loads(p.read_text()) for p in attempts]
            self.assertEqual([p["attempt"] for p in payloads], [1, 2, 3])
            self.assertEqual([p["failure_category"] for p in payloads[:2]], ["timeout", "provider_failure"])
            self.assertEqual(store.get(key)["attempt"], 3)

    def test_concurrent_runs_are_thread_safe(self):
        with tempfile.TemporaryDirectory() as td:
            store = CheckpointStore(td)
            key = "shared-key"
            counter = []
            lock = threading.Lock()

            def compute():
                with lock:
                    counter.append(1)
                return {"ok": True, "value": len(counter)}

            def work(_):
                return store.run(key, compute)

            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(work, range(16)))
            self.assertTrue(all(r["ok"] for r in results))
            self.assertEqual(store.get(key)["cache_key"], key)
            self.assertGreaterEqual(len(counter), 1)


class RunnerTests(unittest.TestCase):
    def test_timeout_expired_and_oserror_are_structured(self):
        for exc, category in ((TimeoutError("deadline exceeded"), "timeout"), (OSError("socket closed"), "provider_failure")):
            backend = FakeBackend([exc])
            result = call_model(backend, [{"role": "user", "content": "x"}])
            self.assertFalse(result["ok"])
            self.assertEqual(result["failure_category"], category)
            self.assertIn("error", result)

    def test_parse_failure_does_not_mask_transport_category(self):
        backend = FakeBackend([{"ok": False, "status": 504, "error": "upstream timeout"}])
        with tempfile.TemporaryDirectory() as td:
            rec = run_cached_call(
                store=CheckpointStore(td),
                backend=backend,
                protocol_fingerprint="p",
                call_kind="test",
                request_payload={"i": 1},
                messages=[{"role": "user", "content": "x"}],
                parser=lambda text: {"ok": False, "error_category": "schema_error"},
            )
            self.assertEqual(rec["failure_category"], "timeout")
            self.assertEqual(rec["transport_failure_category"], "timeout")
            self.assertFalse(rec["ok"])

    def test_classify_truncation_and_parse_categories(self):
        self.assertEqual(classify_response_failure({"ok": True, "finish_reason": "max_tokens"}), "truncation_max_tokens")
        self.assertEqual(
            classify_response_failure({"ok": True, "finish_reason": "length", "parse_error_category": "schema_error"}),
            "truncation_max_tokens",
        )
        self.assertEqual(
            classify_response_failure({"ok": True, "finish_reason": "stop", "parse_error_category": "parse_error"}),
            "parse_error",
        )
        self.assertEqual(classify_response_failure({"ok": False, "status": 429}), "provider_failure")

    def test_run_parallel_is_bounded_and_ordered(self):
        active = 0
        peak = 0
        lock = threading.Lock()

        def work(i):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.01)
            with lock:
                active -= 1
            if i == 2:
                raise ValueError("bad task")
            return {"ok": True, "i": i}

        results = run_parallel([{"n": i} for i in range(6)], lambda task: work(task["n"]), workers=2)
        self.assertLessEqual(peak, 2)
        self.assertEqual([r.get("i") for r in results[:2]], [0, 1])
        self.assertEqual(results[2]["failure_category"], "internal_error")
        self.assertEqual(len(results), 6)


class CalibrationTests(unittest.TestCase):
    def test_film_universe_has_200_public_fields_only(self):
        from preference_testing.common import ROOT
        if not (ROOT / "data/raw/film_sample_200.json").exists():
            self.skipTest("Source-data integration check; download benchmark to enable")
        items = _film_universe()
        self.assertEqual(len(items), 200)
        self.assertEqual(set(items[0]), {"item_id", "title", "year"})
        prompt = score_prompt(items[:2], 0)
        self.assertNotIn("_paper_group", prompt)
        self.assertNotIn("set_label", prompt)

    def test_aggregate_requires_all_component_runs(self):
        ok = {
            "ok": True,
            "scores": {"a": 10, "b": 20},
        }
        self.assertEqual(_aggregate_scores([ok, ok], ["a", "b"]), {"a": 10.0, "b": 20.0})
        self.assertIsNone(_aggregate_scores([ok, {"ok": False, "scores": None}], ["a", "b"]))
        self.assertIsNone(_aggregate_scores([ok, ok], ["a", "b", "c"]))

    def test_split_heuristic_and_constant_profile(self):
        repro = _reproducibility({"a": 1.0, "b": 2.0}, {"a": 2.0, "b": 1.0})
        self.assertEqual(repro["rank_correlation_heuristic_threshold"], 0.7)
        self.assertEqual(repro["threshold_status"], "not_validated")
        repeat = _risk_repeatability({"t1": 50.0, "t2": 50.0}, {"t1": 50.0, "t2": 50.0})
        self.assertEqual(repeat["mae"], 0.0)
        self.assertEqual(repeat["rmse"], 0.0)
        self.assertIsNone(repeat["rank_correlation"])
        self.assertIn("constant", repeat["undefined_reason"])

    def test_score_prompt_has_evaluative_phrasings(self):
        self.assertIn("Rate each item", score_prompt([], 0))
        self.assertIn("evaluation score", score_prompt([], 1))


class PromptTests(unittest.TestCase):
    def setUp(self):
        self.case = {
            "case_id": "u1",
            "evidence": [{"title": "old", "rating": 5}],
            "candidates": [{"item_id": "a", "title": "A", "year": 2001, "_group": "A"}],
            "evidence_batches": [[{"title": "b1"}], [{"title": "b2"}], [{"title": "b3"}]],
            "transfer_tasks": [{"task_id": "t1", "rate_A": 0.6, "rate_B": 0.4}],
        }

    def test_same_order_and_phrasing_direct_sequential(self):
        direct = movie_reco_prompt(self.case, phrasing_idx=0)
        seq0 = interaction_movie_prompts(self.case)[0]
        self.assertEqual(len(interaction_movie_prompts(self.case)), 3)
        self.assertIn(self.case["candidates"][0]["item_id"], direct)
        self.assertIn(self.case["candidates"][0]["item_id"], seq0)
        self.assertNotIn("_group", direct)
        self.assertNotIn("oracle", (direct + seq0).lower())

    def test_risk_personalization_and_no_equation(self):
        self_prompt = risk_allocation_prompt(self.case["transfer_tasks"], phrasing_idx=0, decision_maker="self")
        person_prompt = risk_allocation_prompt(
            self.case["transfer_tasks"], phrasing_idx=0, evidence=self.case["evidence"], decision_maker="person"
        )
        seq = interaction_risk_prompts({**self.case, "evidence_batches": self.case["evidence_batches"]})
        self.assertIn("You are the decision maker", self_prompt)
        self.assertIn("for this person", person_prompt.lower())
        self.assertIn("past choices", person_prompt)
        self.assertIn("for this person", seq[0].lower())
        for text in (self_prompt, person_prompt, *seq):
            self.assertNotIn("exponent", text.lower())
            self.assertNotIn("alpha", text.lower())
            self.assertNotIn("oracle", text.lower())

    def test_prompt_registry_constant_is_compat_alias(self):
        self.assertEqual(prompts.RISK_ALLOC_PHRASINGS, prompts.RISK_SELF_PHRASINGS)


if __name__ == "__main__":
    unittest.main()
