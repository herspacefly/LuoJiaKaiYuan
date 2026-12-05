"""Account-scoped PostgreSQL storage for chat receipts and staged files."""

from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


MAX_LIVE_FILES = 100
MAX_LIVE_BYTES = 50 * 1024 * 1024
MAX_STORED_FILES = 5000
MAX_STORED_BYTES = 1024 * 1024 * 1024
PROCESSING_LEASE = '5 minutes'
CONFIRMATION_LIFETIME = '15 minutes'
MAX_ACTIVE_CONVERSATIONS = 100
MAX_CONVERSATION_TURNS = 100
MAX_CONVERSATION_SEARCH_RESULTS = 30
DEFAULT_CONVERSATION_TITLE = '新对话'
PRESERVE_SEARCH_KEY = object()
PRESERVE_WORKSPACE = object()

ABANDONED_RECEIPT = {
    'status': 'unknown',
    'summary': '这轮执行中断，部分操作的结果可能尚未核实。',
    'next_step': {'type': 'verify', 'message': '涉及仓库变更时，先查询目标仓库核实结果。'},
}
EXPIRED_CONFIRMATION = {
    'status': 'failed',
    'summary': '这次确认已过期。需要继续时，请重新发送指令。',
    'next_step': None,
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_model_configs (
    user_id bigint PRIMARY KEY CHECK (user_id > 0),
    provider text NOT NULL,
    model text NOT NULL,
    ciphertext bytea NOT NULL
);

ALTER TABLE chat_model_configs ADD COLUMN IF NOT EXISTS endpoint text;
ALTER TABLE chat_model_configs ADD COLUMN IF NOT EXISTS search_ciphertext bytea;
ALTER TABLE chat_model_configs ADD COLUMN IF NOT EXISTS settings jsonb NOT NULL DEFAULT '{}';

CREATE TABLE IF NOT EXISTS chat_model_usage (
    user_id bigint NOT NULL,
    day date NOT NULL DEFAULT CURRENT_DATE,
    provider text NOT NULL,
    model text NOT NULL,
    calls bigint NOT NULL DEFAULT 0,
    reported_calls bigint NOT NULL DEFAULT 0,
    input_tokens bigint NOT NULL DEFAULT 0,
    output_tokens bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day, provider, model)
);
CREATE INDEX IF NOT EXISTS chat_model_usage_day ON chat_model_usage(day);
ALTER TABLE chat_model_usage ADD COLUMN IF NOT EXISTS cached_tokens bigint NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS chat_turns (
    id uuid PRIMARY KEY,
    user_id bigint NOT NULL CHECK (user_id > 0),
    request_id text NOT NULL,
    fingerprint text NOT NULL,
    receipt jsonb NOT NULL,
    pending jsonb,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (user_id, request_id),
    CHECK ((receipt->>'status' = 'needs_confirmation') = (pending IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS chat_turns_pending_expiry ON chat_turns (updated_at) WHERE pending IS NOT NULL;

ALTER TABLE chat_turns ADD COLUMN IF NOT EXISTS message text;
ALTER TABLE chat_turns ADD COLUMN IF NOT EXISTS created_at timestamptz;
ALTER TABLE chat_turns ALTER COLUMN created_at SET DEFAULT clock_timestamp();
ALTER TABLE chat_turns ADD COLUMN IF NOT EXISTS stop_requested boolean NOT NULL DEFAULT false;
CREATE UNIQUE INDEX IF NOT EXISTS chat_turns_owner_id ON chat_turns (user_id, id);

CREATE TABLE IF NOT EXISTS chat_conversations (
    user_id bigint NOT NULL CHECK (user_id > 0),
    id uuid NOT NULL,
    title text NOT NULL,
    unread boolean NOT NULL DEFAULT false,
    archived boolean NOT NULL DEFAULT false,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, id)
);

ALTER TABLE chat_conversations ADD COLUMN IF NOT EXISTS workspace_id bigint CHECK (workspace_id BETWEEN 1 AND 9007199254740991);
CREATE INDEX IF NOT EXISTS chat_conversations_recent ON chat_conversations (user_id, archived, updated_at DESC, id);

CREATE TABLE IF NOT EXISTS chat_conversation_turns (
    user_id bigint NOT NULL,
    conversation_id uuid NOT NULL,
    turn_id uuid NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    inherited boolean NOT NULL DEFAULT false,
    PRIMARY KEY (user_id, conversation_id, position),
    UNIQUE (user_id, conversation_id, turn_id),
    FOREIGN KEY (user_id, conversation_id) REFERENCES chat_conversations (user_id, id),
    FOREIGN KEY (user_id, turn_id) REFERENCES chat_turns (user_id, id)
);

CREATE TABLE IF NOT EXISTS chat_composer_settings (
    user_id bigint PRIMARY KEY,
    settings jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

ALTER TABLE chat_conversations ADD COLUMN IF NOT EXISTS compacted jsonb;

CREATE TABLE IF NOT EXISTS chat_attachments (
    id uuid PRIMARY KEY,
    user_id bigint NOT NULL CHECK (user_id > 0),
    name text NOT NULL,
    content bytea NOT NULL,
    size integer GENERATED ALWAYS AS (octet_length(content)) STORED,
    expires_at timestamptz NOT NULL DEFAULT (clock_timestamp() + interval '24 hours'),
    UNIQUE (user_id, id)
);

CREATE INDEX IF NOT EXISTS chat_attachments_expiry ON chat_attachments (expires_at);
ALTER TABLE chat_attachments ADD COLUMN IF NOT EXISTS source_repository_ids bigint[] NOT NULL DEFAULT '{}';

-- Recover the sources of live generated files from receipts written by older releases.
UPDATE chat_attachments AS attachment
SET source_repository_ids = ARRAY(
    SELECT DISTINCT source::bigint FROM jsonb_array_elements_text(turn.receipt->'_source_repositories') AS source
)
FROM chat_turns AS turn
CROSS JOIN LATERAL jsonb_array_elements(COALESCE(turn.receipt->'tools', '[]'::jsonb)) AS tool
WHERE attachment.user_id = turn.user_id AND attachment.source_repository_ids = '{}'
    AND attachment.expires_at > statement_timestamp()
    AND turn.updated_at > statement_timestamp() - interval '24 hours'
    AND tool->>'type' = 'draft_file' AND tool->'artifact'->>'id' = attachment.id::text
    AND jsonb_typeof(turn.receipt->'_source_repositories') = 'array';

CREATE TABLE IF NOT EXISTS chat_attachment_repositories (
    user_id bigint NOT NULL,
    attachment_id uuid NOT NULL,
    repository_id bigint NOT NULL CHECK (repository_id > 0),
    PRIMARY KEY (user_id, attachment_id, repository_id),
    FOREIGN KEY (user_id, attachment_id) REFERENCES chat_attachments (user_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_memory (
    user_id bigint NOT NULL CHECK (user_id > 0),
    id uuid NOT NULL,
    kind text NOT NULL DEFAULT 'fact' CHECK (kind IN ('fact', 'preference', 'context')),
    content text NOT NULL CHECK (char_length(content) BETWEEN 1 AND 500),
    pinned boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, id)
);

CREATE INDEX IF NOT EXISTS chat_memory_recent ON chat_memory (user_id, pinned DESC, updated_at DESC, id);

CREATE TABLE IF NOT EXISTS chat_search_usage (
    user_id bigint NOT NULL CHECK (user_id > 0),
    day date NOT NULL DEFAULT CURRENT_DATE,
    calls integer NOT NULL DEFAULT 0 CHECK (calls >= 0),
    PRIMARY KEY (user_id, day)
);
"""


class MissingAttachment(Exception):
    """At least one staged file is missing, expired, or belongs to another user."""


class QuotaExceeded(Exception):
    """The account has too many live staged files or too many live bytes."""


class StaleTurn(Exception):
    """A worker lost the right to update its processing receipt."""


class ConversationError(Exception):
    """A conversation does not accept the requested change."""


def conversation_metadata(row):
    return dict(row, id=str(row['id']), updated_at=row['updated_at'].isoformat())


def conversation_excerpt(message, offset):
    if message is None:
        return None
    start = max(0, offset - 31)
    end = start + 160
    return ('…' if start else '') + message[start:end] + ('…' if end < len(message) else '')


def attachment_metadata(row):
    return {
        'id': str(row['id']),
        'name': row['name'],
        'size': row['size'],
        'expires_at': row['expires_at'].isoformat(),
    }


def attachment_authorized(row, authorize):
    sources = row['source_repository_ids']
    return not sources or (authorize is not None and all(authorize(repo_id) for repo_id in sources))


class Store:
    def __init__(self, dsn):
        sqlalchemy_prefix = 'postgresql+psycopg://'
        if dsn.startswith(sqlalchemy_prefix):
            dsn = 'postgresql://' + dsn.removeprefix(sqlalchemy_prefix)
        self.dsn = dsn

    def connect(self):
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5)

    def migrate(self):
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('luojia_chat_schema_v1'))")
            conn.execute(SCHEMA)

    def model(self, user_id):
        with self.connect() as conn:
            return conn.execute(
                '''SELECT provider, model, ciphertext, endpoint, search_ciphertext, settings
                   FROM chat_model_configs WHERE user_id = %s''', (user_id,),
            ).fetchone()

    def put_model(self, user_id, provider, model, ciphertext, *, endpoint=None,
                  search_ciphertext=PRESERVE_SEARCH_KEY, settings=None, expected_ciphertext=None):
        update_search = search_ciphertext is not PRESERVE_SEARCH_KEY
        parameters = (user_id, provider, model, ciphertext, endpoint, search_ciphertext if update_search else None,
                      Jsonb(settings) if settings is not None else None, update_search)
        with self.connect() as conn:
            # Serialize writes for this account. An edit that reuses credentials must still refer to the current row.
            self.lock_model(conn, user_id)
            if expected_ciphertext is not None:
                current = conn.execute('SELECT ciphertext FROM chat_model_configs WHERE user_id = %s',
                                       (user_id,)).fetchone()
                if current is None or current['ciphertext'] != expected_ciphertext:
                    return None
            return conn.execute('''
                WITH incoming AS (SELECT %s::bigint AS user_id, %s::text AS provider, %s::text AS model,
                    %s::bytea AS ciphertext, %s::text AS endpoint, %s::bytea AS search_ciphertext,
                    %s::jsonb AS settings, %s::boolean AS replace_search)
                INSERT INTO chat_model_configs (user_id, provider, model, ciphertext, endpoint, search_ciphertext, settings)
                SELECT user_id, provider, model, ciphertext, endpoint, search_ciphertext, COALESCE(settings, '{}')
                FROM incoming WHERE TRUE
                ON CONFLICT (user_id) DO UPDATE
                SET provider = EXCLUDED.provider, model = EXCLUDED.model, ciphertext = EXCLUDED.ciphertext,
                    endpoint = EXCLUDED.endpoint,
                    settings = COALESCE((SELECT settings FROM incoming), chat_model_configs.settings),
                    search_ciphertext = CASE WHEN (SELECT replace_search FROM incoming) THEN EXCLUDED.search_ciphertext
                        WHEN (SELECT settings FROM incoming) IS NULL OR EXCLUDED.settings->>'search_provider' =
                         COALESCE(chat_model_configs.settings->>'search_provider',
                           CASE WHEN chat_model_configs.search_ciphertext IS NOT NULL THEN 'deepseek' ELSE 'auto' END)
                        THEN chat_model_configs.search_ciphertext ELSE NULL END
                RETURNING provider, model, endpoint, settings, search_ciphertext IS NOT NULL AS has_search_key
            ''', parameters).fetchone()

    @staticmethod
    def lock_model(conn, user_id):
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('luojia_chat_model:' || %s::text, 0))", (user_id,))

    def record_usage(self, user_id, provider, model, usage):
        keys = ('input_tokens', 'output_tokens')
        counts = [usage.get(key) for key in keys] if isinstance(usage, dict) else []
        reported = len(counts) == 2 and all(type(count) is int and 0 <= count <= 10_000_000 for count in counts)
        cached = usage.get('cached_tokens') if isinstance(usage, dict) else None
        if type(cached) is not int or not 0 <= cached <= 10_000_000:
            cached = 0
        with self.connect() as conn:
            conn.execute('''
                INSERT INTO chat_model_usage
                    (user_id, provider, model, calls, reported_calls, input_tokens, output_tokens, cached_tokens)
                VALUES (%s, %s, %s, 1, %s, %s, %s, %s)
                ON CONFLICT (user_id, day, provider, model) DO UPDATE SET
                    calls = chat_model_usage.calls + 1,
                    reported_calls = chat_model_usage.reported_calls + EXCLUDED.reported_calls,
                    input_tokens = chat_model_usage.input_tokens + EXCLUDED.input_tokens,
                    output_tokens = chat_model_usage.output_tokens + EXCLUDED.output_tokens,
                    cached_tokens = chat_model_usage.cached_tokens + EXCLUDED.cached_tokens
            ''', (user_id, provider, model, int(reported), *(counts if reported else (0, 0)), cached))

    def composer_settings(self, user_id):
        with self.connect() as conn:
            row = conn.execute(
                'SELECT settings FROM chat_composer_settings WHERE user_id = %s', (user_id,)).fetchone()
        return row['settings'] if row else None

    def save_composer_settings(self, user_id, patch):
        with self.connect() as conn:
            row = conn.execute("""
                INSERT INTO chat_composer_settings (user_id, settings) VALUES (%s, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET settings = chat_composer_settings.settings || EXCLUDED.settings,
                    updated_at = clock_timestamp()
                RETURNING settings
            """, (user_id, Jsonb(patch))).fetchone()
        return row['settings']

    def compaction(self, user_id, conversation_id):
        with self.connect() as conn:
            row = conn.execute(
                'SELECT compacted FROM chat_conversations WHERE user_id = %s AND id = %s',
                (user_id, conversation_id)).fetchone()
        return row['compacted'] if row else None

    def save_compaction(self, user_id, conversation_id, value):
        with self.connect() as conn:
            row = conn.execute("""
                UPDATE chat_conversations SET compacted = %s
                WHERE user_id = %s AND id = %s RETURNING compacted
            """, (Jsonb(value), user_id, conversation_id)).fetchone()
        if row is None:
            raise ConversationError('NOT_FOUND')
        return row['compacted']

    def clear_compaction(self, user_id, conversation_id):
        with self.connect() as conn:
            return conn.execute("""
                UPDATE chat_conversations SET compacted = NULL
                WHERE user_id = %s AND id = %s
            """, (user_id, conversation_id)).rowcount

    def usage(self, user_id):
        with self.connect() as conn:
            return conn.execute('''
                SELECT provider, model, sum(calls)::bigint AS calls, sum(reported_calls)::bigint AS reported_calls,
                       sum(input_tokens)::bigint AS input_tokens, sum(output_tokens)::bigint AS output_tokens
                FROM chat_model_usage WHERE user_id = %s AND day >= CURRENT_DATE - 29
                GROUP BY provider, model ORDER BY sum(calls) DESC, provider, model LIMIT 100
            ''', (user_id,)).fetchall()

    def usage_window(self, user_id, days=None):
        """按天窗口读用量；days 为 None 表示全部保留期。"""
        clause = '' if days is None else 'AND day >= CURRENT_DATE - %s'
        parameters = (user_id,) if days is None else (user_id, days - 1)
        with self.connect() as conn:
            return conn.execute(f"""
                SELECT provider, model, sum(calls)::bigint AS calls, sum(reported_calls)::bigint AS reported_calls,
                       sum(input_tokens)::bigint AS input_tokens, sum(output_tokens)::bigint AS output_tokens
                FROM chat_model_usage WHERE user_id = %s {clause}
                GROUP BY provider, model ORDER BY sum(calls) DESC, provider, model LIMIT 100
            """, parameters).fetchall()

    def list_memories(self, user_id, limit=100):
        with self.connect() as conn:
            return conn.execute("""
                SELECT id, kind, content, pinned, created_at, updated_at
                FROM chat_memory WHERE user_id = %s
                ORDER BY pinned DESC, updated_at DESC, id LIMIT %s
            """, (user_id, limit)).fetchall()

    def injected_memories(self, user_id, max_entries=20, max_chars=2000):
        """注入模型的记忆子集：置顶优先、最近优先，受条数与字符数双重上限。"""
        rows = self.list_memories(user_id, max_entries)
        picked, total = [], 0
        for row in rows:
            content = row['content']
            if total + len(content) > max_chars:
                continue
            total += len(content)
            picked.append({'kind': row['kind'], 'content': content})
            if len(picked) >= max_entries:
                break
        return picked

    def count_memories(self, user_id):
        with self.connect() as conn:
            return conn.execute('SELECT count(*)::int AS total FROM chat_memory WHERE user_id = %s',
                                (user_id,)).fetchone()['total']

    def add_memory(self, user_id, kind, content, pinned=False):
        from .memory import MAX_ENTRIES

        with self.connect() as conn:
            # The HTTP precheck cannot enforce a quota across concurrent requests.
            # Serialize inserts per account until this transaction has committed.
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('luojia_chat_memory:' || %s::text, 0))",
                         (user_id,))
            count = conn.execute('SELECT count(*) AS total FROM chat_memory WHERE user_id = %s',
                                 (user_id,)).fetchone()['total']
            if count >= MAX_ENTRIES:
                return None
            return conn.execute("""
                INSERT INTO chat_memory (user_id, id, kind, content, pinned)
                VALUES (%s, gen_random_uuid(), %s, %s, %s)
                RETURNING id, kind, content, pinned, created_at, updated_at
            """, (user_id, kind, content, pinned)).fetchone()

    def update_memory(self, user_id, memory_id, content=None, pinned=None):
        with self.connect() as conn:
            return conn.execute("""
                UPDATE chat_memory SET
                    content = COALESCE(%s, content),
                    pinned = COALESCE(%s, pinned),
                    updated_at = clock_timestamp()
                WHERE user_id = %s AND id = %s
                RETURNING id, kind, content, pinned, created_at, updated_at
            """, (content, pinned, user_id, memory_id)).fetchone()

    def delete_memory(self, user_id, memory_id):
        with self.connect() as conn:
            return conn.execute('DELETE FROM chat_memory WHERE user_id = %s AND id = %s',
                                (user_id, memory_id)).rowcount == 1

    def clear_memories(self, user_id):
        with self.connect() as conn:
            return conn.execute('DELETE FROM chat_memory WHERE user_id = %s', (user_id,)).rowcount

    def charge_search(self, user_id, limit):
        """原子地占用一次免费搜索配额；超出当日上限返回 False。"""
        with self.connect() as conn:
            row = conn.execute("""
                INSERT INTO chat_search_usage (user_id, day, calls) VALUES (%s, CURRENT_DATE, 1)
                ON CONFLICT (user_id, day) DO UPDATE SET calls = chat_search_usage.calls + 1
                    WHERE chat_search_usage.calls < %s
                RETURNING calls
            """, (user_id, limit)).fetchone()
            return row is not None

    def delete_model(self, user_id):
        with self.connect() as conn:
            self.lock_model(conn, user_id)
            conn.execute('DELETE FROM chat_model_configs WHERE user_id = %s', (user_id,))

    def upload(self, user_id, files, *, source_repository_ids=()):
        incoming_bytes = sum(len(content) for _, content in files)
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('luojia_chat_upload_v1'))")
            usage = conn.execute('''
                SELECT count(*) AS stored_files, COALESCE(sum(size), 0) AS stored_bytes,
                    count(*) FILTER (WHERE live) AS files,
                    COALESCE(sum(size) FILTER (WHERE live), 0) AS bytes
                FROM (SELECT size, user_id = %s AND expires_at > statement_timestamp() AS live
                      FROM chat_attachments) AS staged
            ''', (user_id,)).fetchone()
            if (usage['files'] + len(files) > MAX_LIVE_FILES or usage['bytes'] + incoming_bytes > MAX_LIVE_BYTES
                    or usage['stored_files'] + len(files) > MAX_STORED_FILES
                    or usage['stored_bytes'] + incoming_bytes > MAX_STORED_BYTES):
                raise QuotaExceeded
            return [attachment_metadata(conn.execute('''
                INSERT INTO chat_attachments (id, user_id, name, content, source_repository_ids)
                VALUES (%s, %s, %s, %s, %s::bigint[])
                RETURNING id, name, size, expires_at
            ''', (uuid4(), user_id, name, content, sorted(set(source_repository_ids)))).fetchone())
                    for name, content in files]

    @staticmethod
    def _attachments(conn, user_id, ids, *, lock=False, require_all=True, authorize=None):
        try:
            ids = [UUID(str(identifier)) for identifier in ids]
        except ValueError:
            raise MissingAttachment from None
        query = '''
            SELECT id, name, size, expires_at, source_repository_ids FROM chat_attachments
            WHERE user_id = %s AND id = ANY(%s::uuid[]) AND expires_at > clock_timestamp()
            ORDER BY id
        '''
        if lock:
            query += ' FOR UPDATE'
        rows = {row['id']: row for row in conn.execute(query, (user_id, ids))
                if attachment_authorized(row, authorize)}
        if require_all and len(rows) != len(ids):
            raise MissingAttachment
        return [attachment_metadata(rows[identifier]) for identifier in ids if identifier in rows]

    def attachments(self, user_id, ids, *, authorize=None):
        with self.connect() as conn:
            return self._attachments(conn, user_id, ids, authorize=authorize)

    def visible_attachments(self, user_id, ids, *, authorize=None):
        with self.connect() as conn:
            return self._attachments(conn, user_id, ids, require_all=False, authorize=authorize)

    def download(self, user_id, identifier, *, authorize=None):
        with self.connect() as conn:
            row = conn.execute('''
                SELECT name, content, source_repository_ids FROM chat_attachments
                WHERE user_id = %s AND id = %s AND expires_at > clock_timestamp()
            ''', (user_id, identifier)).fetchone()
            return (row['name'], row['content']) if row and attachment_authorized(row, authorize) else None

    def remove(self, user_id, identifier):
        with self.connect() as conn:
            return conn.execute('''
                DELETE FROM chat_attachments WHERE user_id = %s AND id = %s AND expires_at > clock_timestamp()
            ''', (user_id, identifier)).rowcount == 1

    def associate(self, user_id, ids, repo_id, *, authorize=None):
        with self.connect() as conn:
            attachments = self._attachments(conn, user_id, ids, lock=True, authorize=authorize)
            with conn.cursor() as cursor:
                cursor.executemany('''
                    INSERT INTO chat_attachment_repositories (user_id, attachment_id, repository_id)
                    VALUES (%s, %s, %s) ON CONFLICT DO NOTHING
                ''', [(user_id, attachment['id'], repo_id) for attachment in attachments])
            return [dict(attachment, repository_id=repo_id) for attachment in attachments]

    def purge(self):
        with self.connect() as conn:
            conn.execute('DELETE FROM chat_model_usage WHERE day < CURRENT_DATE - 89')
            conn.execute('''
                UPDATE chat_turns SET receipt = receipt || %s, pending = NULL, updated_at = clock_timestamp()
                WHERE pending IS NOT NULL AND updated_at <= statement_timestamp() - %s::interval
            ''', (Jsonb(EXPIRED_CONFIRMATION), CONFIRMATION_LIFETIME))
            return conn.execute('DELETE FROM chat_attachments WHERE expires_at <= statement_timestamp()').rowcount

    @staticmethod
    def _conversation(conn, user_id, conversation_id):
        row = conn.execute('''
            SELECT id, title, unread, archived, updated_at, workspace_id FROM chat_conversations
            WHERE user_id = %s AND id = %s FOR UPDATE
        ''', (user_id, conversation_id)).fetchone()
        if row is None:
            raise ConversationError('NOT_FOUND')
        return row

    @staticmethod
    def _require_conversation_space(conn, user_id):
        active = conn.execute('''
            SELECT count(*) FROM chat_conversations WHERE user_id = %s AND NOT archived
        ''', (user_id,)).fetchone()['count']
        if active >= MAX_ACTIVE_CONVERSATIONS:
            raise ConversationError('CONVERSATION_LIMIT')

    @staticmethod
    def _lock_conversations(conn, user_id):
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('chat/conversations/' || %s::text, 0))", (user_id,))

    def conversations(self, user_id, *, archived=False):
        with self.connect() as conn:
            rows = conn.execute('''
                SELECT id, title, unread, archived, updated_at, workspace_id FROM chat_conversations
                WHERE user_id = %s AND archived = %s
                ORDER BY updated_at DESC, id LIMIT %s
            ''', (user_id, archived, MAX_ACTIVE_CONVERSATIONS)).fetchall()
        return [conversation_metadata(row) for row in rows]

    def search_conversations(self, user_id, query):
        with self.connect() as conn:
            rows = conn.execute('''
                WITH term AS (SELECT lower(%s::text) AS needle)
                SELECT c.id, c.title, c.unread, c.archived, c.updated_at, c.workspace_id,
                       matched.message, matched.match_offset, matched.turn_id, matched.role, matched.source_repositories,
                       strpos(lower(c.title), term.needle) > 0 AS title_matched
                FROM chat_conversations c CROSS JOIN term
                LEFT JOIN LATERAL (
                    SELECT candidate.body AS message, strpos(lower(candidate.body), term.needle) AS match_offset,
                           ct.turn_id, candidate.role, candidate.source_repositories
                    FROM chat_conversation_turns ct
                    JOIN chat_turns t ON (t.user_id, t.id) = (ct.user_id, ct.turn_id)
                    CROSS JOIN LATERAL (VALUES (1, t.message, 'user', NULL::jsonb),
                        (2, t.receipt->>'reply', 'assistant', t.receipt->'_source_repositories'))
                        AS candidate(priority, body, role, source_repositories)
                    WHERE ct.user_id = c.user_id AND ct.conversation_id = c.id
                      AND strpos(lower(candidate.body), term.needle) > 0
                    ORDER BY ct.position DESC, candidate.priority LIMIT 1
                ) matched ON true
                WHERE c.user_id = %s AND (strpos(lower(c.title), term.needle) > 0 OR matched.turn_id IS NOT NULL)
                ORDER BY c.updated_at DESC, c.id LIMIT %s
            ''', (query, user_id, MAX_CONVERSATION_SEARCH_RESULTS)).fetchall()
        results = []
        for row in rows:
            excerpt = conversation_excerpt(row.pop('message'), row.pop('match_offset'))
            turn_id = row.pop('turn_id')
            sources = row.pop('source_repositories')
            title_matched = row.pop('title_matched')
            result = dict(conversation_metadata(row), excerpt=excerpt, turn_id=str(turn_id) if turn_id else None)
            if sources:
                result.update(_source_repositories=sources, _title_matched=title_matched)
            results.append(result)
        return results

    def create_conversation(self, user_id, title=None, *, fork_from=None, before_turn_id=None, workspace_id=None):
        conversation_id = uuid4()
        with self.connect() as conn:
            self._lock_conversations(conn, user_id)
            self._require_conversation_space(conn, user_id)
            if fork_from is not None:
                source = self._conversation(conn, user_id, fork_from)
                selected = conn.execute('''
                    SELECT position FROM chat_conversation_turns
                    WHERE user_id = %s AND conversation_id = %s AND turn_id = %s
                ''', (user_id, fork_from, before_turn_id)).fetchone()
                if selected is None:
                    raise ConversationError('NOT_FOUND')
                if title is None:
                    title = source['title'][:75] + '（分支）'
                workspace_id = source['workspace_id']
            row = conn.execute('''
                INSERT INTO chat_conversations (user_id, id, title, workspace_id) VALUES (%s, %s, %s, %s)
                RETURNING id, title, unread, archived, updated_at, workspace_id
            ''', (user_id, conversation_id, title or DEFAULT_CONVERSATION_TITLE, workspace_id)).fetchone()
            if fork_from is not None:
                conn.execute('''
                    INSERT INTO chat_conversation_turns (user_id, conversation_id, turn_id, position, inherited)
                    SELECT user_id, %s, turn_id, position, true FROM chat_conversation_turns
                    WHERE user_id = %s AND conversation_id = %s AND position < %s
                ''', (conversation_id, user_id, fork_from, selected['position']))
        return conversation_metadata(row)

    def get_conversation(self, user_id, conversation_id):
        with self.connect() as conn:
            row = self._conversation(conn, user_id, conversation_id)
            items = conn.execute('''
                SELECT t.id, t.message, t.receipt, ct.inherited
                FROM chat_conversation_turns ct JOIN chat_turns t ON (ct.user_id, ct.turn_id) = (t.user_id, t.id)
                WHERE ct.user_id = %s AND ct.conversation_id = %s ORDER BY ct.position
            ''', (user_id, conversation_id)).fetchall()
            for item in items:
                if item['receipt']['status'] in ('processing', 'needs_confirmation'):
                    item['receipt'] = self._get_turn(conn, user_id, item['id'])['receipt']
            turns = [{'message': item['message'], 'receipt': item['receipt'], 'inherited': item['inherited']}
                     for item in items]
        return dict(conversation_metadata(row), turns=turns)

    def update_conversation(self, user_id, conversation_id, *, title=None, unread=None, archived=None,
                            workspace_id=PRESERVE_WORKSPACE):
        with self.connect() as conn:
            if archived is not None:
                self._lock_conversations(conn, user_id)
            previous = self._conversation(conn, user_id, conversation_id)
            if archived is False and previous['archived']:
                self._require_conversation_space(conn, user_id)
            if workspace_id is PRESERVE_WORKSPACE:
                workspace_id = previous['workspace_id']
            elif workspace_id != previous['workspace_id'] and conn.execute('''
                SELECT 1 FROM chat_conversation_turns WHERE user_id = %s AND conversation_id = %s LIMIT 1
            ''', (user_id, conversation_id)).fetchone():
                raise ConversationError('CONVERSATION_WORKSPACE_LOCKED')
            row = conn.execute('''
                UPDATE chat_conversations SET title = COALESCE(%s, title), unread = COALESCE(%s, unread),
                    archived = COALESCE(%s, archived), workspace_id = %s
                WHERE user_id = %s AND id = %s RETURNING id, title, unread, archived, updated_at, workspace_id
            ''', (title, unread, archived, workspace_id, user_id, conversation_id)).fetchone()
        return conversation_metadata(row)

    def _add_conversation_turn(self, conn, user_id, conversation_id, turn_id, message, previous_turn_id):
        current = self._conversation(conn, user_id, conversation_id)
        if current['archived']:
            raise ConversationError('CONVERSATION_ARCHIVED')
        if previous_turn_id is not None and not conn.execute('''
            SELECT 1 FROM chat_conversation_turns WHERE user_id = %s AND conversation_id = %s AND turn_id = %s
        ''', (user_id, conversation_id, previous_turn_id)).fetchone():
            raise ConversationError('NOT_FOUND')
        tail = conn.execute('''
            SELECT COALESCE(max(position), 0) AS position FROM chat_conversation_turns
            WHERE user_id = %s AND conversation_id = %s
        ''', (user_id, conversation_id)).fetchone()['position']
        if tail >= MAX_CONVERSATION_TURNS:
            raise ConversationError('CONVERSATION_TURN_LIMIT')
        conn.execute('''
            INSERT INTO chat_conversation_turns (user_id, conversation_id, turn_id, position)
            VALUES (%s, %s, %s, %s)
        ''', (user_id, conversation_id, turn_id, tail + 1))
        title = None
        if not tail and current['title'] == DEFAULT_CONVERSATION_TITLE:
            preview = ''.join(char for char in message if char.isprintable() or char.isspace())
            title = ' '.join(preview.split())[:80] or None
        conn.execute('''
            UPDATE chat_conversations SET title = COALESCE(%s, title), updated_at = clock_timestamp()
            WHERE user_id = %s AND id = %s
        ''', (title, user_id, conversation_id))
        return current['workspace_id']

    @staticmethod
    def _get_turn(conn, user_id, turn_id):
        # Reconcile an abandoned worker without repeating an external action.
        conn.execute('''
            UPDATE chat_turns SET receipt = receipt || CASE receipt->>'status' WHEN 'processing' THEN %s ELSE %s END,
                pending = NULL, updated_at = clock_timestamp()
            WHERE user_id = %s AND id = %s AND (
                (receipt->>'status' = 'processing' AND updated_at <= clock_timestamp() - %s::interval)
                OR (pending IS NOT NULL AND updated_at <= clock_timestamp() - %s::interval)
            )
        ''', (Jsonb(ABANDONED_RECEIPT), Jsonb(EXPIRED_CONFIRMATION), user_id, turn_id,
              PROCESSING_LEASE, CONFIRMATION_LIFETIME))
        return conn.execute('''
            SELECT receipt, pending, fingerprint FROM chat_turns WHERE user_id = %s AND id = %s
        ''', (user_id, turn_id)).fetchone()

    def _get_request(self, conn, user_id, request_id):
        existing = conn.execute('''
            SELECT id FROM chat_turns WHERE user_id = %s AND request_id = %s
        ''', (user_id, request_id)).fetchone()
        return self._get_turn(conn, user_id, existing['id']) if existing else None

    def claim(self, user_id, request_id, fingerprint, initial_receipt, *,
              conversation_id=None, message=None, previous_turn_id=None):
        with self.connect() as conn:
            new_turn = conn.execute('''
                INSERT INTO chat_turns (id, user_id, request_id, fingerprint, receipt, message)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id, request_id) DO NOTHING
                RETURNING receipt, pending, fingerprint
            ''', (initial_receipt['turn_id'], user_id, request_id, fingerprint, Jsonb(initial_receipt),
                  message if conversation_id is not None else None)).fetchone()
            if new_turn:
                if conversation_id is not None:
                    new_turn['workspace_id'] = self._add_conversation_turn(
                        conn, user_id, conversation_id, initial_receipt['turn_id'], message, previous_turn_id,
                    )
                return new_turn, True
            return self._get_request(conn, user_id, request_id), False

    def get_request(self, user_id, request_id):
        with self.connect() as conn:
            return self._get_request(conn, user_id, request_id)

    def get_turn(self, user_id, turn_id):
        with self.connect() as conn:
            return self._get_turn(conn, user_id, turn_id)

    def request_stop(self, user_id, turn_id):
        with self.connect() as conn:
            conn.execute('''
                UPDATE chat_turns SET stop_requested = true
                WHERE user_id = %s AND id = %s AND receipt->>'status' = 'processing'
                  AND updated_at > clock_timestamp() - %s::interval AND NOT stop_requested
            ''', (user_id, turn_id, PROCESSING_LEASE))
            return self._get_turn(conn, user_id, turn_id)

    def stop_requested(self, user_id, turn_id):
        with self.connect() as conn:
            row = conn.execute('''
                SELECT stop_requested FROM chat_turns WHERE user_id = %s AND id = %s
            ''', (user_id, turn_id)).fetchone()
            return row is not None and row['stop_requested']

    def save_turn(self, user_id, receipt, pending=None):
        with self.connect() as conn:
            result = conn.execute('''
                UPDATE chat_turns SET receipt = %s, pending = %s, updated_at = clock_timestamp()
                WHERE user_id = %s AND id = %s AND receipt->>'status' = 'processing'
                  AND updated_at > clock_timestamp() - %s::interval
            ''', (Jsonb(receipt), Jsonb(pending) if pending is not None else None,
                  user_id, receipt['turn_id'], PROCESSING_LEASE))
            if result.rowcount != 1:
                raise StaleTurn

    def claim_confirmation(self, user_id, turn_id, name):
        with self.connect() as conn:
            row = conn.execute('''
                SELECT receipt, pending, fingerprint FROM chat_turns
                WHERE user_id = %s AND id = %s AND receipt->>'status' = 'needs_confirmation'
                  AND pending->>'name' = %s
                FOR UPDATE
            ''', (user_id, turn_id, name)).fetchone()
            if row is None:
                return None
            receipt = dict(row['receipt'], status='processing', summary='正在执行已确认的操作。', next_step=None)
            claimed = conn.execute('''
                UPDATE chat_turns SET receipt = %s, pending = NULL, stop_requested = false,
                    updated_at = clock_timestamp()
                WHERE user_id = %s AND id = %s AND updated_at > clock_timestamp() - %s::interval
            ''', (Jsonb(receipt), user_id, turn_id, CONFIRMATION_LIFETIME)).rowcount
            if claimed != 1:
                return None
            return dict(row, receipt=receipt)

    def claim_agent_approval(self, user_id, turn_id, approval_id, decision):
        with self.connect() as conn:
            row = conn.execute('''
                SELECT receipt, pending FROM chat_turns
                WHERE user_id = %s AND id = %s AND receipt->>'status' = 'needs_confirmation'
                  AND pending->>'approval_id' = %s
                  AND updated_at > clock_timestamp() - %s::interval
                FOR UPDATE
            ''', (user_id, turn_id, approval_id, CONFIRMATION_LIFETIME)).fetchone()
            if row is None:
                return None
            pending = row['pending']
            receipt = dict(row['receipt'], next_step=None,
                           approval={'decision': decision, 'type': pending['action']['type']})
            if decision == 'approve':
                receipt.update(status='processing', summary='正在执行已确认的操作。')
            else:
                receipt['actions'].append({'type': pending['action']['type'], 'status': 'cancelled',
                                           'summary': '用户拒绝了这项操作。'})
                receipt.update(status='cancelled', summary='已取消这项操作及后续步骤。')
            conn.execute('''
                UPDATE chat_turns SET receipt = %s, pending = NULL, stop_requested = false,
                    updated_at = clock_timestamp() WHERE user_id = %s AND id = %s
            ''', (Jsonb(receipt), user_id, turn_id))
            return dict(row, receipt=receipt)
