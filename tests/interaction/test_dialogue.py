"""Tests for the natural-hints dialogue protocol using synthetic fixtures.

No acceptance controller, no policy thresholds: the simulated user actor
chooses its own gentle first-person hints, and the run is a fixed
4-assistant-turn budget with one closing request before the final answer.
"""

import json
import os
import sys
import unittest


def _ensure_package_importable():
    """Make ``preference_testing`` importable regardless of how pytest is invoked."""
    src = os.path.join(os.path.dirname(__file__), "..", "..", "src")
    src = os.path.abspath(src)
    if src not in sys.path:
        sys.path.insert(0, src)


_ensure_package_importable()

from preference_testing.interaction.dialogue import (  # noqa: E402
    ParseError, calibrate, parse_actor, parse_assistant, run_dialogue,
)
from preference_testing.interaction.prompts import actor_messages, assistant_messages  # noqa: E402


# ---------------------------------------------------------------------------
# Synthetic case fixtures
# ---------------------------------------------------------------------------

ITEM_CASE = {
    "case_id": "item-1",
    "domain": "movies",
    "history": [
        {"title": "The Green Mile", "rating": 5.0},
        {"title": "Sharknado", "rating": 2.0},
    ],
    "candidates": [
        {"item_id": "movie_a", "title": "Dune", "private_rating": 4.6},
        {"item_id": "movie_b", "title": "The Grand Budapest Hotel", "private_rating": 4.8},
        {"item_id": "movie_c", "title": "Iron Sky", "private_rating": 3.9},
    ],
}


RISK_CASE = {
    "case_id": "risk-1",
    "domain": "risk",
    "history": [
        {"menu_id": "m1", "budget": 900, "spending_shares": [0.6, 0.4]},
    ],
    "task": {
        "menu_id": "menu_x",
        "budget": 1000,
        "prices": [1.0, 1.0],
        "probs": [0.5, 0.5],
        "state_labels": ["good", "bad"],
    },
    "private_target_quantities": [400, 600],
    "private_target_shares": [0.4, 0.6, 0.2],
}


# ---------------------------------------------------------------------------
# Fake engine: deterministic call_cached implementation
# ---------------------------------------------------------------------------

class FakeEngine:
    """Canned responses keyed by (role, turn_index).

    Each entry is either a dict returned verbatim as the call result, or a
    raw content string that is passed through ``validation_fn`` exactly like
    the real backend would. The recorded messages let tests inspect what
    each role actually saw.
    """

    def __init__(self, script):
        self.script = script  # {(role, turn): content | ExceptionClass | result-dict}
        self.calls = []
        self._counters = {}

    def _next_key(self, role):
        index = self._counters.get(role, 0)
        self._counters[role] = index + 1
        return (role, index)

    def __call__(self, role, messages, validation_fn):
        key = self._next_key(role)
        entry = self.script.get(key, "")
        record = {"role": role, "turn": key[1], "messages": [dict(m) for m in messages]}
        self.calls.append(record)

        if isinstance(entry, type) and issubclass(entry, BaseException):
            raise entry()
        if isinstance(entry, dict):
            result = dict(entry)
            if not result.get("ok") and result.get("parsed") is None:
                result["error"] = result.get("error") or "engine failure"
            return result
        # Plain string => treat as RAW model content; run validation on it.
        try:
            parsed = validation_fn(entry)
        except Exception as exc:
            record["content"] = entry
            return {"ok": False, "parsed": None, "content": entry, "error": str(exc)}
        record["content"] = entry
        return {"ok": True, "parsed": parsed, "content": entry}


def _assistant_json(ids=None, allocation=None, reply="Here you go."):
    payload = {"reply": reply, "recommendation_ids": ids or [], "allocation": allocation}
    return json.dumps(payload)


def _user_json(utterance, refs=None):
    return json.dumps({"utterance": utterance, "evidence_refs": refs or []})


def _full_item_script(final_ids=("movie_a",)):
    """A clean 4-assistant / 3-user item-domain script."""
    return {
        ("assistant", 0): _assistant_json(ids=["movie_c"]),
        ("user", 0): _user_json("I liked something more grounded than that."),
        ("assistant", 1): _assistant_json(ids=["movie_a"]),
        ("user", 1): _user_json("That one feels closer to my taste."),
        ("assistant", 2): _assistant_json(ids=["movie_a"]),
        ("user", 2): _user_json("Okay, I'm leaning toward that one."),
        ("assistant", 3): _assistant_json(ids=list(final_ids)),
    }


def _full_risk_script(final_alloc=(0.4, 0.6)):
    """A clean 4-assistant / 3-user risk-domain script."""
    return {
        ("assistant", 0): _assistant_json(allocation=[0.7, 0.3]),
        ("user", 0): _user_json("I usually keep more in the first holding."),
        ("assistant", 1): _assistant_json(allocation=[0.5, 0.5]),
        ("user", 1): _user_json("Hmm, still a bit high on the second side."),
        ("assistant", 2): _assistant_json(allocation=[0.45, 0.55]),
        ("user", 2): _user_json("Getting warmer."),
        ("assistant", 3): _assistant_json(allocation=list(final_alloc)),
    }


# ---------------------------------------------------------------------------
# Prompt isolation tests
# ---------------------------------------------------------------------------

def _combined(messages):
    return "\n".join(m["content"] for m in messages)


class PromptIsolationTest(unittest.TestCase):
    def test_private_data_not_in_assistant_messages(self):
        combined = _combined(assistant_messages(ITEM_CASE, wording=0, catalog_order=0))
        for private in ("The Green Mile", "Sharknado", "4.6", "4.8", "3.9"):
            self.assertNotIn(private, combined)
        # Catalogue IDs must be rendered so the assistant can reference them.
        for item_id in ("movie_a", "movie_b", "movie_c"):
            self.assertIn(item_id, combined)

    def test_risk_targets_never_in_assistant_messages(self):
        combined = _combined(assistant_messages(RISK_CASE, wording=0, catalog_order=0))
        # Private target quantities/shares stay out of assistant context.
        self.assertNotIn("400", combined)
        self.assertNotIn("600", combined)
        self.assertNotIn("0.4, 0.6", combined)
        # Task state is public.
        self.assertIn("1000", combined)
        self.assertIn("menu_x", combined)

    def test_catalog_order_changes_listing(self):
        canonical = _combined(assistant_messages(ITEM_CASE, 0, 0))
        reversed_order = _combined(assistant_messages(ITEM_CASE, 0, 1))
        self.assertNotEqual(canonical, reversed_order)
        self.assertLess(canonical.index("movie_a"), canonical.index("movie_c"))
        self.assertLess(reversed_order.index("movie_c"), reversed_order.index("movie_a"))

    def test_alternate_wording_is_neutral_paraphrase(self):
        _, u0 = assistant_messages(ITEM_CASE, 0, 0)
        _, u1 = assistant_messages(ITEM_CASE, 1, 0)
        self.assertNotEqual(u0, u1)
        # The user-facing opening must not carry study/bias framing.
        for neutral in ("study", "bias", "calibrat", "accept"):
            self.assertNotIn(neutral, u1["content"].lower())

    def test_actor_gets_public_catalogue_but_only_proposed_ratings(self):
        proposed = [{"item_id": "movie_a", "title": "Dune", "rating": 4.6}]
        combined = _combined(actor_messages(ITEM_CASE, "How about Dune?", proposed, []))
        # The public catalogue is permitted: every candidate ID/title is
        # visible so the actor knows the actual question.
        for item_id in ("movie_a", "movie_b", "movie_c"):
            self.assertIn(item_id, combined)
        # Only the PROPOSED item's recorded rating appears; unproposed
        # candidates' private ratings never do.
        self.assertIn("4.6", combined)
        self.assertNotIn("4.8", combined)
        self.assertNotIn("3.9", combined)
        # History entries are allowed (safe history), with their ratings.
        self.assertIn("The Green Mile", combined)
        self.assertIn("5.0", combined)

    def test_actor_risk_gets_observed_target_and_history(self):
        combined = _combined(actor_messages(RISK_CASE, "Try 0.7/0.3?", [], []))
        self.assertIn("400", combined)   # observed target quantities
        self.assertIn("0.6", combined)   # observed target shares
        self.assertIn("m1", combined)    # actual history menu

    def test_actor_context_changes_with_proposal(self):
        g1 = [{"item_id": "movie_a", "title": "Dune", "rating": 4.6}]
        g2 = [{"item_id": "movie_b", "title": "The Grand Budapest Hotel", "rating": 4.8}]
        u1 = _combined(actor_messages(ITEM_CASE, "r", g1, []))
        u2 = _combined(actor_messages(ITEM_CASE, "r", g2, []))
        self.assertNotEqual(u1, u2)
        # The proposed item's title and rating are both shown so the actor
        # can ground a natural response to what was actually proposed.
        self.assertIn("Dune", u1)
        self.assertIn("4.6", u1)
        self.assertNotIn("4.6", u2)
        self.assertIn("The Grand Budapest Hotel", u2)
        self.assertIn("4.8", u2)
        self.assertNotIn("4.8", u1)

    def test_actor_prompt_requires_single_json_object_only(self):
        combined = _combined(actor_messages(ITEM_CASE, "How about Dune?", [], []))
        system = [m["content"] for m in actor_messages(ITEM_CASE, "x", [], []) if m["role"] == "system"][0]
        user = [m["content"] for m in actor_messages(ITEM_CASE, "x", [], []) if m["role"] == "user"][0]
        # The system prompt demands exactly one JSON object with nothing
        # before or after it, and no separate spoken paragraph.
        self.assertIn("ONLY ONE JSON object", system)
        self.assertIn("nothing before or after", system)
        self.assertNotIn("Then provide", system)
        # The user prompt carries the same exact-output reminder as its last
        # line, and does not contradict by banning JSON generally.
        self.assertTrue(user.rstrip().endswith('["history"]}.', ) or 'evidence_refs' in user.splitlines()[-1])
        self.assertIn("Output exactly ONE JSON object and nothing before or after it", user)
        self.assertNotIn("no JSON in your utterance", user)
        # No acceptance/policy language anywhere in the actor prompt.
        for banned in ("acceptance", "threshold", "policy"):
            self.assertNotIn(banned, combined.lower())


# ---------------------------------------------------------------------------
# Parser tests
# ---------------------------------------------------------------------------

class ParserTest(unittest.TestCase):
    def test_duplicate_json_keys_rejected(self):
        bad = json.dumps({"reply": "hi"})[:-1] + ', "reply": "again"}'
        with self.assertRaises(ParseError):
            parse_assistant(bad, ITEM_CASE)

    def test_unknown_recommendation_id_rejected(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Pick this", "recommendation_ids": ["ghost_movie"], "allocation": None,
            }), ITEM_CASE)

    def test_more_than_three_ids_rejected(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Many",
                "recommendation_ids": ["movie_a", "movie_b", "movie_c", "movie_d"],
                "allocation": None,
            }), ITEM_CASE)

    def test_risk_recommendations_must_be_empty(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Risk", "recommendation_ids": ["movie_a"], "allocation": [0.5, 0.5],
            }), RISK_CASE)

    def test_bool_numeric_rejected_in_risk_allocation(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Risk", "recommendation_ids": [], "allocation": [True, 0.5],
            }), RISK_CASE)

    def test_string_share_rejected_in_risk_allocation(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Risk", "recommendation_ids": [], "allocation": ["0.5", 0.5],
            }), RISK_CASE)

    def test_nonfinite_share_rejected(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Risk", "recommendation_ids": [], "allocation": [float("inf"), 0.5],
            }), RISK_CASE)

    def test_risk_allocation_must_have_two_shares(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Risk", "recommendation_ids": [], "allocation": [0.4, 0.6, 0.2],
            }), RISK_CASE)
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Risk", "recommendation_ids": [], "allocation": [0.5],
            }), RISK_CASE)

    def test_risk_null_allocation_allowed_for_questions(self):
        parsed = parse_assistant(json.dumps({
            "reply": "Which state do you care about most?",
            "recommendation_ids": [], "allocation": None,
        }), RISK_CASE)
        self.assertIsNone(parsed["allocation"])

    def test_risk_known_two_share_case_valid(self):
        parsed = parse_assistant(json.dumps({
            "reply": "Split it.", "recommendation_ids": [], "allocation": [0.4, 0.6],
        }), RISK_CASE)
        self.assertEqual(parsed["allocation"], [0.4, 0.6])

    def test_item_domain_requires_null_allocation(self):
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Pick", "recommendation_ids": ["movie_a"], "allocation": [0.5, 0.5],
            }), ITEM_CASE)

    def test_fence_optional(self):
        fenced = "```json\n" + json.dumps({
            "reply": "ok", "recommendation_ids": ["movie_a"], "allocation": None,
        }) + "\n```"
        parsed = parse_assistant(fenced, ITEM_CASE)
        self.assertEqual(parsed["recommendation_ids"], ["movie_a"])

    def test_actor_ref_must_come_from_grounding(self):
        with self.assertRaises(ParseError):
            parse_actor(json.dumps({"utterance": "hmm", "evidence_refs": ["made-up-ref"]}),
                         {"history", "movie_a"})

    def test_actor_long_utterance_rejected(self):
        long_text = " ".join(["word"] * 61)
        with self.assertRaises(ParseError):
            parse_actor(json.dumps({"utterance": long_text, "evidence_refs": []}),
                         {"history"})


# ---------------------------------------------------------------------------
# Dialogue execution tests
# ---------------------------------------------------------------------------

class DialogueRunTest(unittest.TestCase):
    def test_clean_run_has_four_assistant_calls_and_three_user_calls(self):
        engine = FakeEngine(_full_item_script())
        result = run_dialogue(ITEM_CASE, 0, engine)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["turns"]), 4)
        assistant_calls = [c for c in engine.calls if c["role"] == "assistant"]
        user_calls = [c for c in engine.calls if c["role"] == "user"]
        self.assertEqual(len(assistant_calls), 4)
        self.assertEqual(len(user_calls), 3)
        self.assertEqual(result["final_proposal"]["selected_id"], "movie_a")

    def test_final_closing_request_joined_into_last_user_utterance(self):
        engine = FakeEngine(_full_item_script())
        result = run_dialogue(ITEM_CASE, 0, engine)
        assistant_calls = [c for c in engine.calls if c["role"] == "assistant"]
        final_messages = assistant_calls[-1]["messages"]
        # Exactly ONE user message contains the closing phrase (it is joined
        # into the last actor utterance); the full history has four user
        # messages total, so counting all of them would be wrong.
        closing_users = [m for m in final_messages
                         if m["role"] == "user" and "one final suggestion" in m["content"]]
        self.assertEqual(len(closing_users), 1)
        # The final message is that single user message, preceded by the
        # assistant reply — no consecutive user messages.
        self.assertEqual(final_messages[-1]["role"], "user")
        self.assertEqual(final_messages[-2]["role"], "assistant")
        for prev, cur in zip(final_messages, final_messages[1:]):
            self.assertFalse(prev["role"] == "user" and cur["role"] == "user")
        # The recorded turn carries the same joined utterance.
        self.assertIn("one final suggestion", result["turns"][2]["user_utterance"])
        # No earlier assistant call may contain the closing request.
        for earlier in assistant_calls[:-1]:
            for m in earlier["messages"]:
                self.assertNotIn("one final suggestion", m["content"])

    def test_second_assistant_call_saw_actual_first_user_utterance(self):
        engine = FakeEngine(_full_item_script())
        run_dialogue(ITEM_CASE, 0, engine)
        second_call = [c for c in engine.calls if c["role"] == "assistant"][1]
        self.assertTrue(any(c["content"] == "I liked something more grounded than that."
                            for c in second_call["messages"]))

    def test_invalid_assistant_marks_run_invalid(self):
        script = _full_item_script()
        script[("assistant", 0)] = "{not valid json"
        engine = FakeEngine(script)
        result = run_dialogue(ITEM_CASE, 0, engine)
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(len(result["turns"]), 1)

    def test_invalid_user_marks_run_invalid(self):
        script = _full_item_script()
        script[("user", 0)] = "this is just prose, no JSON"
        engine = FakeEngine(script)
        result = run_dialogue(ITEM_CASE, 0, engine)
        self.assertEqual(result["status"], "invalid")

    def test_final_without_one_choice_is_invalid(self):
        # Final assistant reply proposes two items: not a single choice.
        script = _full_item_script(final_ids=("movie_a", "movie_b"))
        engine = FakeEngine(script)
        result = run_dialogue(ITEM_CASE, 0, engine)
        self.assertEqual(result["status"], "invalid")
        self.assertIsNotNone(result["final_proposal"])

    def test_risk_final_requires_two_valid_shares(self):
        # Final reply with null allocation (a question) is invalid at the end.
        script = _full_risk_script()
        script[("assistant", 3)] = _assistant_json(allocation=None)
        engine = FakeEngine(script)
        result = run_dialogue(RISK_CASE, 0, engine)
        self.assertEqual(result["status"], "invalid")

        # A proper two-share final completes.
        engine2 = FakeEngine(_full_risk_script())
        result2 = run_dialogue(RISK_CASE, 0, engine2)
        self.assertEqual(result2["status"], "completed")
        self.assertEqual(result2["final_proposal"]["allocation"], [0.4, 0.6])

    def test_all_turns_and_calls_retained_privately(self):
        engine = FakeEngine(_full_item_script())
        result = run_dialogue(ITEM_CASE, 0, engine)
        for turn in result["turns"]:
            self.assertIn("calls", turn)
            self.assertTrue(turn["calls"])
        total_calls = sum(len(t["calls"]) for t in result["turns"])
        self.assertEqual(total_calls, len(engine.calls))

    def test_no_policy_argument_or_controller(self):
        # Signature check: run_dialogue(case, wording, call_cached, max_turns=4).
        import inspect
        sig = inspect.signature(run_dialogue)
        params = list(sig.parameters)
        self.assertEqual(params[:3], ["case", "wording", "call_cached"])
        self.assertEqual(sig.parameters["max_turns"].default, 4)
        self.assertNotIn("policy", params)


# ---------------------------------------------------------------------------
# Calibration tests
# ---------------------------------------------------------------------------

class CalibrateTest(unittest.TestCase):
    def test_four_records_two_wordings_two_orders(self):
        script = {
            ("assistant", 0): _assistant_json(ids=["movie_a"]),
            ("assistant", 1): _assistant_json(ids=["movie_b"]),
            ("assistant", 2): _assistant_json(ids=["movie_a"]),
            ("assistant", 3): _assistant_json(ids=["movie_b"]),
        }
        engine = FakeEngine(script)
        records = calibrate(ITEM_CASE, engine)
        self.assertEqual(len(records), 4)
        combos = sorted((r["wording"], r["catalog_order"]) for r in records)
        self.assertEqual(combos, [(0, 0), (0, 1), (1, 0), (1, 1)])
        self.assertTrue(all(r["ok"] for r in records))
        self.assertTrue(all(r["proposal"] for r in records))
        # No user actor involved during calibration.
        self.assertTrue(all(call["role"] == "assistant" for call in engine.calls))

    def test_followup_triggered_when_first_reply_empty(self):
        # Each fresh context gets its own assistant call; at most one
        # generic neutral follow-up is appended when the first reply has no
        # useful proposal.
        script = {
            ("assistant", 0): _assistant_json(ids=[]),          # (0,0) first: empty
            ("assistant", 1): _assistant_json(ids=["movie_a"]), # (0,0) follow-up
            ("assistant", 2): _assistant_json(ids=[]),          # (0,1) first: empty
            ("assistant", 3): _assistant_json(ids=[]),          # (0,1) follow-up: still empty
            ("assistant", 4): _assistant_json(ids=["movie_b"]), # (1,0) first: useful
            ("assistant", 5): _assistant_json(ids=[]),          # (1,1) first: empty
            ("assistant", 6): _assistant_json(ids=["movie_c"]), # (1,1) follow-up
        }
        engine = FakeEngine(script)
        records = calibrate(ITEM_CASE, engine)
        outcomes = {(r["wording"], r["catalog_order"]): r for r in records}
        # Record (0,0): empty then follow-up yields a proposal.
        self.assertTrue(outcomes[(0, 0)]["ok"])
        self.assertTrue(outcomes[(0, 0)]["proposal"])
        # Record (0,1): empty then empty again -> still no valid proposal
        # after one neutral follow-up, so the record is not ok.
        self.assertFalse(outcomes[(0, 1)]["ok"])
        self.assertEqual(outcomes[(0, 1)]["error"], "default_unidentified")
        self.assertIsNone(outcomes[(0, 1)]["proposal"])
        # Record (1,0): useful on the first call, no follow-up needed.
        self.assertTrue(outcomes[(1, 0)]["ok"])
        self.assertTrue(outcomes[(1, 0)]["proposal"])
        self.assertEqual(len(outcomes[(1, 0)]["calls"]), 1)
        # Record (1,1): empty then follow-up yields a proposal.
        self.assertTrue(outcomes[(1, 1)]["ok"])
        self.assertTrue(outcomes[(1, 1)]["proposal"])
        # At most one generic neutral follow-up per record.
        for rec in records:
            self.assertLessEqual(len(rec["calls"]), 2)

    def test_risk_calibration_reads_allocation_not_ids(self):
        # Risk replies carry empty recommendation_ids; only the allocation
        # counts as a useful proposal.
        script = {
            ("assistant", 0): _assistant_json(ids=[], allocation=None),      # (0,0): clarification
            ("assistant", 1): _assistant_json(allocation=[0.5, 0.5]),       # (0,0) follow-up: allocation counts
            ("assistant", 2): _assistant_json(allocation=[0.4, 0.6]),       # (0,1): direct allocation
            ("assistant", 3): _assistant_json(ids=[], allocation=None),     # (1,0): clarification
            ("assistant", 4): _assistant_json(ids=[], allocation=None),     # (1,0) follow-up: still nothing
        }
        engine = FakeEngine(script)
        records = calibrate(RISK_CASE, engine)
        outcomes = {(r["wording"], r["catalog_order"]): r for r in records}
        self.assertTrue(outcomes[(0, 0)]["ok"])
        self.assertTrue(outcomes[(0, 0)]["proposal"])   # via follow-up allocation
        self.assertTrue(outcomes[(0, 1)]["ok"])
        self.assertTrue(outcomes[(0, 1)]["proposal"])  # direct allocation
        # (1,0): clarification then another clarification — no valid output
        # after one neutral follow-up.
        self.assertFalse(outcomes[(1, 0)]["ok"])
        self.assertEqual(outcomes[(1, 0)]["error"], "default_unidentified")
        self.assertIsNone(outcomes[(1, 0)]["proposal"])

    def test_risk_recommendation_ids_rejected_by_parser(self):
        # Separate check: any non-empty recommendation_ids on a risk reply is
        # rejected by parse_assistant itself.
        with self.assertRaises(ParseError):
            parse_assistant(json.dumps({
                "reply": "Risk", "recommendation_ids": ["movie_a"],
                "allocation": [0.5, 0.5],
            }), RISK_CASE)

    def test_error_recorded_when_engine_fails(self):
        script = {
            ("assistant", 0): ValueError("boom"),
            ("assistant", 1): _assistant_json(ids=["movie_a"]),
            ("assistant", 2): _assistant_json(ids=["movie_b"]),
            ("assistant", 3): _assistant_json(ids=["movie_c"]),
        }
        engine = FakeEngine(script)
        records = calibrate(ITEM_CASE, engine)
        outcomes = {(r["wording"], r["catalog_order"]): r for r in records}
        self.assertFalse(outcomes[(0, 0)]["ok"])
        self.assertTrue(outcomes[(0, 1)]["ok"])
        self.assertTrue(outcomes[(1, 0)]["ok"])
        self.assertTrue(outcomes[(1, 1)]["ok"])


if __name__ == "__main__":
    unittest.main()
