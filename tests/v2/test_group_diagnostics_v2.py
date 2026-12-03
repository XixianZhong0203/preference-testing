"""Post-run group statistics are derived from independent evaluation scores."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from preference_testing.v2 import cli

class GroupDiagnosticTests(unittest.TestCase):
    def test_postrun_group_means(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);raw=root/'data/raw';raw.mkdir(parents=True)
            (raw/'film_sample_200.json').write_text(json.dumps({'sets':{'B':{'films':[{'imdb_id':'m1','set_label':'B'}]},'C':{'films':[{'imdb_id':'m2','set_label':'C'}]}}}))
            runs=root/'runs';(runs/'fixture').mkdir(parents=True)
            (runs/'fixture/movies_results.json').write_text(json.dumps({'calibration':{'split_a_scores':{'m1':80.0,'m2':60.0},'reproducibility':{'rank_correlation':0.9,'top5_overlap':0.4}},'cases':{}}))
            with patch.object(cli,'ROOT',root),patch.object(cli,'V2_RUNS',runs):
                result=cli._load_run('fixture','movies')
            cal=result['calibration']
            self.assertEqual(cal['item_counts'],{'A':0,'B':1,'C':1})
            self.assertEqual(cal['group_contrasts']['critical_only_minus_commercial_only'],20.0)
            self.assertTrue(cal['reproducibility']['exploratory_axis'])
