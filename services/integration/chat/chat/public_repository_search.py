"""Public GitHub repository discovery using its repository and README index."""
import json
import re
import unicodedata
from urllib.parse import urlencode

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, UrllibTransport, _unique_object, validate_json_value

from .webtools import _text

SEARCH_URL = 'https://api.github.com/search/repositories'
RESPONSE_LIMIT = 128 * 1024
MAX_RESULTS = 10
GLOBAL_STAR_FLOOR = 100_000
LOCATION = {'metadata': 'in:name,description,topics', 'readme': 'in:readme'}
REPOSITORY_NAME = re.compile(r'[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}')
REQUEST_HEADERS = {'Accept': 'application/vnd.github+json', 'User-Agent': 'luojia-chat/2',
                   'X-GitHub-Api-Version': '2026-03-10'}


def _keywords(value, limit):
    if (not isinstance(value, str) or len(value) > limit
            or any(char in ':"\\' or unicodedata.category(char).startswith('C') for char in value)
            or re.search(r'(?:^|\s)(?:AND|OR|NOT)(?:\s|$)', value)):
        raise BoundaryError('PUBLIC_REPOSITORY_SEARCH_INVALID_QUERY', 422)
    return ' '.join(value.split())


def _invalid_response():
    return BoundaryError('PUBLIC_REPOSITORY_SEARCH_INVALID_RESPONSE', 502)


def _candidate(row):
    if not isinstance(row, dict):
        raise _invalid_response()
    if row.get('private') is not False or row.get('visibility', 'public') != 'public':
        return None
    name = row.get('full_name')
    if (not isinstance(name, str) or not REPOSITORY_NAME.fullmatch(name)
            or name.split('/', 1)[1] in ('.', '..')):
        raise _invalid_response()
    stars = row.get('stargazers_count')
    if type(stars) is not int or stars < 0:
        raise _invalid_response()
    result = {'full_name': name, 'url': f'https://github.com/{name}', 'stars': stars}
    for field, limit in (('description', 300), ('default_branch', 120), ('language', 40), ('updated_at', 40)):
        value = row.get(field)
        if value is not None and not isinstance(value, str):
            raise _invalid_response()
        result[field] = _text(value or '', limit)
    return result


class PublicRepositorySearch:
    request_timeout = 8

    def __init__(self, transport=None):
        self.transport = transport if transport is not None else UrllibTransport()

    def search(self, query, *, match='metadata', sort='relevance', minimum_stars=0, limit=5, language=None):
        """Search public metadata or indexed README content without a credential."""
        query = _keywords(query, 160)
        language = _keywords(language, 40) if language is not None else ''
        if (not isinstance(match, str) or match not in LOCATION or sort not in ('relevance', 'stars')
                or type(minimum_stars) is not int or not 0 <= minimum_stars <= 1_000_000_000
                or type(limit) is not int or not 1 <= limit <= MAX_RESULTS
                or (not query and (match == 'readme' or not (sort == 'stars' or minimum_stars or language)))):
            raise BoundaryError('PUBLIC_REPOSITORY_SEARCH_INVALID_QUERY', 422)
        if not query and not language and sort == 'stars':
            # GitHub can time out before reaching high-star repositories in an unconstrained ranking.
            minimum_stars = max(minimum_stars, GLOBAL_STAR_FLOOR)
        terms = [query, LOCATION[match]] if query else []
        terms.extend(('is:public', f'stars:>={minimum_stars}'))
        if language:
            terms.append(f'language:"{language}"')
        params = {'q': ' '.join(terms), 'per_page': limit}
        if sort == 'stars':
            params.update(sort='stars', order='desc')
        value = self._request(params)
        rows = value.get('items')
        total, incomplete = value.get('total_count'), value.get('incomplete_results')
        if (not isinstance(rows, list) or len(rows) > limit or type(total) is not int or total < 0
                or type(incomplete) is not bool):
            raise _invalid_response()
        repositories = {}
        for row in rows:
            repo = _candidate(row)
            if repo is not None and repo['stars'] >= minimum_stars:
                repositories.setdefault(repo['full_name'].casefold(), repo)
        results = list(repositories.values())
        if sort == 'stars':
            results.sort(key=lambda repo: repo['stars'], reverse=True)
        summary = f'找到 {len(results)} 个 GitHub 公开仓库。' if results else '未找到符合条件的 GitHub 公开仓库。'
        if incomplete:
            summary += ' GitHub 返回了部分结果。'
        return {
            'type': 'search_public_repositories', 'status': 'succeeded', 'summary': summary,
            'query': query, 'match': match, 'sort': sort, 'minimum_stars': minimum_stars,
            'total_count': total, 'incomplete_results': incomplete,
            'repositories': results,
            'sources': [{'title': repo['full_name'], 'url': repo['url'],
                         'snippet': f"{repo['stars']:,} Stars · {repo['description']}".rstrip(' ·')}
                        for repo in results],
        }

    def _request(self, params):
        try:
            response = self.transport('GET', SEARCH_URL + '?' + urlencode(params), REQUEST_HEADERS, None,
                                      self.request_timeout, RESPONSE_LIMIT)
        except GiteaError as exc:
            code = {'UPSTREAM_TIMEOUT': 'PUBLIC_REPOSITORY_SEARCH_TIMEOUT',
                    'RESPONSE_TOO_LARGE': 'PUBLIC_REPOSITORY_SEARCH_INVALID_RESPONSE'}.get(
                        exc.code, 'PUBLIC_REPOSITORY_SEARCH_UNAVAILABLE')
            raise BoundaryError(code, 502) from None
        headers = {key.lower(): val for key, val in response.headers.items()}
        if (response.status == 429 or (response.status == 403
                and (headers.get('x-ratelimit-remaining') == '0' or 'retry-after' in headers))):
            raise BoundaryError('PUBLIC_REPOSITORY_SEARCH_RATE_LIMITED', 429)
        if response.status == 422:
            raise BoundaryError('PUBLIC_REPOSITORY_SEARCH_INVALID_QUERY', 422)
        if response.status != 200:
            raise BoundaryError('PUBLIC_REPOSITORY_SEARCH_UNAVAILABLE', 502)
        media_type = headers.get('content-type', '').split(';', 1)[0].strip().lower()
        if media_type != 'application/json' or len(response.body) > RESPONSE_LIMIT:
            raise _invalid_response()
        try:
            value = validate_json_value(json.loads(response.body.decode('utf-8'), object_pairs_hook=_unique_object))
        except (ValueError, RecursionError):
            raise _invalid_response() from None
        if not isinstance(value, dict):
            raise _invalid_response()
        return value
