"""Decoder changes recover explicit decisions, never missing or ambiguous choices."""
import unittest
from preference_testing.v2.parsing import safe_parse_allocations, classify_response_failure

class FormatTests(unittest.TestCase):
    def test_one_json_fence_with_preamble(self):
        text='Explanation.\n```json\n{"allocations":[{"task_id":"t1","x_A":40}]}\n```\n'
        result=safe_parse_allocations(text,['t1'])
        self.assertTrue(result['ok'])
        self.assertEqual(result['allocations'],{'t1':40})
        self.assertEqual(result['format_mode'],'embedded_fenced_json')

    def test_multiple_json_blocks_rejected(self):
        block='```json\n{"allocations":[{"task_id":"t1","x_A":40}]}\n```'
        self.assertFalse(safe_parse_allocations(block+'\n'+block,['t1'])['ok'])

    def test_fence_does_not_relax_schema(self):
        text='Explanation.\n```json\n{"allocations":[{"task_id":"unknown","x_A":40}]}\n```'
        self.assertEqual(safe_parse_allocations(text,['t1'])['error_category'],'unknown_id')
        self.assertFalse(safe_parse_allocations('choose about forty points',['t1'])['ok'])

    def test_interrupt_is_not_provider_failure(self):
        self.assertEqual(classify_response_failure({'ok':False,'error':'transport_output_not_json','returncode':-2}),'operator_interrupt')
