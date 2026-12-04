"""无需凭据的公开检索：DuckDuckGo 即时回答与维基百科搜索。

只用于「免费搜索」页面和明确要求联网检索的场景；它不是全网检索：
DuckDuckGo 即时回答只覆盖摘要与相关条目，维基百科只覆盖百科条目。
需要全网结果时，仍应在模型设置里配置搜索服务。

实现约束（与平台出站规范一致）：只访问固定白名单域名、不跟随跨域跳转、
限制超时与响应体积、只接受 JSON，且不把查询词之外的任何内容发出去。
"""
import json
import re
import urllib.parse
import urllib.request
from html import unescape

from .webtools import normalize_web_url

MAX_QUERY = 200
MAX_RESULTS = 8
MAX_RESPONSE = 256 * 1024
TIMEOUT = 6
HOSTS = ('api.duckduckgo.com', 'zh.wikipedia.org')
USER_AGENT = 'LuojiaChat/1.0 (+https://github.com/herspacefly/LuoJiaKaiYuan)'
NOTE = '免费搜索使用 DuckDuckGo 即时回答与维基百科，只覆盖摘要和百科条目；需要全网结果请在模型设置里配置搜索服务。'


class KeylessError(Exception):
    """带错误码的检索失败，由路由层映射成 502/400。"""

    def __init__(self, code, status=502):
        super().__init__(code)
        self.code = code
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise KeylessError('SEARCH_UNAVAILABLE')


def query_value(value):
    if not isinstance(value, str):
        raise KeylessError('SEARCH_INVALID_QUERY', 400)
    text = ' '.join(value.split())
    if not 1 <= len(text) <= MAX_QUERY or '\x00' in text:
        raise KeylessError('SEARCH_INVALID_QUERY', 400)
    return text


def fetch_json(url):
    """取一个白名单域名上的 JSON；测试会替换这个函数。"""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in HOSTS:
        raise KeylessError('SEARCH_UNAVAILABLE')
    safe = normalize_web_url(url)
    request = urllib.request.Request(safe, headers={'Accept': 'application/json', 'User-Agent': USER_AGENT})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if urllib.parse.urlsplit(response.geturl()).hostname not in HOSTS:
                raise KeylessError('SEARCH_UNAVAILABLE')
            content_type = (response.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if content_type != 'application/json':
                raise KeylessError('SEARCH_INVALID_RESPONSE')
            payload = response.read(MAX_RESPONSE + 1)
    except KeylessError:
        raise
    except TimeoutError:
        raise KeylessError('SEARCH_TIMEOUT') from None
    except Exception:
        raise KeylessError('SEARCH_UNAVAILABLE') from None
    if len(payload) > MAX_RESPONSE:
        raise KeylessError('SEARCH_INVALID_RESPONSE')
    try:
        value = json.loads(payload.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        raise KeylessError('SEARCH_INVALID_RESPONSE') from None
    if not isinstance(value, dict):
        raise KeylessError('SEARCH_INVALID_RESPONSE')
    return value


def text_value(value, limit=400):
    if not isinstance(value, str):
        return ''
    text = re.sub(r'<[^>]{0,200}>', '', value)
    text = ' '.join(unescape(text).split())
    return text[:limit]


def url_value(value):
    if not isinstance(value, str) or not value.startswith('https://'):
        return None
    try:
        return normalize_web_url(value)
    except ValueError:
        return None


def duckduckgo(query, count):
    data = fetch_json('https://api.duckduckgo.com/?' + urllib.parse.urlencode(
        {'q': query, 'format': 'json', 'no_html': '1', 'skip_disambig': '1'}))
    results = []
    seen = set()

    def push(title, url, snippet):
        url = url_value(url)
        if not url or url in seen or len(results) >= count:
            return
        seen.add(url)
        results.append({'title': text_value(title, 120) or url, 'url': url,
                        'snippet': text_value(snippet), 'source': 'DuckDuckGo'})

    push(data.get('Heading'), data.get('AbstractURL'), data.get('AbstractText'))
    topics = data.get('RelatedTopics')
    stack = list(topics) if isinstance(topics, list) else []
    while stack and len(results) < count:
        topic = stack.pop(0)
        if not isinstance(topic, dict):
            continue
        if isinstance(topic.get('Topics'), list):
            stack[0:0] = [item for item in topic['Topics'] if isinstance(item, dict)]
            continue
        push(topic.get('Text'), topic.get('FirstURL'), topic.get('Text'))
    return results


def wikipedia(query, count):
    data = fetch_json('https://zh.wikipedia.org/w/api.php?' + urllib.parse.urlencode(
        {'action': 'query', 'list': 'search', 'format': 'json', 'srsearch': query,
         'srlimit': max(1, min(count, 10)), 'srprop': 'snippet', 'utf8': '1'}))
    pages = ((data.get('query') or {}).get('search') or []) if isinstance(data.get('query'), dict) else []
    results = []
    for page in pages:
        if not isinstance(page, dict) or len(results) >= count:
            continue
        pageid = page.get('pageid')
        title = text_value(page.get('title'), 120)
        if type(pageid) is not int or not title:
            continue
        results.append({'title': title, 'url': f'https://zh.wikipedia.org/?curid={pageid}',
                        'snippet': text_value(page.get('snippet')), 'source': '维基百科'})
    return results


def search(query, count=MAX_RESULTS):
    """合并两个免费来源，按 URL 去重后截断。"""
    text = query_value(query)
    limit = count if type(count) is int else MAX_RESULTS
    limit = max(1, min(limit, MAX_RESULTS))
    results = []
    seen = set()
    providers = []
    for name, function in (('duckduckgo', duckduckgo), ('wikipedia', wikipedia)):
        try:
            found = function(text, limit)
        except KeylessError as error:
            if error.code == 'SEARCH_INVALID_QUERY':
                raise
            found = []
        if found:
            providers.append(name)
        for item in found:
            if item['url'] in seen:
                continue
            seen.add(item['url'])
            results.append(item)
            if len(results) >= limit:
                break
        if len(results) >= limit:
            break
    return {'query': text, 'results': results[:limit], 'providers': providers, 'note': NOTE}
