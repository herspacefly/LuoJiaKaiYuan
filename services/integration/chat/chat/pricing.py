"""按模型单价把回传的 token 换算成估算费用。

这里给出的金额只是估算，不是平台账单：

- 默认单价沿用 DeepSeek 官方定价页与 dsh-cost-meter 维护的价目快照
  （MIT 许可，2026-11-05，USD / 1M tokens），按 ``CHAT_USD_CNY``
  （默认 7.2）折算成人民币。
- 单价按模型 ID 前缀匹配，先长后短；没有匹配到的模型返回 ``None``，
  不按 0 元计费。
- 部署时可用 ``CHAT_PRICE_TABLE`` 指向一份 JSON 覆盖默认表，
  结构为 ``[["模型前缀", "输入单价 USD", "输出单价 USD"], ...]``。
- 输入 token 按“未命中缓存”单价计算。峰谷计价、缓存命中折扣、
  长上下文加价等差异不在估算范围内，实际费用以供应商账单为准。
"""
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

USD_CNY_DEFAULT = Decimal('7.2')
RATE_RANGE = (Decimal('4'), Decimal('12'))
MAX_TOKENS = 10_000_000
MONEY = Decimal('0.0001')

# 模型 ID 前缀 -> (输入未命中单价, 输出单价)，单位 USD / 1M tokens。
DEFAULT_PRICES = (
    ('deepseek-v4-pro', '0.66', '1.98'),
    ('deepseek-reasoner', '0.66', '1.98'),
    ('deepseek-v4-flash', '0.15', '0.60'),
    ('deepseek-chat', '0.15', '0.60'),
    ('deepseek', '0.15', '0.60'),
    ('claude-fable', '10', '50'),
    ('claude-opus', '5', '25'),
    ('claude-sonnet', '3', '15'),
    ('claude-haiku', '1', '5'),
    ('gpt-6', '10', '50'),
    ('gpt-5.6-sol', '4', '20'),
    ('gpt-5.6-terra', '2', '12'),
    ('gpt-5.6-luna', '0.2', '1.2'),
    ('gpt-5', '1.25', '10'),
    ('gpt-4o', '2.5', '10'),
    ('gemini-3.7-flash', '0.75', '3.75'),
    ('gemini-3.6-flash', '0.75', '3.75'),
    ('gemini-3.5-flash', '1.5', '9'),
    ('gemini', '0.75', '3.75'),
    ('kimi-k3', '3', '15'),
    ('kimi-k2.6', '0.95', '4'),
    ('kimi-k2.5', '0.6', '3'),
    ('kimi', '0.95', '4'),
    ('minimax-m3', '0.3', '1.2'),
    ('minimax', '0.3', '1.2'),
    ('glm-5', '0.6', '2.2'),
    ('qwen', '0.4', '1.2'),
)
NOTE = ('金额按模型单价估算：输入按未命中缓存计价，未计算峰谷价、缓存折扣与长上下文加价，'
        '实际费用以供应商账单为准。')
ORIGIN = 'dsh-cost-meter 价目快照（MIT，2026-11-05）与 DeepSeek 官方定价页'

_table_cache = {}


def _decimal(value):
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError('price')
    text = str(value).strip()
    if not re.fullmatch(r'\d{1,6}(?:\.\d{1,6})?', text):
        raise ValueError('price')
    return Decimal(text)


def exchange_rate():
    import os
    raw = os.environ.get('CHAT_USD_CNY')
    if raw is None:
        return USD_CNY_DEFAULT
    try:
        rate = Decimal(raw.strip())
    except Exception:
        return USD_CNY_DEFAULT
    return rate if rate.is_finite() and RATE_RANGE[0] <= rate <= RATE_RANGE[1] else USD_CNY_DEFAULT


def price_table():
    """返回 ((前缀, 输入单价, 输出单价), ...)，按前缀长度降序。"""
    import os
    path = os.environ.get('CHAT_PRICE_TABLE')
    key = path or ''
    cached = _table_cache.get(key)
    if cached is not None:
        return cached
    rows = []
    source = None
    if path:
        try:
            candidate = Path(path)
            if candidate.is_file() and candidate.stat().st_size <= 256 * 1024:
                loaded = json.loads(candidate.read_text(encoding='utf-8'))
                for item in loaded:
                    if (isinstance(item, (list, tuple)) and len(item) == 3
                            and isinstance(item[0], str) and 1 <= len(item[0].encode()) <= 64):
                        rows.append((item[0].casefold(), _decimal(item[1]), _decimal(item[2])))
                source = str(candidate)
        except (OSError, ValueError, TypeError):
            rows = []
    if not rows:
        rows = [(prefix, Decimal(input_price), Decimal(output_price)) for prefix, input_price, output_price in DEFAULT_PRICES]
    rows.sort(key=lambda row: len(row[0]), reverse=True)
    table = (tuple(rows), source)
    _table_cache[key] = table
    return table


def price_for(model):
    """按模型 ID 前缀返回 (输入, 输出) 单价；未收录返回 None。"""
    if not isinstance(model, str) or not model.strip():
        return None
    name = model.strip().casefold()
    rows, _ = price_table()
    for prefix, input_price, output_price in rows:
        if name.startswith(prefix):
            return input_price, output_price
    return None


def usage_tokens(usage):
    if not isinstance(usage, dict):
        return None
    values = []
    for key in ('input_tokens', 'output_tokens'):
        value = usage.get(key)
        if type(value) is not int or not 0 <= value <= MAX_TOKENS:
            return None
        values.append(value)
    return values[0], values[1]


def estimate(usage, rate=None):
    """把 {'input_tokens', 'output_tokens', 'model'} 换算成估算金额。"""
    if not isinstance(usage, dict):
        return None
    tokens = usage_tokens(usage)
    prices = price_for(usage.get('model'))
    if tokens is None or prices is None:
        return None
    rate = rate or exchange_rate()
    input_tokens, output_tokens = tokens
    input_usd = (Decimal(input_tokens) * prices[0] / Decimal(1_000_000)).quantize(MONEY, ROUND_HALF_UP)
    output_usd = (Decimal(output_tokens) * prices[1] / Decimal(1_000_000)).quantize(MONEY, ROUND_HALF_UP)
    total_usd = (input_usd + output_usd).quantize(MONEY, ROUND_HALF_UP)
    return {'input_usd': input_usd, 'output_usd': output_usd, 'total_usd': total_usd,
            'total_cny': (total_usd * rate).quantize(MONEY, ROUND_HALF_UP)}


def public_prices():
    """给前端的单价表；前端用它给单轮回执即时估价。"""
    rate = exchange_rate()
    rows, source = price_table()
    return {'currency': 'CNY', 'exchange_rate': str(rate),
            'source': source or ORIGIN, 'note': NOTE,
            'models': [{'prefix': prefix,
                        'input_usd': str(input_price), 'output_usd': str(output_price),
                        'input_cny': str((input_price * rate).quantize(MONEY, ROUND_HALF_UP)),
                        'output_cny': str((output_price * rate).quantize(MONEY, ROUND_HALF_UP))}
                       for prefix, input_price, output_price in rows]}
