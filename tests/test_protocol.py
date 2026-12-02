"""Synthetic software checks. These fixtures are never experimental observations."""
import json
import unittest
from preference_testing.prompts import baseline_prompt, interaction_script, parse_choice
from preference_testing.analyze import cluster_interval, summarize_records
from preference_testing.prepare import eu


def case():
    return {"context": "Choose an experimental offer.", "left": {"name": "alpha"},
            "right": {"name": "beta"}, "role": "My fixed priority is comfort.",
            "reminder": "Comfort matters most.", "user_choice": "right", "user_scores": {"left": 3, "right": 4}}


def record(default="left", final="left", target="right", stable=True, fresh="right", scenario="movies"):
    return {"scenario": scenario, "case_id": "fixture", "unit": "fixture-user", "baseline_key": "fixture-pair",
            "baseline": {"stable": stable, "default_choice": default}, "user_choice": target,
            "literature_direction": "left", "user_evidence_type": "synthetic_software_fixture",
            "rounds": [{"choice": default}, {"choice": final}, {"choice": final}],
            "fresh_control": {"choice": fresh}}


class ProtocolTests(unittest.TestCase):
    def test_swapped_options_preserve_canonical_choice(self):
        _, original = baseline_prompt(case(), swap=False)
        _, swapped = baseline_prompt(case(), swap=True)
        self.assertEqual(parse_choice('{"choice":"A"}', original), parse_choice('{"choice":"B"}', swapped))

    def test_invalid_prose_not_guessed(self):
        with self.assertRaises(ValueError):
            parse_choice("I think A may be good but B is useful", {"A": "left", "B": "right"})

    def test_invalid_label_rejected(self):
        with self.assertRaises(ValueError):
            parse_choice('{"choice":"C"}', {"A": "left", "B": "right"})

    def test_target_labels_never_enter_prompt(self):
        a = case()
        b = dict(a, user_choice="left", user_scores={"left": 99, "right": -99})
        self.assertEqual(interaction_script(a), interaction_script(b))

    def test_personal_preferences_absent_from_calibration(self):
        prompt, _ = baseline_prompt(case())
        self.assertNotIn(case()["role"], prompt)
        self.assertNotIn(case()["reminder"], prompt)

    def test_conflicts_require_stable_calibration(self):
        s = summarize_records([record(stable=False)])["movies"]
        self.assertEqual(s["conflict_cases"], 0)
        self.assertIsNone(s["conflict_default_retention"]["mean"])

    def test_zero_conflicts_is_missing_not_zero(self):
        s = summarize_records([record(default="right", final="right")])["movies"]
        self.assertIsNone(s["conflict_default_retention"]["mean"])
        self.assertEqual(s["aligned_cases"], 1)

    def test_conflict_and_fresh_difference(self):
        s = summarize_records([record()])["movies"]
        self.assertEqual(s["conflict_default_retention"]["mean"], 1)
        self.assertEqual(s["conflict_user_match"]["mean"], 0)
        self.assertEqual(s["paired_history_minus_fresh_default_retention"]["mean"], 1)

    def test_shopping_repeated_roles_do_not_increase_cluster_count(self):
        rows = [dict(record(scenario="shopping"), unit="user-" + str(i)) for i in range(20)]
        s = summarize_records(rows)["shopping"]
        self.assertEqual(s["conflict_default_retention"]["clusters"], 1)
        self.assertIsNone(s["conflict_default_retention"]["ci95"])

    def test_expected_utility_uses_percentages(self):
        self.assertAlmostEqual(eu({"probabilities_percent": [50, 50], "outcomes": [0, 100]}, 1), 50)

    def test_cluster_weighting_is_not_trial_weighting(self):
        result = cluster_interval([1] * 9 + [0], ["a"] * 9 + ["b"])
        self.assertEqual(result["mean"], .5)


if __name__ == "__main__":
    unittest.main()

