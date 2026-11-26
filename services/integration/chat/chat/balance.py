"""Read fixed vendor balance endpoints with the user's existing API key."""
from decimal import Decimal, InvalidOperation
import json
import re

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, UrllibTransport


ENDPOINTS = {
    'deepseek': 'https://api.deepseek.com/user/balance',
    'openrouter': 'https://openrouter.ai/api/v1/key',
}
MAX_RESPONSE_BYTES = 32 * 1024
DEEPSEEK_FIELDS = (
    ('total_balance', '账户可用余额'),
    ('granted_balance', '未过期赠送余额'),
    ('topped_up_balance', '充值余额'),
)
OPENROUTER_FIELDS = (
    ('usage', '密钥累计用量'),
    ('usage_daily', '密钥今日用量'),
    ('usage_weekly', '密钥本周用量'),
    ('usage_monthly', '密钥本月用量'),
    ('limit', '密钥用量上限'),
    ('limit_remaining', '密钥剩余额度'),
)


def _value(value):
    if isinstance(value, str):
        if not re.fullmatch(r'-?[0-9]{1,13}(?:\.[0-9]{1,24})?', value):
            raise ValueError()
    elif type(value) not in (int, Decimal):
        raise ValueError()
    number = Decimal(value)
    if (not number.is_finite() or number.copy_abs() > 10**12
            or number.as_tuple().exponent < -24):
        raise ValueError()
    return format(number, 'f')


def _deepseek_rows(payload):
    info = payload.get('balance_infos')
    if not isinstance(info, list) or not 1 <= len(info) <= 2:
        raise ValueError()
    rows, currencies = [], set()
    for item in info:
        if not isinstance(item, dict):
            raise ValueError()
        unit = item.get('currency')
        if unit not in ('CNY', 'USD') or unit in currencies:
            raise ValueError()
        currencies.add(unit)
        rows.extend({'label': label, 'value': _value(item.get(field)), 'unit': unit}
                    for field, label in DEEPSEEK_FIELDS)
    return rows


def _openrouter_rows(payload):
    data = payload.get('data')
    if not isinstance(data, dict):
        raise ValueError()
    return [{'label': label, 'value': _value(data[field]), 'unit': 'USD'}
            for field, label in OPENROUTER_FIELDS if data.get(field) is not None]


class ProviderBalance:
    def __init__(self, transport=None):
        self.transport = transport if transport is not None else UrllibTransport()

    def query(self, provider, key):
        if not isinstance(provider, str) or provider not in ENDPOINTS:
            raise BoundaryError('BALANCE_UNAVAILABLE', 422)
        if not isinstance(key, str) or not re.fullmatch(r'[!-~]{8,4096}', key):
            raise BoundaryError('BALANCE_KEY_REJECTED', 409)
        try:
            response = self.transport('GET', ENDPOINTS[provider], {
                'Accept': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'luojia-chat/2',
            }, None, 8, MAX_RESPONSE_BYTES)
        except GiteaError:
            raise BoundaryError('BALANCE_UNAVAILABLE', 502) from None
        if response.status != 200:
            code = {401: 'BALANCE_KEY_REJECTED', 403: 'BALANCE_KEY_REJECTED',
                    429: 'BALANCE_RATE_LIMITED'}.get(response.status, 'BALANCE_UNAVAILABLE')
            raise BoundaryError(code, 502)
        content_types = (value for name, value in response.headers.items() if name.lower() == 'content-type')
        media_type = next(content_types, '').split(';', 1)[0].strip().lower()
        if media_type != 'application/json' or len(response.body) > MAX_RESPONSE_BYTES:
            raise BoundaryError('BALANCE_UNAVAILABLE', 502)
        try:
            payload = json.loads(response.body.decode('utf-8'), parse_float=Decimal)
            if not isinstance(payload, dict):
                raise ValueError()
            rows = _deepseek_rows(payload) if provider == 'deepseek' else _openrouter_rows(payload)
            if not rows or any(key in row['value'] for row in rows):
                raise ValueError()
        except (ValueError, InvalidOperation, RecursionError):
            raise BoundaryError('BALANCE_UNAVAILABLE', 502) from None
        return {'provider': provider, 'rows': rows}
