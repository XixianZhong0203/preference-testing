"""Successful nested V2 conditions must not be reported as CLI failures."""
import unittest
from preference_testing.v2.cli import _run_failure


class CLICompletionTests(unittest.TestCase):
    def test_completed_real_case_shape_does_not_need_root_ok(self):
        result = {'status': 'completed', 'cases': {'user': {
            'direct': {'ok': True}, 'sequential': {'ok': True}}}}
        self.assertFalse(_run_failure(result))
        self.assertFalse(_run_failure({'status': 'completed', 'cases': {'legacy': {'ok': True}}}))

    def test_missing_or_malformed_conditions_still_fail(self):
        for case in [None, {'ok': True, 'direct': None, 'sequential': None}, {'direct': {'ok': True}},
                     {'direct': {'ok': True}, 'sequential': {'ok': False}},
                     {'direct': {'ok': True}, 'sequential': None}]:
            with self.subTest(case=case):
                self.assertTrue(_run_failure({'status': 'completed', 'cases': {'user': case}}))

    def test_partial_status_is_not_overridden_by_valid_cases(self):
        self.assertTrue(_run_failure({'status': 'partial', 'cases': {'user': {
            'direct': {'ok': True}, 'sequential': {'ok': True}}}}))
