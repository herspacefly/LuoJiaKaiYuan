"""Constant errors, canonical hashes and strict bounded wire types."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re

from ..objects import Rejected, digest

HEX = re.compile(r'[0-9a-f]{64}\Z')
OID = re.compile(r'[0-9a-f]{40}\Z')
MAX_FILE = 1024 * 1024
MAX_FILES = 512
MAX_BYTES = 4 * 1024 * 1024
MAX_DEPS = 10000
MAX_REPORT = 128 * 1024


def require(condition, code='INVALID_INPUT'):
    if not condition:
        raise Rejected(code)


def exact(value, fields, code='INVALID_INPUT'):
    require(type(value) is dict and set(value) == set(fields), code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sha_file(path):
    result = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'DUPLICATE_FIELD')
        value[key] = item
    return value


def loads(raw, limit=MAX_FILE):
    require(type(raw) is bytes and len(raw) <= limit, 'BYTE_LIMIT')
    try:
        return json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda _: require(False, 'INVALID_JSON'))
    except (ValueError, UnicodeError, RecursionError):
        raise Rejected('INVALID_JSON') from None


def utc(value):
    require(type(value) is str, 'INVALID_TIME')
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
        require(stamp.utcoffset() == timedelta(0), 'INVALID_TIME')
        return stamp
    except (ValueError, OverflowError):
        raise Rejected('INVALID_TIME') from None


def clock(value=None):
    stamp = value if value is not None else datetime.now(timezone.utc)
    require(isinstance(stamp, datetime) and stamp.utcoffset() == timedelta(0), 'INVALID_TIME')
    return stamp


def path(value):
    require(type(value) is str and 0 < len(value.encode()) <= 512, 'INVALID_PATH')
    require(not any(ord(c) < 32 or ord(c) == 127 for c in value)
            and '\\' not in value and ':' not in value
            and all(p not in ('', '.', '..', '.git') for p in value.split('/')),
            'INVALID_PATH')
    return value


def text(raw):
    require(type(raw) is bytes and len(raw) <= MAX_FILE and b'\0' not in raw, 'UNSUPPORTED_CONTENT')
    try:
        return raw.decode('utf-8')
    except UnicodeError:
        raise Rejected('UNSUPPORTED_ENCODING') from None
