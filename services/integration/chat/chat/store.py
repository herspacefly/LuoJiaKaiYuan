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
PRESERVE_SEARCH_KEY = object()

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

CREATE TABLE IF NOT EXISTS chat_attachment_repositories (
    user_id bigint NOT NULL,
    attachment_id uuid NOT NULL,
    repository_id bigint NOT NULL CHECK (repository_id > 0),
    PRIMARY KEY (user_id, attachment_id, repository_id),
    FOREIGN KEY (user_id, attachment_id) REFERENCES chat_attachments (user_id, id) ON DELETE CASCADE
);
"""


class MissingAttachment(Exception):
    """At least one staged file is missing, expired, or belongs to another user."""


class QuotaExceeded(Exception):
    """The account has too many live staged files or too many live bytes."""


class StaleTurn(Exception):
    """A worker lost the right to update its processing receipt."""


def attachment_metadata(row):
    return {
        'id': str(row['id']),
        'name': row['name'],
        'size': row['size'],
        'expires_at': row['expires_at'].isoformat(),
    }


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
        with self.connect() as conn:
            conn.execute('''
                INSERT INTO chat_model_usage (user_id, provider, model, calls, reported_calls, input_tokens, output_tokens)
                VALUES (%s, %s, %s, 1, %s, %s, %s)
                ON CONFLICT (user_id, day, provider, model) DO UPDATE SET
                    calls = chat_model_usage.calls + 1,
                    reported_calls = chat_model_usage.reported_calls + EXCLUDED.reported_calls,
                    input_tokens = chat_model_usage.input_tokens + EXCLUDED.input_tokens,
                    output_tokens = chat_model_usage.output_tokens + EXCLUDED.output_tokens
            ''', (user_id, provider, model, int(reported), *(counts if reported else (0, 0))))

    def usage(self, user_id):
        with self.connect() as conn:
            return conn.execute('''
                SELECT provider, model, sum(calls)::bigint AS calls, sum(reported_calls)::bigint AS reported_calls,
                       sum(input_tokens)::bigint AS input_tokens, sum(output_tokens)::bigint AS output_tokens
                FROM chat_model_usage WHERE user_id = %s AND day >= CURRENT_DATE - 29
                GROUP BY provider, model ORDER BY sum(calls) DESC, provider, model LIMIT 100
            ''', (user_id,)).fetchall()

    def delete_model(self, user_id):
        with self.connect() as conn:
            self.lock_model(conn, user_id)
            conn.execute('DELETE FROM chat_model_configs WHERE user_id = %s', (user_id,))

    def upload(self, user_id, files):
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
                INSERT INTO chat_attachments (id, user_id, name, content) VALUES (%s, %s, %s, %s)
                RETURNING id, name, size, expires_at
            ''', (uuid4(), user_id, name, content)).fetchone()) for name, content in files]

    @staticmethod
    def _attachments(conn, user_id, ids, *, lock=False, require_all=True):
        try:
            ids = [UUID(str(identifier)) for identifier in ids]
        except ValueError:
            raise MissingAttachment from None
        query = '''
            SELECT id, name, size, expires_at FROM chat_attachments
            WHERE user_id = %s AND id = ANY(%s::uuid[]) AND expires_at > clock_timestamp()
            ORDER BY id
        '''
        if lock:
            query += ' FOR UPDATE'
        rows = {row['id']: row for row in conn.execute(query, (user_id, ids))}
        if require_all and len(rows) != len(ids):
            raise MissingAttachment
        return [attachment_metadata(rows[identifier]) for identifier in ids if identifier in rows]

    def attachments(self, user_id, ids):
        with self.connect() as conn:
            return self._attachments(conn, user_id, ids)

    def visible_attachments(self, user_id, ids):
        with self.connect() as conn:
            return self._attachments(conn, user_id, ids, require_all=False)

    def download(self, user_id, identifier):
        with self.connect() as conn:
            row = conn.execute('''
                SELECT name, content FROM chat_attachments
                WHERE user_id = %s AND id = %s AND expires_at > clock_timestamp()
            ''', (user_id, identifier)).fetchone()
            return (row['name'], row['content']) if row else None

    def remove(self, user_id, identifier):
        with self.connect() as conn:
            return conn.execute('''
                DELETE FROM chat_attachments WHERE user_id = %s AND id = %s AND expires_at > clock_timestamp()
            ''', (user_id, identifier)).rowcount == 1

    def associate(self, user_id, ids, repo_id):
        with self.connect() as conn:
            attachments = self._attachments(conn, user_id, ids, lock=True)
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

    def claim(self, user_id, request_id, fingerprint, initial_receipt):
        with self.connect() as conn:
            new_turn = conn.execute('''
                INSERT INTO chat_turns (id, user_id, request_id, fingerprint, receipt)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (user_id, request_id) DO NOTHING
                RETURNING receipt, pending, fingerprint
            ''', (initial_receipt['turn_id'], user_id, request_id, fingerprint, Jsonb(initial_receipt))).fetchone()
            if new_turn:
                return new_turn, True
            return self._get_request(conn, user_id, request_id), False

    def get_request(self, user_id, request_id):
        with self.connect() as conn:
            return self._get_request(conn, user_id, request_id)

    def get_turn(self, user_id, turn_id):
        with self.connect() as conn:
            return self._get_turn(conn, user_id, turn_id)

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
                UPDATE chat_turns SET receipt = %s, pending = NULL, updated_at = clock_timestamp()
                WHERE user_id = %s AND id = %s AND updated_at > clock_timestamp() - %s::interval
            ''', (Jsonb(receipt), user_id, turn_id, CONFIRMATION_LIFETIME)).rowcount
            if claimed != 1:
                return None
            return dict(row, receipt=receipt)
