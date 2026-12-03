"""Account configuration, with credentials scoped to one upstream destination."""
import re

from c03.app import BoundaryError

from .endpoint import normalize_endpoint, valid_model_options
from .search import SEARCH_DEFAULT_MODELS

KEY = re.compile(r'[!-~]{8,4096}')
SEARCH_BACKENDS = (
    ('openai', 'OpenAI Web Search', SEARCH_DEFAULT_MODELS['openai'], 'https://platform.openai.com/api-keys', ('openai', 'openai-chat')),
    ('anthropic', 'Anthropic Web Search', SEARCH_DEFAULT_MODELS['anthropic'], 'https://console.anthropic.com/settings/keys', ('anthropic',)),
    ('deepseek', 'DeepSeek Search', None, 'https://platform.deepseek.com/api_keys', ('deepseek',)),
    ('brave', 'Brave Search', None, 'https://search.brave.com/api', ()),
    ('tavily', 'Tavily', None, 'https://app.tavily.com', ()),
    ('exa', 'Exa', None, 'https://dashboard.exa.ai', ()),
    ('firecrawl', 'Firecrawl', None, 'https://www.firecrawl.dev/app', ()),
    ('parallel', 'Parallel', None, 'https://platform.parallel.ai', ()),
    ('perplexity', 'Perplexity Search', None, 'https://www.perplexity.ai/settings/api', ()),
)
SEARCH_IDS = frozenset(row[0] for row in SEARCH_BACKENDS)
NUMBER_OPTIONS = {
    'chat_completions': {'temperature': (0, 2), 'top_p': (0, 1), 'frequency_penalty': (-2, 2),
                         'presence_penalty': (-2, 2), 'seed': (-2**31, 2**31 - 1)},
    'responses': {'temperature': (0, 2), 'top_p': (0, 1)},
    'messages': {'temperature': (0, 1), 'top_p': (0, 1), 'top_k': (1, 500)},
    'gemini': {'temperature': (0, 2), 'topP': (0, 1), 'topK': (1, 500)},
}
INTEGER_OPTIONS = {'seed', 'top_k', 'topK'}
STOP_OPTIONS = {'chat_completions': 'stop', 'messages': 'stop_sequences', 'gemini': 'stopSequences'}
CONTEXT_TOKEN_RANGE = (256, 20_000_000)


def public_search_backends():
    return [{'id': 'auto', 'label': '按模型自动选择', 'requires_key': False},
            *({'id': name, 'label': label, 'requires_key': True, 'model': model,
               'key_url': key_url, 'can_reuse': reuse} for name, label, model, key_url, reuse in SEARCH_BACKENDS)]


def invalid():
    return BoundaryError('INVALID_REQUEST', 400)


def model_destination(providers, payload, blocked_hosts):
    provider = payload['provider']
    if not isinstance(provider, str) or (provider != 'custom' and provider not in providers):
        raise invalid()
    spec = providers.get(provider, {})
    editable = provider == 'custom' or spec.get('needs_endpoint')
    catalog_protocol = spec.get('protocol', 'chat_completions')
    catalog_auth = spec.get('auth', 'default')
    protocol = payload.get('protocol', catalog_protocol)
    auth = payload.get('auth', catalog_auth)
    if (not isinstance(protocol, str) or not isinstance(auth, str) or not valid_model_options(protocol, auth)
            or not editable and (protocol != catalog_protocol or auth != catalog_auth)):
        raise invalid()
    endpoint = payload.get('endpoint')
    if editable:
        try:
            endpoint = normalize_endpoint(endpoint, protocol=protocol, blocked_hosts=blocked_hosts)
        except ValueError:
            raise BoundaryError('INVALID_MODEL_ENDPOINT', 400) from None
    elif endpoint not in (None, ''):
        raise invalid()
    else:
        endpoint = None
    return {'provider': provider, 'endpoint': endpoint, 'protocol': protocol, 'auth': auth}


def flatten(providers, config):
    spec = providers.get(config['provider'], {})
    settings = config.get('settings') or {}
    return {**config, **settings, 'protocol': settings.get('protocol', spec.get('protocol', 'chat_completions')),
            'auth': settings.get('auth', spec.get('auth', 'default')),
            'search_provider': settings.get('search_provider',
                                           'deepseek' if config.get('search_ciphertext') else 'auto')}


def public_model(providers, config):
    if config is None:
        return None
    settings = flatten(providers, config)
    return {'provider': config['provider'], 'model': config['model'], 'has_key': True,
            'endpoint': config.get('endpoint'), 'protocol': settings['protocol'], 'auth': settings['auth'],
            'search_provider': settings['search_provider'], 'search_model': settings.get('search_model'),
            'reasoning_effort': settings.get('reasoning_effort', 'default'),
            'max_output_tokens': settings.get('max_output_tokens'),
            'context_window_tokens': settings.get('context_window_tokens'),
            'request_options': settings.get('request_options', {}),
            'has_search_key': config.get('has_search_key', config.get('search_ciphertext') is not None)}


def existing_ciphertext(config, target):
    if config is not None and all(config.get(field) == value for field, value in target.items()):
        return config['ciphertext']
    raise BoundaryError('MODEL_KEY_REQUIRED', 400)


def validate_key(value):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        raise invalid()
    return value


def validate_request_options(options, protocol):
    if not isinstance(options, dict):
        raise BoundaryError('INVALID_REQUEST_OPTIONS', 400)
    numbers = NUMBER_OPTIONS[protocol]
    for name, value in options.items():
        if name in numbers:
            low, high = numbers[name]
            types = (int,) if name in INTEGER_OPTIONS else (int, float)
            valid = type(value) in types and low <= value <= high
        elif name == STOP_OPTIONS.get(protocol):
            stops = [value] if protocol == 'chat_completions' and isinstance(value, str) else value
            valid = isinstance(stops, list) and 1 <= len(stops) <= 4 and all(
                isinstance(stop, str) and 1 <= len(stop) <= 128 for stop in stops)
        else:
            valid = protocol == 'responses' and name == 'verbosity' and value in ('low', 'medium', 'high')
        if not valid:
            raise BoundaryError('INVALID_REQUEST_OPTIONS', 400)
    return options


def request_option_text(options):
    for value in options.values():
        if isinstance(value, str):
            yield value
        elif isinstance(value, list):
            yield from value


def valid_context_limit(value):
    return type(value) is int and CONTEXT_TOKEN_RANGE[0] <= value <= CONTEXT_TOKEN_RANGE[1]


def model_parameters(payload, target, config):
    previous = config or {}
    destination_unchanged = all(previous.get(field) == value for field, value in target.items())
    requested_provider = 'deepseek' if payload.get('search_api_key') else previous.get('search_provider', 'auto')
    search_provider = payload.get('search_provider', requested_provider)
    if not isinstance(search_provider, str) or search_provider not in SEARCH_IDS | {'auto'}:
        raise invalid()
    same_search_provider = search_provider == previous.get('search_provider')
    search_model = payload.get('search_model', previous.get('search_model') if same_search_provider else None)
    if search_model == '':
        search_model = None
    if search_model is not None and (search_provider not in SEARCH_DEFAULT_MODELS or not isinstance(search_model, str)
                                     or not re.fullmatch(r'[a-zA-Z0-9._:-]{1,128}', search_model)):
        raise invalid()
    reasoning = payload.get('reasoning_effort', previous.get('reasoning_effort', 'default') if destination_unchanged else 'default')
    max_tokens = payload.get('max_output_tokens', previous.get('max_output_tokens') if destination_unchanged else None)
    if reasoning not in ('default', 'low', 'medium', 'high') or (
            reasoning != 'default' and target['protocol'] != 'responses'):
        raise invalid()
    if max_tokens is not None and (type(max_tokens) is not int or not 256 <= max_tokens <= 8192):
        raise invalid()
    same_model = destination_unchanged and payload['model'].strip() == previous.get('model')
    context_limit = payload.get('context_window_tokens', previous.get('context_window_tokens') if same_model else None)
    if context_limit is not None and not valid_context_limit(context_limit):
        raise invalid()
    options = payload.get('request_options', previous.get('request_options', {}) if destination_unchanged else {})
    return {'protocol': target['protocol'], 'auth': target['auth'],
            'search_provider': search_provider, 'search_model': search_model,
            'reasoning_effort': reasoning, 'max_output_tokens': max_tokens, 'context_window_tokens': context_limit,
            'request_options': validate_request_options(options, target['protocol'])}


def valid_name(name):
    return (isinstance(name, str) and 0 < len(name.strip()) <= 128 and len(name) <= 128
            and not any(ord(char) < 32 or ord(char) == 127 for char in name))
