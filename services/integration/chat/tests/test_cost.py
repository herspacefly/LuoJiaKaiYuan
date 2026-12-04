"""费用估算：单价匹配、金额换算，以及 /cost 路由的窗口白名单与账号隔离。"""
from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from flask import g

from chat import pricing
from chat.app import API, create_app

ORIGIN = 'https://platform.example'
USER = 21
CSRF = 'fixture-csrf'


class PricingTests(TestCase):
    def test_deepseek_prefix_matches_most_specific_entry(self):
        self.assertEqual(pricing.price_for('deepseek-v4-flash'), (Decimal('0.15'), Decimal('0.60')))
        self.assertEqual(pricing.price_for('deepseek-v4-pro'), (Decimal('0.66'), Decimal('1.98')))
        self.assertIsNone(pricing.price_for('some-unlisted-model'))
        self.assertIsNone(pricing.price_for(None))

    def test_estimate_converts_tokens_to_cny(self):
        result = pricing.estimate({'model': 'deepseek-v4-flash', 'input_tokens': 1_000_000,
                                   'output_tokens': 1_000_000}, Decimal('7.2'))
        self.assertEqual(result['input_usd'], Decimal('0.1500'))
        self.assertEqual(result['output_usd'], Decimal('0.6000'))
        self.assertEqual(result['total_usd'], Decimal('0.7500'))
        self.assertEqual(result['total_cny'], Decimal('5.4000'))

    def test_unreported_or_invalid_tokens_are_not_priced(self):
        self.assertIsNone(pricing.estimate({'model': 'deepseek-v4-flash', 'input_tokens': None,
                                           'output_tokens': 10}))
        self.assertIsNone(pricing.estimate(None))

    def test_public_prices_publish_cny_columns(self):
        table = pricing.public_prices()
        self.assertEqual(table['currency'], 'CNY')
        self.assertTrue(table['models'])
        first = table['models'][0]
        self.assertTrue({'prefix', 'input_cny', 'output_cny'} <= set(first))


class CostRouteTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.enterContext(patch('chat.app.identity', side_effect=self.identity))
        self.enterContext(patch('c03.app.identity', side_effect=self.identity))
        self.client = create_app({
            'TESTING': True, 'CHAT_PUBLIC_ORIGIN': ORIGIN, 'CHAT_GITEA_ORIGIN': ORIGIN,
            'CHAT_SECRET_KEY': 'test-session-signing-credential-only',
            'CHAT_DATABASE_URL': 'postgresql+psycopg://integration:fixture@127.0.0.1/integration',
            'CHAT_TOKEN_KEY': Fernet.generate_key(), 'CHAT_MODEL_KEY': Fernet.generate_key(),
            'CHAT_CLIENT_ID': 'fixture-client', 'CHAT_CLIENT_SECRET': 'fixture-client-secret',
            'CHAT_SESSION_DIR': sessions,
        }).test_client()
        with self.client.session_transaction(base_url=ORIGIN) as session:
            session['csrf'] = CSRF

    def identity(self):
        g.c03_user = {'login': 'student'}
        return USER, Mock()

    def test_cost_sums_priced_rows_and_reports_unpriced_models(self):
        self.store.usage_window.return_value = [
            {'provider': 'deepseek', 'model': 'deepseek-v4-flash', 'calls': 3, 'reported_calls': 3,
             'input_tokens': 1_000_000, 'output_tokens': 1_000_000},
            {'provider': 'custom', 'model': 'mystery-model', 'calls': 2, 'reported_calls': 2,
             'input_tokens': 500, 'output_tokens': 500},
        ]
        response = self.client.get(API + '/cost?days=7', base_url=ORIGIN)
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body['period'], '7')
        self.assertEqual(body['calls'], 5)
        self.assertEqual(body['priced_calls'], 3)
        self.assertEqual(body['unpriced_models'], ['mystery-model'])
        self.assertEqual(body['rows'][0]['priced'], True)
        self.assertEqual(body['rows'][1]['priced'], False)
        self.store.usage_window.assert_called_once_with(USER, 7)

    def test_cost_rejects_unknown_window_before_querying(self):
        response = self.client.get(API + '/cost?days=365', base_url=ORIGIN)
        self.assertEqual(response.status_code, 400)
        self.store.usage_window.assert_not_called()

    def test_cost_keeps_accounts_separate(self):
        self.store.usage_window.return_value = []
        response = self.client.get(API + '/cost', base_url=ORIGIN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['total_cny'], '0.0000')
        self.store.usage_window.assert_called_once_with(USER, None)
