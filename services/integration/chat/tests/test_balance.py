"""Protocol fixtures for fixed provider balance checks."""
import json
import unittest
from unittest.mock import Mock

from c03.app import BoundaryError
from chat.balance import MAX_RESPONSE_BYTES, ProviderBalance
from luojia_gitea.client import GiteaError, Response

KEY = 'fixture-provider-balance-key'


def reply(payload, status=200):
    return Response(status, {'content-type': 'application/json; charset=utf-8'}, json.dumps(payload).encode())


class ProviderBalanceTests(unittest.TestCase):
    def test_deepseek_returns_account_funds_by_currency(self):
        transport = Mock(return_value=reply({'is_available': True, 'balance_infos': [
            {'currency': 'CNY', 'total_balance': '110.00', 'granted_balance': '10.00', 'topped_up_balance': '100.00'},
            {'currency': 'USD', 'total_balance': '1.25', 'granted_balance': '0', 'topped_up_balance': '1.25'},
        ]}))
        result = ProviderBalance(transport).query('deepseek', KEY)
        method, endpoint, headers, body, timeout, limit = transport.call_args.args
        self.assertEqual((method, endpoint, body, timeout, limit),
                         ('GET', 'https://api.deepseek.com/user/balance', None, 8, MAX_RESPONSE_BYTES))
        self.assertEqual(headers['Authorization'], 'Bearer ' + KEY)
        self.assertEqual(result, {'provider': 'deepseek', 'rows': [
            {'label': '账户可用余额', 'value': '110.00', 'unit': 'CNY'},
            {'label': '未过期赠送余额', 'value': '10.00', 'unit': 'CNY'},
            {'label': '充值余额', 'value': '100.00', 'unit': 'CNY'},
            {'label': '账户可用余额', 'value': '1.25', 'unit': 'USD'},
            {'label': '未过期赠送余额', 'value': '0', 'unit': 'USD'},
            {'label': '充值余额', 'value': '1.25', 'unit': 'USD'},
        ]})

    def test_openrouter_returns_scoped_usd_usage_and_omits_private_metadata(self):
        body = b'{"data":{"usage": 25.51234567890123456789, "usage_daily": 0, "usage_weekly": 2.5,'
        body += b' "usage_monthly": 5, "limit": 100, "limit_remaining": 74.5,'
        body += b' "label":"' + KEY.encode() + b'", "creator_user_id":"private"}}'
        transport = Mock(return_value=Response(200, {'Content-Type': 'application/json'}, body))
        result = ProviderBalance(transport).query('openrouter', KEY)
        method, endpoint, headers, body, *_ = transport.call_args.args
        self.assertEqual((method, endpoint, body), ('GET', 'https://openrouter.ai/api/v1/key', None))
        self.assertEqual(headers['Authorization'], 'Bearer ' + KEY)
        self.assertEqual(result, {'provider': 'openrouter', 'rows': [
            {'label': '密钥累计用量', 'value': '25.51234567890123456789', 'unit': 'USD'},
            {'label': '密钥今日用量', 'value': '0', 'unit': 'USD'},
            {'label': '密钥本周用量', 'value': '2.5', 'unit': 'USD'},
            {'label': '密钥本月用量', 'value': '5', 'unit': 'USD'},
            {'label': '密钥用量上限', 'value': '100', 'unit': 'USD'},
            {'label': '密钥剩余额度', 'value': '74.5', 'unit': 'USD'},
        ]})
        self.assertNotIn(KEY, str(result))
        self.assertNotIn('private', str(result))
        transport.return_value = reply({'data': {'usage': 0, 'limit': None, 'limit_remaining': None}})
        self.assertEqual(ProviderBalance(transport).query('openrouter', KEY)['rows'],
                         [{'label': '密钥累计用量', 'value': '0', 'unit': 'USD'}])

    def test_balance_errors_reveal_no_upstream_detail_and_never_follow_redirects(self):
        transport = Mock()
        balance = ProviderBalance(transport)
        with self.assertRaisesRegex(BoundaryError, '^BALANCE_UNAVAILABLE$'):
            balance.query('https://attacker.example/balance', KEY)
        with self.assertRaisesRegex(BoundaryError, '^BALANCE_KEY_REJECTED$'):
            balance.query('deepseek', 'broken\r\ncredential')
        transport.assert_not_called()
        for status, code in ((302, 'BALANCE_UNAVAILABLE'), (401, 'BALANCE_KEY_REJECTED'),
                             (403, 'BALANCE_KEY_REJECTED'), (429, 'BALANCE_RATE_LIMITED'),
                             (503, 'BALANCE_UNAVAILABLE')):
            with self.subTest(status=status):
                transport.reset_mock()
                transport.return_value = reply({'error': KEY}, status)
                with self.assertRaisesRegex(BoundaryError, f'^{code}$'):
                    balance.query('openrouter', KEY)
                transport.assert_called_once()
        transport.side_effect = GiteaError('UPSTREAM_TIMEOUT')
        with self.assertRaisesRegex(BoundaryError, '^BALANCE_UNAVAILABLE$'):
            balance.query('openrouter', KEY)

    def test_malformed_or_unbounded_rows_fail_closed(self):
        malformed = (
            Response(200, {'content-type': 'text/html'}, b'{}'),
            Response(200, {'content-type': 'application/json'}, b' ' * (MAX_RESPONSE_BYTES + 1)),
            Response(200, {'content-type': 'application/json'}, b'{"data":{"usage":1e10000000}}'),
            Response(200, {'content-type': 'application/json'}, b'{"data":{"usage":1e-10000000}}'),
            reply({'data': {'usage': True}}),
            reply({'data': {'usage': '<script>'}}),
            reply({'data': {'empty': 'no recognized quota fields'}}),
        )
        for upstream in malformed:
            with self.subTest(upstream=upstream), self.assertRaisesRegex(BoundaryError, '^BALANCE_UNAVAILABLE$'):
                ProviderBalance(Mock(return_value=upstream)).query('openrouter', KEY)
        upstream = reply({'balance_infos': [{'currency': 'invalid', 'total_balance': '20'}]})
        with self.assertRaisesRegex(BoundaryError, '^BALANCE_UNAVAILABLE$'):
            ProviderBalance(Mock(return_value=upstream)).query('deepseek', KEY)
