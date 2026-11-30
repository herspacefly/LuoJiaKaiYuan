"""Search tools with confined credentials and bounded provider receipts."""
import json
import re
import unicodedata
from urllib.parse import unquote, urlencode, urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, UrllibTransport, validate_json_value

from .webtools import MAX_RESPONSE_BYTES, MAX_RESULTS, MAX_WEB_CONTENT, STATUS_ERRORS, WebTools, _text


def _object(value):
    if not isinstance(value, dict):
        raise BoundaryError('WEB_INVALID_RESPONSE', 502)
    return value


def _rows(value):
    if not isinstance(value, list):
        raise BoundaryError('WEB_INVALID_RESPONSE', 502)
    return [_object(row) for row in value]


def _join(value):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise BoundaryError('WEB_INVALID_RESPONSE', 502)
    return '\n\n'.join(value)


class _SearchBackend:
    can_fetch = False
    request_timeout = 8
    api_key_header = 'Authorization'
    extra_headers = {}

    def __init__(self, transport, url, model):
        self.transport = transport
        self.url = url
        self.model = model

    def _request(self, path, key, input_value, *, payload=None, params=None, fetch=False):
        if not isinstance(key, str) or not re.fullmatch(r'[!-~]{8,4096}', key):
            raise BoundaryError('WEB_KEY_REQUIRED', 409)
        if key in unquote(input_value) or key in input_value:
            raise BoundaryError('WEB_INVALID_URL' if fetch else 'WEB_INVALID_QUERY', 400)
        if self.model is not None and key in self.model:
            raise BoundaryError('WEB_INVALID_MODEL', 400)
        headers = {'Accept': 'application/json', 'User-Agent': 'luojia-chat/2', **self.extra_headers}
        headers[self.api_key_header] = 'Bearer ' + key if self.api_key_header == 'Authorization' else key
        endpoint = self.base + path
        method, body = 'GET', None
        if params is not None:
            endpoint += '?' + urlencode(params)
        if payload is not None:
            method, body = 'POST', json.dumps(payload, ensure_ascii=False).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        try:
            response = self.transport(method, endpoint, headers, body, self.request_timeout, MAX_RESPONSE_BYTES)
        except GiteaError as exc:
            code = {'UPSTREAM_TIMEOUT': 'WEB_TIMEOUT', 'RESPONSE_TOO_LARGE': 'WEB_INVALID_RESPONSE'}.get(
                exc.code, 'WEB_UNAVAILABLE')
            raise BoundaryError(code, 502) from None
        if response.status != 200:
            code = STATUS_ERRORS.get(response.status, 'WEB_UNAVAILABLE')
            if fetch:
                code = {403: 'WEB_FETCH_DENIED', 404: 'WEB_FETCH_UNAVAILABLE'}.get(response.status, code)
            raise BoundaryError(code, 502)
        types = (value for name, value in response.headers.items() if name.lower() == 'content-type')
        if next(types, '').split(';', 1)[0].strip().lower() != 'application/json' or len(response.body) > MAX_RESPONSE_BYTES:
            raise BoundaryError('WEB_INVALID_RESPONSE', 502)
        try:
            result = validate_json_value(json.loads(response.body.decode('utf-8')))
            encoded = json.dumps(result, ensure_ascii=False)
            if json.dumps(key, ensure_ascii=False)[1:-1] in encoded or key in unquote(encoded):
                raise ValueError()
        except (ValueError, RecursionError):
            raise BoundaryError('WEB_INVALID_RESPONSE', 502) from None
        return _object(result)

    def search(self, key, query):
        if (not isinstance(query, str) or not 1 <= len(query.strip()) <= 128
                or any(unicodedata.category(char).startswith('C') for char in query)):
            raise BoundaryError('WEB_INVALID_QUERY', 400)
        return self._search(key, query.strip())

    def fetch(self, key, url):
        if not self.can_fetch:
            raise BoundaryError('WEB_FETCH_UNAVAILABLE', 502)
        try:
            url = self.url(url)
        except ValueError:
            raise BoundaryError('WEB_INVALID_URL', 400) from None
        return self._fetch(key, url)

    def _search_result(self, rows, *, snippet='snippet', excerpt=None, content=''):
        sources = []
        visited = set()
        for row in rows:
            try:
                url = self.url(row.get('url'))
            except ValueError:
                continue
            if url in visited:
                continue
            title = _text(row.get('title') or '', 180) or urlsplit(url).hostname
            copied = _text(row.get(snippet) or '', 240)
            extended = _text(row.get(excerpt) or '', 800)
            sources.append({'title': title, 'url': url, 'snippet': copied or extended[:240], 'excerpt': extended})
            visited.add(url)
            if len(sources) == MAX_RESULTS:
                break
        summary = f'找到 {len(sources)} 条网页资料。' if sources else '此次搜索未找到可用网页资料。'
        result = {'type': 'web_search', 'status': 'succeeded', 'summary': summary, 'sources': sources}
        if sources and content:
            result['content'] = _text(content, MAX_WEB_CONTENT, preserve_lines=True)
        return result

    def _fetch_result(self, url, title, content):
        try:
            url = self.url(url)
        except ValueError:
            raise BoundaryError('WEB_FETCH_DENIED', 502) from None
        content = _text(content or '', MAX_WEB_CONTENT + 1, preserve_lines=True)
        if not content:
            raise BoundaryError('WEB_FETCH_UNAVAILABLE', 502)
        truncated = len(content) > MAX_WEB_CONTENT
        summary = f'已读取网页的前 {MAX_WEB_CONTENT} 个字符。' if truncated else '已读取网页内容。'
        return {'type': 'web_fetch', 'status': 'succeeded', 'summary': summary,
                'sources': [{'title': _text(title or '', 180) or urlsplit(url).hostname, 'url': url}],
                'content': content[:MAX_WEB_CONTENT], 'truncated': truncated}


class _OpenAI(_SearchBackend):
    base = 'https://api.openai.com/v1'
    default_model = 'gpt-5-mini'
    request_timeout = 15

    def _search(self, key, query):
        response = self._request('/responses', key, query, payload={
            'model': self.model, 'store': False, 'max_output_tokens': 1200, 'max_tool_calls': 1,
            'instructions': 'Use web search to find public sources for the query. Return a brief factual summary with citations.',
            'input': query, 'tools': [{'type': 'web_search', 'search_context_size': 'low'}],
            'tool_choice': {'type': 'web_search'}, 'include': ['web_search_call.action.sources'],
        })
        citations, sources, text = [], [], []
        searched = False
        for item in _rows(response.get('output')):
            if item.get('type') == 'web_search_call' and item.get('status') == 'completed':
                searched = True
                action = _object(item.get('action') or {})
                sources.extend(_rows(action.get('sources') or []))
            if item.get('type') == 'message':
                for part in _rows(item.get('content')):
                    if part.get('type') == 'output_text':
                        text.append(part.get('text', ''))
                        citations.extend(row for row in _rows(part.get('annotations') or [])
                                         if row.get('type') == 'url_citation')
        if not searched:
            raise BoundaryError('WEB_UNAVAILABLE', 502)
        return self._search_result(citations + sources, content=_join(text))


class _Anthropic(_SearchBackend):
    base = 'https://api.anthropic.com/v1'
    api_key_header = 'x-api-key'
    extra_headers = {'anthropic-version': '2023-06-01'}
    default_model = 'claude-haiku-5-5'
    request_timeout = 15

    def _search(self, key, query):
        response = self._request('/messages', key, query, payload={
            'model': self.model, 'max_tokens': 700,
            'system': 'Use web search to find public sources for the query. Return a brief factual summary with citations.',
            'messages': [{'role': 'user', 'content': query}],
            'tools': [{'type': 'web_search_20250305', 'name': 'web_search', 'max_uses': 1}],
        })
        calls = set()
        citations, sources, text = [], [], []
        searched = False
        for item in _rows(response.get('content')):
            if item.get('type') == 'server_tool_use' and item.get('name') == 'web_search':
                if not isinstance(item.get('id'), str) or not item['id']:
                    raise BoundaryError('WEB_INVALID_RESPONSE', 502)
                calls.add(item['id'])
            tool_id = item.get('tool_use_id')
            if item.get('type') == 'web_search_tool_result' and isinstance(tool_id, str) and tool_id in calls:
                result = item.get('content')
                if isinstance(result, dict):
                    code = 'WEB_RATE_LIMITED' if result.get('error_code') == 'too_many_requests' else 'WEB_UNAVAILABLE'
                    raise BoundaryError(code, 502)
                searched = True
                sources.extend(row for row in _rows(result) if row.get('type') == 'web_search_result')
            if item.get('type') == 'text':
                text.append(item.get('text', ''))
                citations.extend(row for row in _rows(item.get('citations') or [])
                                 if row.get('type') == 'web_search_result_location')
        if not searched:
            raise BoundaryError('WEB_UNAVAILABLE', 502)
        return self._search_result(citations + sources, snippet='cited_text', content=_join(text))


class _Brave(_SearchBackend):
    base = 'https://api.search.brave.com/res/v1'
    api_key_header = 'X-Subscription-Token'

    def _search(self, key, query):
        response = self._request('/web/search', key, query, params={
            'q': query, 'count': MAX_RESULTS, 'text_decorations': 'false', 'result_filter': 'web',
        })
        web = _object(response.get('web', {}))
        return self._search_result(_rows(web.get('results', [])), snippet='description')


class _Tavily(_SearchBackend):
    base = 'https://api.tavily.com'
    can_fetch = True

    def _search(self, key, query):
        response = self._request('/search', key, query, payload={
            'query': query, 'max_results': MAX_RESULTS, 'search_depth': 'basic',
            'include_answer': False, 'include_raw_content': False,
        })
        return self._search_result(_rows(response.get('results')), excerpt='content')

    def _fetch(self, key, url):
        response = self._request('/extract', key, url, payload={'urls': [url], 'extract_depth': 'basic'}, fetch=True)
        rows = _rows(response.get('results'))
        row = rows[0] if rows else {}
        return self._fetch_result(row.get('url', url), row.get('title'), row.get('raw_content'))


class _Exa(_SearchBackend):
    base = 'https://api.exa.ai'
    api_key_header = 'x-api-key'
    can_fetch = True

    def _search(self, key, query):
        response = self._request('/search', key, query, payload={
            'query': query, 'numResults': MAX_RESULTS, 'contents': {'highlights': True},
        })
        rows = _rows(response.get('results'))
        sources = [{**row, 'excerpt': _join(row.get('highlights') or [])} for row in rows]
        return self._search_result(sources, excerpt='excerpt')

    def _fetch(self, key, url):
        response = self._request('/contents', key, url, payload={'urls': [url], 'text': True}, fetch=True)
        rows = _rows(response.get('results'))
        row = rows[0] if rows else {}
        return self._fetch_result(row.get('url', url), row.get('title'), row.get('text'))


class _Firecrawl(_SearchBackend):
    base = 'https://api.firecrawl.dev/v2'
    can_fetch = True

    def _search(self, key, query):
        response = self._request('/search', key, query, payload={
            'query': query, 'limit': MAX_RESULTS, 'sources': [{'type': 'web'}], 'timeout': 7000,
        })
        if response.get('success') is not True:
            raise BoundaryError('WEB_UNAVAILABLE', 502)
        return self._search_result(_rows(_object(response.get('data')).get('web', [])), snippet='description')

    def _fetch(self, key, url):
        response = self._request('/scrape', key, url, payload={
            'url': url, 'formats': ['markdown'], 'onlyMainContent': True, 'timeout': 7000,
        }, fetch=True)
        if response.get('success') is not True:
            raise BoundaryError('WEB_FETCH_UNAVAILABLE', 502)
        row = _object(response.get('data'))
        meta = _object(row.get('metadata') or {})
        return self._fetch_result(meta.get('url') or meta.get('sourceURL') or url, meta.get('title'), row.get('markdown'))


class _Parallel(_SearchBackend):
    base = 'https://api.parallel.ai/v1'
    api_key_header = 'x-api-key'
    can_fetch = True

    def _search(self, key, query):
        response = self._request('/search', key, query, payload={
            'search_queries': [query], 'advanced_settings': {'max_results': MAX_RESULTS},
        })
        rows = _rows(response.get('results'))
        sources = [{**row, 'excerpt': _join(row.get('excerpts') or [])} for row in rows]
        return self._search_result(sources, excerpt='excerpt')

    def _fetch(self, key, url):
        response = self._request('/extract', key, url, payload={
            'urls': [url], 'advanced_settings': {'full_content': True},
        }, fetch=True)
        rows = _rows(response.get('results'))
        row = rows[0] if rows else {}
        return self._fetch_result(row.get('url', url), row.get('title'), row.get('full_content'))


class _Perplexity(_SearchBackend):
    base = 'https://api.perplexity.ai'

    def _search(self, key, query):
        response = self._request('/search', key, query, payload={
            'query': query, 'max_results': MAX_RESULTS, 'max_tokens_per_page': 200,
        })
        return self._search_result(_rows(response.get('results')))


class _DeepSeek(WebTools):
    can_fetch = True


ADAPTERS = {
    'openai': _OpenAI, 'anthropic': _Anthropic, 'brave': _Brave, 'tavily': _Tavily,
    'exa': _Exa, 'firecrawl': _Firecrawl, 'parallel': _Parallel, 'perplexity': _Perplexity,
}
SEARCH_PROVIDERS = ('deepseek', *ADAPTERS)
SEARCH_DEFAULT_MODELS = {'openai': _OpenAI.default_model, 'anthropic': _Anthropic.default_model}


class SearchHub:
    def __init__(self, transport=None, *, blocked_hosts=()):
        transport = transport if transport is not None else UrllibTransport()
        self.deepseek = _DeepSeek(transport, blocked_hosts=blocked_hosts)
        self.transport = transport

    def backend(self, provider, model=None):
        if provider == 'deepseek':
            return self.deepseek
        if not isinstance(provider, str) or provider not in ADAPTERS:
            raise BoundaryError('WEB_PROVIDER_UNSUPPORTED', 422)
        default_model = SEARCH_DEFAULT_MODELS.get(provider)
        if not default_model:
            model = None
        elif model is not None:
            if not isinstance(model, str) or not re.fullmatch(r'[a-zA-Z0-9._:-]{1,160}', model):
                raise BoundaryError('WEB_INVALID_MODEL', 422)
        return ADAPTERS[provider](self.transport, self.deepseek.url, model or default_model)
