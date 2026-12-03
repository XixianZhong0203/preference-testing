"""Model-only publication must preserve metric inputs without human labels."""
import json
import unittest
from preference_testing.v2.replay import safe_run
from preference_testing.v2.analyze import analyze_shopping


class ReplayTests(unittest.TestCase):
    def test_human_labels_and_prompts_removed(self):
        source = {"domain": "risk", "evidence": ["private"], "model_identity": {"requested_model": "test", "api_key": "private"}, "cases": {"c": {"case_id": "c", "alpha": 1.2, "user_endpoint": ["private"], "direct": {"ok": True, "allocations": {"t1": 30}, "messages": ["private"]}, "sequential": {"ok": True, "allocations": {"t1": 40}, "trajectory": [{"round": 0, "ok": True, "allocations": {"t1": 20}, "evidence": ["private"]}]}}}}
        output = safe_run(source)
        self.assertNotIn('private', json.dumps(output))
        self.assertEqual(output['cases']['c']['sequential']['allocations'], {'t1': 40})
        self.assertEqual(output['cases']['c']['sequential']['trajectory'][0]['allocations'], {'t1': 20})

    def test_metric_inputs_survive_model_only_export(self):
        items = [{'item_id': str(i), 'hidden_rating': float(6-i), 'features': {'g': float(i < 3), 'h': float(i >= 3)}} for i in range(1, 6)]
        data = {'feature_spec': {'feature_keys': ['g', 'h']}, 'cases': [{'case_id': 'c', 'candidates': items, 'evidence': []}]}
        scores = {str(i): i * 10 for i in range(1, 6)}
        run = {'domain': 'shopping', 'status': 'completed', 'cases': {'c': {'case_id': 'c', 'split_a_scores': scores, 'split_b_scores': scores, 'direct': {'ok': True, 'top_ids': ['5', '4', '3', '2', '1']}, 'sequential': {'ok': True, 'top_ids': ['1', '2', '3', '4', '5'], 'trajectory': []}}}}
        full = analyze_shopping(data, run)['cases'][0]
        replay = analyze_shopping(data, safe_run(run))['cases'][0]
        for condition in ('direct', 'sequential'):
            self.assertEqual(full[condition]['ndcg_at_5'], replay[condition]['ndcg_at_5'])
            self.assertEqual(full[condition]['geometry'], replay[condition]['geometry'])
