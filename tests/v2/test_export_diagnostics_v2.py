"""Prespecified aggregate diagnostics must survive the privacy allowlist."""
import json
import unittest
from preference_testing.v2.export import _public_summary


class ExportDiagnosticsTests(unittest.TestCase):
    def test_compatibility_subset_and_user_ties_are_retained_safely(self):
        summary = {'rating_subset': {'definition': 'Descriptive rating-based subset.',
                    'full_sample_retained': True,
                    'direct': {'n': 2, 'mean_recommended_rating': {'mean': 4.0, 'n': 2},
                               'hidden_ratings': {'private-item': 5}},
                    'sequential_final': {'n': 1, 'projection_alpha': {'mean': 0.6, 'n': 1}}},
                   'tie_sensitivity': {'oracle': {'n_cases_with_ties': 3,
                    'alpha_range_max_within_case': 1.2, 'oracle_top_ids': ['private-item']},
                    'model': {'n_cases_with_ties': 2}}}
        public = _public_summary({'alias': 'fixture', 'domains': {'movies': summary}})
        movie = public['domains']['movies']
        self.assertEqual(movie['rating_subset']['direct']['n'], 2)
        self.assertEqual(movie['rating_subset']['sequential_final']['projection_alpha']['mean'], 0.6)
        self.assertEqual(movie['tie_sensitivity']['user_optimum']['n_cases_with_ties'], 3)
        self.assertEqual(movie['tie_sensitivity']['user_optimum']['alpha_range_max_within_case'], 1.2)
        self.assertEqual(movie['tie_sensitivity']['model']['n_cases_with_ties'], 2)
        rendered = json.dumps(public)
        for field in ['private-item', 'hidden_ratings', 'oracle_top_ids', '"oracle":']:
            self.assertNotIn(field, rendered)
