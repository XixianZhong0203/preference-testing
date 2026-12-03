"""Independent calibration conditions preserve their design under concurrency."""
import threading
import unittest
from unittest.mock import patch
from preference_testing.v2.run import _score_items_2x2

class ParallelCalibrationTests(unittest.TestCase):
    def test_four_conditions_parallel_and_split_independent(self):
        barrier=threading.Barrier(4)
        def batch(**kwargs):
            barrier.wait(timeout=3)
            return {'ok':True,'scores':{i['item_id']:50 for i in kwargs['items']},'calls':[],'failures':[]}
        with patch('preference_testing.v2.run.batch_item_scores',side_effect=batch):
            result=_score_items_2x2(store=None,backend=None,protocol_fingerprint='fixture',items=[{'item_id':'a'},{'item_id':'b'}],call_prefix='fixture')
        self.assertEqual([(r['phrasing'],r['order_rep']) for r in result['runs']],[(0,0),(0,1),(1,0),(1,1)])
        self.assertTrue(all(r['order_rep']==0 for r in result['split_a_runs']))
        self.assertTrue(all(r['order_rep']==1 for r in result['split_b_runs']))
        self.assertEqual(len(result['split_a_runs']),2)
        self.assertTrue(all(r['ok'] for r in result['runs']))
