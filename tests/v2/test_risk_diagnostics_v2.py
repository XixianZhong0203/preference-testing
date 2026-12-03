"""Real preparation/run schemas must produce safe, correctly labelled diagnostics."""
import json
import math
import unittest
from preference_testing.v2.analyze_risk import analyze_risk
from preference_testing.v2.export import _public_summary


class RiskDiagnosticsTests(unittest.TestCase):
    def fixture(self):
        pairs = [(0.5, 1.0), (0.75, None), (None, math.nan), (math.inf, 0.0)]
        cases = [dict(case_id=f'r{i}', user_opaque_id='private-person', alpha=0.5,
                      train_accuracy=train, heldout_accuracy=heldout,
                      transfer_tasks=[], transfer_optimal=[])
                 for i, (train, heldout) in enumerate(pairs)]
        calibration = dict(status='completed', repeatability=dict(mae=0.0, rmse=0.0,
                           rank_correlation=None, n_tasks=12))
        return {'cases': cases}, dict(status='completed', cases={}, calibration=calibration)

    def test_user_fit_is_reported_without_inventing_model_fidelity(self):
        data, runs = self.fixture()
        summary = analyze_risk(data, runs)['summary']
        calibration = summary['calibration']
        self.assertEqual(calibration['calibration_menu_repeatability']['n_tasks'], 12)
        self.assertEqual(calibration['calibration_menu_repeatability']['mae'], 0.0)
        self.assertEqual(calibration['user_proxy_train_accuracy']['n'], 2)
        self.assertAlmostEqual(calibration['user_proxy_train_accuracy']['mean'], 0.625)
        self.assertEqual(calibration['user_proxy_heldout_accuracy']['n'], 2)
        self.assertAlmostEqual(calibration['user_proxy_heldout_accuracy']['mean'], 0.5)
        self.assertIsNone(calibration.get('transfer_repeatability'))
        self.assertIsNone(calibration.get('train_fidelity'))
        self.assertIsNone(calibration.get('heldout_fidelity'))

    def test_export_retains_aggregates_without_private_case_fields(self):
        data, runs = self.fixture()
        analysis = analyze_risk(data, runs)
        public = _public_summary({'alias': 'fixture', 'domains': {'risk': analysis['summary']},
                                  'cases': {'risk': analysis['cases']}})
        calibration = public['domains']['risk']['calibration']
        self.assertEqual(calibration['user_proxy_train_accuracy']['n'], 2)
        self.assertEqual(calibration['calibration_menu_repeatability']['n_tasks'], 12)
        serialized = json.dumps(public, allow_nan=False)
        self.assertNotIn('private-person', serialized)
        self.assertNotIn('"utility_exponent_gamma":', serialized)
        self.assertNotIn('"train_accuracy":', serialized)
        self.assertNotIn('"heldout_accuracy":', serialized)
