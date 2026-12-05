"""Pricing configuration errors must not break cost and settings endpoints."""
from decimal import Decimal
import os
import unittest
from unittest.mock import patch

from chat import pricing


class ExchangeRateTests(unittest.TestCase):
    def test_invalid_and_nonfinite_rates_use_the_default(self):
        for value in ('NaN', 'sNaN', 'Infinity', '-Infinity', '', 'not-a-number', '3.9', '12.1'):
            with self.subTest(value=value), patch.dict(os.environ, CHAT_USD_CNY=value):
                self.assertEqual(pricing.exchange_rate(), pricing.USD_CNY_DEFAULT)
                self.assertEqual(pricing.public_prices()['exchange_rate'], '7.2')
                estimate = pricing.estimate({'model': 'deepseek-chat', 'input_tokens': 1000000,
                                             'output_tokens': 1000000})
                self.assertEqual(estimate['total_cny'], Decimal('5.4000'))

    def test_valid_boundary_and_whitespace_rates_are_kept(self):
        for value, expected in (('4', '4'), ('12', '12'), (' 7.3 ', '7.3')):
            with self.subTest(value=value), patch.dict(os.environ, CHAT_USD_CNY=value):
                self.assertEqual(pricing.exchange_rate(), Decimal(expected))

    def test_absent_rate_uses_the_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(pricing.exchange_rate(), pricing.USD_CNY_DEFAULT)


if __name__ == '__main__':
    unittest.main()
