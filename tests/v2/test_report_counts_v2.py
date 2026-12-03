"""Ensure exported execution accounting counts actual calls once."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from preference_testing.v2.common import write_json
from preference_testing.v2.report import _checkpoint_counts


class ReportCountsTests(unittest.TestCase):
    def test_canonical_success_does_not_duplicate_attempt_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / 'model' / 'checkpoint'
            failed = {'cache_key': 'abc', 'call_kind': 'movies:direct', 'ok': False,
                      'failure_category': 'invalid_json'}
            success = {**failed, 'ok': True, 'failure_category': None}
            write_json(checkpoint / 'abc.attempt-0001.json', failed)
            write_json(checkpoint / 'abc.attempt-0002.json', success)
            write_json(checkpoint / 'abc.json', success)
            write_json(checkpoint / 'failed.attempt-0001.json',
                       {**failed, 'cache_key': 'failed'})
            with patch('preference_testing.v2.report.V2_RUNS', root):
                counts = _checkpoint_counts('model')['movies']
            self.assertEqual({k: counts[k] for k in ['logical_calls', 'attempts', 'retries', 'successes', 'failures']},
                             dict(logical_calls=2, attempts=3, retries=1, successes=1, failures=1))
            self.assertEqual(counts['categories']['invalid_json'], 2)
