"""Workbench metrics and the recorded/displayed context information."""

import os
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch
from uuid import uuid4

from flask import Blueprint, Flask
from psycopg import sql
from psycopg.conninfo import make_conninfo

from c03.app import BoundaryError
from chat.configuration import model_parameters, public_model
from chat.metrics import WORKBENCH_TIMEZONE, register_metrics, usage_metrics
from chat.store import Store


class MetricsApiTests(TestCase):
    def test_bad_period_never_invokes_metrics_query(self):
        principal = Mock(return_value=({'id': 42}, None))
        store = Mock()
        app = Flask(__name__)
        app.register_error_handler(BoundaryError, lambda error: ('', error.status))
        blueprint = Blueprint('test_metrics', __name__)
        register_metrics(blueprint, '/api', store, principal)
        app.register_blueprint(blueprint)
        client = app.test_client()
        for query in ('days=1', 'days=7&days=30', 'user_id=7'):
            self.assertEqual(client.get('/api/metrics?' + query).status_code, 400)
        with patch('chat.metrics.usage_metrics', return_value={'period': 'all'}) as reader:
            self.assertEqual(client.get('/api/metrics').json, {'period': 'all'})
            reader.assert_called_once_with(store, 42, 'all')
        store.connect.assert_not_called()

    def test_model_limit_is_specific_to_model_and_settings_do_not_expose_credentials(self):
        target = {'provider': 'fixture', 'endpoint': None, 'protocol': 'chat_completions', 'auth': 'default'}
        previous = {**target, 'model': 'old', 'context_window_tokens': 32768}
        self.assertEqual(model_parameters({'model': 'old'}, target, previous)['context_window_tokens'], 32768)
        self.assertIsNone(model_parameters({'model': 'new'}, target, previous)['context_window_tokens'])
        self.assertIsNone(model_parameters({'model': 'old', 'context_window_tokens': None},
                                           target, previous)['context_window_tokens'])
        settings = model_parameters({'model': 'new', 'context_window_tokens': 65536}, target, previous)
        config = {**target, 'model': 'new', 'settings': settings, 'ciphertext': b'fixture-secret'}
        published = public_model({}, config)
        self.assertEqual(published['context_window_tokens'], 65536)
        self.assertNotIn('ciphertext', published)
        with self.assertRaises(BoundaryError):
            model_parameters({'model': 'new', 'context_window_tokens': True}, target, previous)


@skipUnless(os.environ.get('CHAT_TEST_DATABASE_URL'), 'requires isolated PostgreSQL')
class MetricsStoreTests(TestCase):
    def setUp(self):
        database = Store(os.environ['CHAT_TEST_DATABASE_URL'])
        schema = 'chat_metrics_' + uuid4().hex
        with database.connect() as conn:
            conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        self.addCleanup(self.drop_schema, database, schema)
        self.store = Store(make_conninfo(database.dsn, options=f'-c search_path={schema}'))
        self.store.migrate()

    @staticmethod
    def drop_schema(database, schema):
        with database.connect() as conn:
            conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))

    def save_message(self, user_id, conversation_id, days, reply=None, *, older_row=False):
        turn_id = str(uuid4())
        receipt = {'turn_id': turn_id, 'status': 'processing', 'summary': '', 'actions': [], 'next_step': None}
        self.store.claim(user_id, str(uuid4()), 'fixture', receipt, conversation_id=conversation_id, message='prompt')
        self.store.save_turn(user_id, dict(receipt, status='succeeded') if reply is None else
                             dict(receipt, status='succeeded', reply=reply))
        with self.store.connect() as conn:
            conn.execute('''
                WITH time AS (
                    SELECT (((CURRENT_TIMESTAMP AT TIME ZONE %s)::date - %s) + time '14:00')
                        AT TIME ZONE %s AS t
                )
                UPDATE chat_turns SET created_at = CASE WHEN %s THEN NULL ELSE time.t END,
                    updated_at = CASE WHEN %s THEN time.t ELSE time.t - interval '1 day' END
                FROM time WHERE id = %s
            ''', (WORKBENCH_TIMEZONE, days, WORKBENCH_TIMEZONE, older_row, older_row, turn_id))
        return turn_id

    def test_overview_filters_windows_and_accounts_and_keeps_omissions_distinct(self):
        newest = self.store.create_conversation(1)['id']
        older = self.store.create_conversation(1)['id']
        outsider = self.store.create_conversation(2)['id']
        first = self.save_message(1, newest, 0, 'reply')
        second = self.save_message(1, newest, 0)
        self.save_message(1, older, 15, 'old reply', older_row=True)
        self.save_message(2, outsider, 0, 'foreign')
        self.store.create_conversation(1, fork_from=newest, before_turn_id=second)
        self.store.record_usage(1, 'fixture', 'reported', {'input_tokens': 9, 'output_tokens': 3})
        self.store.record_usage(1, 'fixture', 'reported', None)
        self.store.record_usage(1, 'fixture', 'omitted', None)
        self.store.record_usage(1, 'fixture', 'old', {'input_tokens': 9, 'output_tokens': 1})
        self.store.record_usage(1, 'fixture', 'expired', {'input_tokens': 100, 'output_tokens': 99})
        self.store.record_usage(2, 'fixture', 'foreign', None)
        with self.store.connect() as conn:
            conn.execute("UPDATE chat_model_usage SET day = CURRENT_DATE - 15 WHERE model = 'old'")
            conn.execute("UPDATE chat_model_usage SET day = CURRENT_DATE - 95 WHERE model = 'expired'")
            self.assertIsNotNone(conn.execute('SELECT created_at FROM chat_turns WHERE id = %s', (first,)).fetchone()['created_at'])

        recent = usage_metrics(self.store, 1, '7')
        self.assertEqual(recent['summary'], {
            'conversations': 1, 'messages': 3, 'active_days': 1, 'peak_hour': 14,
            'model': {'provider': 'fixture', 'model': 'reported'}, 'calls': 3, 'reported_calls': 1, 'tokens': 12,
        })
        self.assertEqual(len(recent['activity']), 7)
        self.assertEqual(recent['activity'][-1]['turns'], 2)
        self.assertEqual([row['model'] for row in recent['models']], ['reported', 'omitted'])
        self.assertEqual(recent['models'][1]['reported_calls'], 0)
        month = usage_metrics(self.store, 1, '30')
        self.assertEqual(month['summary']['messages'], 5)
        self.assertEqual(month['summary']['conversations'], 2)
        self.assertEqual(month['summary']['tokens'], 22)
        self.assertEqual(len(month['activity']), 30)
        total = usage_metrics(self.store, 1, 'all')
        self.assertEqual(total['summary']['conversations'], 3)
        self.assertEqual(total['summary']['tokens'], 22)
        self.assertEqual(len(total['activity']), 182)
        foreign = usage_metrics(self.store, 2, 'all')
        self.assertEqual(foreign['summary']['messages'], 2)
        self.assertEqual(foreign['summary']['calls'], 1)
        self.assertIsNone(foreign['summary']['tokens'])
        self.assertEqual([row['model'] for row in foreign['models']], ['foreign'])
        self.assertEqual(usage_metrics(self.store, 3, 'all')['summary']['calls'], 0)
