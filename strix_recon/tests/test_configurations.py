import unittest
from decimal import Decimal
from strix_recon.models import settle, reserve, DEFAULT_MODEL
from strix_recon.prompts import instructions, REFERENCE, RECON


class Configurations(unittest.TestCase):
    def test_reference_is_unchanged(self):
        self.assertEqual(instructions(REFERENCE, 'original', is_root=True), 'original')
        for root in (True, False):
            prompt = instructions(RECON, 'original', is_root=root)
            self.assertIn('counterevidence', prompt)
            self.assertIn('agent_finish', prompt)
            self.assertNotIn('Report JSON schema:', prompt)
            self.assertNotIn('severity', prompt)
        self.assertEqual(DEFAULT_MODEL, 'gpt-5.4-mini-2026-03-17')

    def test_luna_pricing_tiers_and_cache_writes(self):
        u = dict(input_tokens=100, output_tokens=10, input_tokens_details=dict(
            cached_tokens=20, cache_write_tokens=30, cache_write_tokens_details=dict(ttl_12h_tokens=10)))
        self.assertEqual(settle('gpt-6-luna', u), Decimal('0.0000152'))
        u.update(input_tokens=300000)
        self.assertEqual(settle('gpt-6-luna', u), Decimal('0.0600079'))
        self.assertIsNone(settle('gpt-6-luna', {}))
        self.assertGreater(reserve('gpt-6-luna', dict(input='test')), 0)
        with self.assertRaises(ValueError):
            reserve('gpt-6-luna', dict(input='x'*1050000))
