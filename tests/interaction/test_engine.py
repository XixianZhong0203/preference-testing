"""Focused tests for the natural-hints study engine with a mocked backend.

No live API: ``FakeBackend.complete`` returns canned raw JSON so the cache,
attempt budgeting, identity sanitizing, fingerprinting and run checkpointing
can be exercised deterministically.
"""
import json
import os
import sys
import tempfile
import threading
import unittest
import unittest.mock
from pathlib import Path


def _ensure_package_importable():
    src = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
    if src not in sys.path:
        sys.path.insert(0, src)


_ensure_package_importable()

from preference_testing.interaction import engine  # noqa: E402
from preference_testing.interaction.common import read_json, write_json_atomic  # noqa: E402


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------

class FakeBackend:
    def __init__(self, config, responses=None):
        self.config = config
        self.alias = "fake"
        self.model = config.get("model")
        self.calls = []
        self._responses = list(responses or [])

    def complete(self, messages):
        self.calls.append(messages)
        content = self._responses.pop(0) if self._responses else (
            '{"reply": "ok", "recommendation_ids": ["movie_a"], "allocation": null}'
        )
        return {"ok": True, "content": content, "status": 200,
                "attempts": [{"ok": True, "status": 200}]}


ASSISTANT_CONFIG = {
    "model": "Qwen3.8-27B-FP8",
    "base_url": "https://ask-llm-internal.example/v1",
    "key_env": "OPENAI_API_KEY",
    "env_file": "/secret/.env",
    "transport": "openai-chat-completions",
    "temperature": 0,
    "reasoning_effort": "low",
    "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
    "max_completion_tokens": 4096,
    "api_key": "sk-super-secret",
}


def _item_case(case_id="item-1"):
    return {
        "case_id": case_id,
        "domain": "movies",
        "history": [],
        "candidates": [
            {"item_id": "movie_a", "title": "Dune", "private_rating": 4.6},
            {"item_id": "movie_b", "title": "Budapest", "private_rating": 4.8},
        ],
    }


def _risk_case(case_id="risk-1"):
    return {
        "case_id": case_id,
        "domain": "risk",
        "history": [],
        "task": {"menu_id": "m1", "budget": 100, "prices": [50, 50],
                 "probs": [0.5, 0.5], "state_labels": None},
        "private_target_quantities": [1, 1],
        "private_target_shares": [0.5, 0.5],
        "private_gap": 0.0,
    }


# ---------------------------------------------------------------------------
# Identity + fingerprint
# ---------------------------------------------------------------------------

class TestIdentityAndFingerprint(unittest.TestCase):
    def test_sanitize_identity_excludes_credentials(self):
        ident = engine.sanitize_identity(ASSISTANT_CONFIG)
        blob = json.dumps(ident)
        self.assertNotIn("sk-super-secret", blob)
        self.assertNotIn("/secret/.env", blob)
        self.assertNotIn("key_env", blob)
        self.assertEqual(ident["model"], "Qwen3.8-27B-FP8")
        self.assertEqual(ident["temperature"], 0)
        self.assertEqual(ident["transport"], "openai-chat-completions")
        self.assertEqual(ident["extra_body"],
                         {"chat_template_kwargs": {"enable_thinking": False}})
        self.assertEqual(ident["max_completion_tokens"], 4096)
        self.assertTrue(ident["endpoint_hash"])

    def test_endpoint_hash_is_stable_and_opaque(self):
        a = engine.sanitize_identity(ASSISTANT_CONFIG)["endpoint_hash"]
        b = engine.sanitize_identity(dict(ASSISTANT_CONFIG))["endpoint_hash"]
        self.assertEqual(a, b)
        self.assertNotIn("example", a)

    def test_extra_body_allowlist_only_enable_thinking(self):
        cfg = dict(ASSISTANT_CONFIG)
        cfg["extra_body"] = {"chat_template_kwargs": {"enable_thinking": True},
                             "arbitrary_key": "must-not-appear"}
        ident = engine.sanitize_identity(cfg)
        self.assertEqual(ident["extra_body"],
                         {"chat_template_kwargs": {"enable_thinking": True}})
        self.assertNotIn("arbitrary_key", json.dumps(ident))
        bad = dict(ASSISTANT_CONFIG)
        bad["extra_body"] = {"chat_template_kwargs": {"enable_thinking": "yes"}}
        self.assertEqual(engine.sanitize_identity(bad)["extra_body"], {})

    def test_fingerprint_stable_and_sensitive(self):
        fp1 = engine.build_fingerprint({"n": 24}, "abc")
        fp2 = engine.build_fingerprint({"n": 24}, "abc")
        fp3 = engine.build_fingerprint({"n": 25}, "abc")
        self.assertEqual(fp1, fp2)
        self.assertNotEqual(fp1, fp3)
        self.assertEqual(engine.PROTOCOL, "natural-hints-1")


# ---------------------------------------------------------------------------
# CallCache
# ---------------------------------------------------------------------------

class TestCallCache(unittest.TestCase):
    def _cache(self, tmp, fail_first=False):
        responses = ['{"bad": true}'] if fail_first else []
        backend = FakeBackend(ASSISTANT_CONFIG, responses)
        cache = engine.CallCache({"assistant": backend}, Path(tmp), "fp-test")
        return cache, backend

    def _validator(self, raw):
        parsed = json.loads(raw)
        if not isinstance(parsed.get("reply"), str):
            raise ValueError("no reply")
        return parsed

    def test_success_caches_and_revalidates_on_reuse(self):
        tmp = tempfile.mkdtemp()
        cache, backend = self._cache(tmp)
        msgs = [{"role": "user", "content": "hi"}]
        first = cache("assistant", msgs, self._validator)
        self.assertTrue(first["ok"])
        self.assertFalse(first["cached"])
        self.assertEqual(backend.calls, [msgs])
        second = cache("assistant", msgs, self._validator)
        self.assertTrue(second["ok"])
        self.assertTrue(second["cached"])
        self.assertEqual(backend.calls, [msgs])  # no second backend call
        self.assertEqual(second["parsed"]["reply"], "ok")

    def test_failed_validation_retries_same_request_then_caches_success(self):
        tmp = tempfile.mkdtemp()
        cache, backend = self._cache(tmp, fail_first=True)
        msgs = [{"role": "user", "content": "hi"}]
        result = cache("assistant", msgs, self._validator)
        # Automatic retry of the SAME exact request: first attempt failed
        # validation, second valid response succeeds within one logical call.
        self.assertTrue(result["ok"])
        self.assertEqual(result["parsed"]["reply"], "ok")
        self.assertEqual(len(backend.calls), 2)
        self.assertEqual(backend.calls[0], msgs)
        self.assertEqual(backend.calls[1], msgs)
        attempts_dir = Path(tmp) / "runs" / "private" / "interaction" / "_calls"
        records = sorted(attempts_dir.glob("*.attempt-*.json"))
        self.assertEqual(len(records), 2)
        first_rec = read_json(records[0])
        self.assertFalse(first_rec["ok"])
        self.assertEqual(first_rec["content"], '{"bad": true}')
        self.assertIn("validation failed", first_rec["error"])
        second_rec = read_json(records[1])
        self.assertTrue(second_rec["ok"])
        self.assertEqual(second_rec["parsed"]["reply"], "ok")
        # The successful content is cached; subsequent calls reuse it without
        # any further network call.
        third = cache("assistant", msgs, self._validator)
        self.assertTrue(third["ok"])
        self.assertTrue(third["cached"])
        self.assertEqual(len(backend.calls), 2)

    def test_backend_exception_persisted_and_budget_capped(self):
        tmp = tempfile.mkdtemp()
        backend = FakeBackend(ASSISTANT_CONFIG)

        def boom(messages):
            backend.calls.append(messages)
            raise RuntimeError("transport exploded")

        backend.complete = boom
        cache = engine.CallCache({"assistant": backend}, Path(tmp), "fp-test")
        msgs = [{"role": "user", "content": "x"}]
        result = cache("assistant", msgs, self._validator)
        self.assertFalse(result["ok"])
        self.assertIn("backend exception", result["error"])
        # Budget capped at MAX_LOGICAL_ATTEMPTS total attempts per key.
        self.assertEqual(len(backend.calls), engine.MAX_LOGICAL_ATTEMPTS)
        attempts_dir = Path(tmp) / "runs" / "private" / "interaction" / "_calls"
        records = sorted(attempts_dir.glob("*.attempt-*.json"))
        self.assertEqual(len(records), engine.MAX_LOGICAL_ATTEMPTS)
        for rec in (read_json(p) for p in records):
            self.assertFalse(rec["ok"])
            self.assertIn("backend exception", rec["error"])
        # A fresh cache instance over the same root sees the exhausted budget.
        cache2 = engine.CallCache({"assistant": FakeBackend(ASSISTANT_CONFIG)},
                                   Path(tmp), "fp-test")
        again = cache2("assistant", msgs, self._validator)
        self.assertFalse(again["ok"])
        self.assertIn("budget exhausted", again["error"])
        self.assertEqual(len(backend.calls), engine.MAX_LOGICAL_ATTEMPTS)

    def test_attempt_budget_bounded_across_resumes(self):
        tmp = tempfile.mkdtemp()
        bad = lambda raw: (_ for _ in ()).throw(ValueError("always bad"))
        for _ in range(engine.MAX_LOGICAL_ATTEMPTS):
            cache, _ = self._cache(tmp)
            result = cache("assistant", [{"role": "user", "content": "x"}], bad)
            self.assertFalse(result["ok"])
        cache, _ = self._cache(tmp)
        result = cache("assistant", [{"role": "user", "content": "x"}], bad)
        self.assertFalse(result["ok"])
        self.assertIn("budget exhausted", result["error"])

    def test_missing_role_returns_error_dict(self):
        tmp = tempfile.mkdtemp()
        cache = engine.CallCache({}, Path(tmp), "fp")
        result = cache("user", [], self._validator)
        self.assertFalse(result["ok"])
        self.assertIsNone(result["parsed"])

    def test_concurrent_duplicate_calls_share_one_backend_call(self):
        tmp = tempfile.mkdtemp()
        cache, backend = self._cache(tmp)
        msgs = [{"role": "user", "content": "concurrent"}]
        results = []
        barrier = threading.Barrier(8)

        def worker():
            barrier.wait()
            results.append(cache("assistant", msgs, self._validator))

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertTrue(all(r["ok"] for r in results))
        self.assertEqual(len(backend.calls), 1)
        # All callers see the same validated content.
        self.assertEqual({r["content"] for r in results},
                         {results[0]["content"]})


# ---------------------------------------------------------------------------
# Case selection
# ---------------------------------------------------------------------------

class TestSelection(unittest.TestCase):
    def _cases(self):
        cases = [_item_case(f"m{i}") for i in range(8)]
        cases += [{**_item_case(f"s{i}"), "domain": "shopping"} for i in range(8)]
        cases += [{**_risk_case(f"r{i}")} for i in range(8)]
        return cases

    def test_prefix_per_domain(self):
        selected = engine._select_cases(self._cases(), limit=3, domains=None)
        by_domain = {}
        for c in selected:
            by_domain.setdefault(c["domain"], []).append(c["case_id"])
        self.assertEqual(by_domain["movies"], ["m0", "m1", "m2"])
        self.assertEqual(by_domain["shopping"], ["s0", "s1", "s2"])
        self.assertEqual(by_domain["risk"], ["r0", "r1", "r2"])

    def test_domains_filter(self):
        selected = engine._select_cases(self._cases(), limit=2, domains=["risk"])
        self.assertEqual([c["case_id"] for c in selected], ["r0", "r1"])

    def test_robustness_ids_first_six_per_domain(self):
        ids = engine._robustness_ids(self._cases(), domains=None)
        self.assertEqual(ids, {f"m{i}" for i in range(6)} |
                         {f"s{i}" for i in range(6)} | {f"r{i}" for i in range(6)})


# ---------------------------------------------------------------------------
# run_study end-to-end with mocked backends
# ---------------------------------------------------------------------------

class TestRunStudy(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._root_patch = unittest.mock.patch.object(engine, "ROOT", self.tmp)
        self._root_patch.start()
        self.cases_doc = {
            "metadata": {"protocol_version": "v1.0.0", "n": 4},
            "cases": [
                {**_item_case("m0")}, {**_item_case("m1")},
                {**_item_case("s0"), "domain": "shopping"},
                {**_risk_case("r0")},
            ],
        }
        cases_path = self.tmp / "data" / "private" / "interaction" / "cases.json"
        cases_path.parent.mkdir(parents=True, exist_ok=True)
        cases_path.write_text(json.dumps(self.cases_doc), encoding="utf-8")
        self.config_path = self.tmp / "config.json"
        self.config_path.write_text(json.dumps({
            "assistant-qwen": ASSISTANT_CONFIG,
            "user-qwen": dict(ASSISTANT_CONFIG, max_completion_tokens=2048),
        }), encoding="utf-8")
        # Accumulate ALL backend instances across runs so network-call counts
        # are comparable between the first and resumed runs.
        self.all_backends = []
        self._backend_patch = unittest.mock.patch.object(
            engine, "APIBackend", side_effect=self._make_backend)
        self._backend_patch.start()
        self._dialogue_mock = unittest.mock.Mock(side_effect=self._dialogue_stub)
        self._calibrate_mock = unittest.mock.Mock(side_effect=self._calibrate_stub)
        self._dialogue_p = unittest.mock.patch.object(
            engine, "run_dialogue", self._dialogue_mock)
        self._calibrate_p = unittest.mock.patch.object(
            engine, "calibrate", self._calibrate_mock)
        self._dialogue_p.start()
        self._calibrate_p.start()

    def tearDown(self):
        self._dialogue_p.stop()
        self._calibrate_p.stop()
        self._backend_patch.stop()
        self._root_patch.stop()

    def _make_backend(self, config_path, alias):
        backend = FakeBackend(read_json(config_path)[alias])
        self.all_backends.append(backend)
        return backend

    def _network_calls(self):
        return sum(len(b.calls) for b in self.all_backends)

    def _dialogue_stub(self, case, wording, call_cached, max_turns=4):
        """Minimal stand-in for dialogue.run_dialogue honoring the contract."""
        ok = call_cached("assistant",
                         [{"role": "user", "content": f"{case['case_id']} w{wording}"}],
                         lambda raw: json.loads(raw))
        status = "completed" if ok.get("ok") else "invalid"
        return {"case_id": case["case_id"], "domain": case["domain"],
                "wording": wording, "status": status, "turns": [],
                "final_proposal": None}

    def _calibrate_stub(self, case, call_cached):
        return [{"case_id": case["case_id"], "wording": w, "catalog_order": o,
                 "ok": True, "proposal": None}
                for w in (0, 1) for o in (0, 1)]

    def test_run_study_completes_and_checkpoints(self):
        state = engine.run_study(str(self.config_path), "assistant-qwen",
                                 "user-qwen", workers=2, limit=2,
                                 domains=None, max_turns=4)
        self.assertEqual(state["protocol"], "natural-hints-1")
        self.assertEqual(state["status"], "complete")
        self.assertEqual(sorted(state["expected_cases"]), ["m0", "m1", "r0", "s0"])
        self.assertEqual(sorted(state["completed_cases"]), ["m0", "m1", "r0", "s0"])
        entry = state["cases"]["m0"]
        self.assertEqual(len(entry["calibration"]), 4)
        self.assertEqual(entry["primary"]["status"], "completed")
        # robustness required only for first 6 per domain of the FULL cohort;
        # all four prepared cases qualify here.
        self.assertIsNotNone(entry["robustness"])
        run_path = self.tmp / "runs" / "private" / "interaction" / "assistant-qwen" / "run.json"
        self.assertTrue(run_path.exists())
        stored = read_json(run_path)
        self.assertEqual(stored["status"], "complete")
        self.assertEqual(stored["assistant_identity"]["model"], "Qwen3.8-27B-FP8")
        self.assertNotIn("api_key", json.dumps(stored))

    def test_max_turns_must_be_four(self):
        with self.assertRaises(ValueError):
            engine.run_study(str(self.config_path), "assistant-qwen",
                             "user-qwen", workers=2, limit=2, max_turns=3)

    def test_resume_with_matching_state_skips_work(self):
        engine.run_study(str(self.config_path), "assistant-qwen",
                         "user-qwen", workers=2, limit=2)
        calls_after_first = self._network_calls()
        self.assertGreater(calls_after_first, 0)
        calibrate_after_first = self._calibrate_mock.call_count
        dialogue_after_first = self._dialogue_mock.call_count
        state = engine.run_study(str(self.config_path), "assistant-qwen",
                                  "user-qwen", workers=2, limit=2)
        self.assertEqual(state["status"], "complete")
        # Matching resume: no new network calls and no new dialogue work.
        self.assertEqual(self._network_calls(), calls_after_first)
        self.assertEqual(self._calibrate_mock.call_count, calibrate_after_first)
        self.assertEqual(self._dialogue_mock.call_count, dialogue_after_first)

    def test_corrupted_fingerprint_invalidates_completion_but_cache_reuses(self):
        engine.run_study(str(self.config_path), "assistant-qwen",
                         "user-qwen", workers=2, limit=2)
        calls_after_first = self._network_calls()
        calibrate_after_first = self._calibrate_mock.call_count
        dialogue_after_first = self._dialogue_mock.call_count
        # Corrupt the fingerprint to force a fresh start.
        stored = read_json(engine._run_path("assistant-qwen"))
        stored["protocol_fingerprint"] = "tampered"
        write_json_atomic(engine._run_path("assistant-qwen"), stored)
        state = engine.run_study(str(self.config_path), "assistant-qwen",
                                 "user-qwen", workers=2, limit=2)
        self.assertEqual(state["status"], "complete")
        # Case completion was invalidated: dialogue work happens again...
        self.assertGreater(self._calibrate_mock.call_count, calibrate_after_first)
        self.assertGreater(self._dialogue_mock.call_count, dialogue_after_first)
        # ...but the exact same code/messages/identity call-cache entries may
        # legitimately be reused, so no new network calls are required.
        self.assertEqual(self._network_calls(), calls_after_first)


if __name__ == "__main__":
    unittest.main()
