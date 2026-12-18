import unittest
from decimal import Decimal
from strix_recon.pricing import cost, envelope


class Pricing(unittest.TestCase):
    def test_cache_and_reasoning_subset(self):
        usage = dict(input_tokens=100, output_tokens=20,
                     input_tokens_details=dict(cached_tokens=30),
                     output_tokens_details=dict(reasoning_tokens=15))
        self.assertEqual(cost(usage, input_rate=1, cached_rate='.1', output_rate=5),
                         Decimal('0.000173'))
        self.assertIsNone(cost({}, input_rate=1, cached_rate=0, output_rate=5))

    def test_uncached_envelope(self):
        self.assertEqual(envelope(max_input_tokens=1056768, max_output_tokens=4096,
                                  requests=20, input_rate=2, output_rate='7.5'),
                         Decimal('42.88512'))

    def test_live_reservation_includes_output_and_framing_without_cache(self):
        import json
        from strix_recon.live import reservation
        payload = dict(instructions='test', input=[], tools=[])
        expected = (Decimal(len(json.dumps(payload).encode())+16384)*Decimal('.75')
                    + Decimal(4096)*Decimal('4.5'))/1000000
        self.assertEqual(reservation(payload), expected)
