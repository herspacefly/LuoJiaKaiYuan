"""Run against an isolated PostgreSQL database via CHAT_TEST_DATABASE_URL."""

from concurrent.futures import ThreadPoolExecutor
import os
from threading import Barrier
import unittest
from unittest.mock import patch
from uuid import uuid4

from psycopg import sql
from psycopg.conninfo import make_conninfo

from chat.store import ConversationError, MissingAttachment, QuotaExceeded, StaleTurn, Store


def processing_receipt():
    return {
        'version': 1, 'turn_id': str(uuid4()), 'status': 'processing',
        'summary': '', 'actions': [], 'next_step': None,
    }


@unittest.skipUnless(os.environ.get('CHAT_TEST_DATABASE_URL'), 'requires isolated PostgreSQL')
class PostgreSQLStoreTests(unittest.TestCase):
    def setUp(self):
        base = Store(os.environ['CHAT_TEST_DATABASE_URL'])
        schema = 'chat_test_' + uuid4().hex
        with base.connect() as conn:
            conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        self.addCleanup(self._drop_schema, base, schema)
        self.store = Store(make_conninfo(base.dsn, options=f'-c search_path={schema}'))
        self.store.migrate()

    @staticmethod
    def _drop_schema(base, schema):
        with base.connect() as conn:
            conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))

    def test_migration_and_model_replace_are_idempotent_and_account_scoped(self):
        self.store.migrate()
        self.store.put_model(1, 'first', 'one', b'ciphertext-1')
        self.store.put_model(2, 'second', 'two', b'ciphertext-2')
        self.store.put_model(1, 'first', 'three', b'ciphertext-3')
        self.assertEqual(self.store.model(1), {'provider': 'first', 'model': 'three', 'ciphertext': b'ciphertext-3',
                                              'endpoint': None, 'search_ciphertext': None, 'settings': {}})
        self.store.delete_model(1)
        self.store.delete_model(1)
        self.assertIsNone(self.store.model(1))
        self.assertEqual(self.store.model(2)['ciphertext'], b'ciphertext-2')

    def test_memory_limit_is_atomic_across_simultaneous_inserts(self):
        from chat.memory import MAX_ENTRIES

        with self.store.connect() as conn:
            conn.execute("""
                INSERT INTO chat_memory (user_id, id, kind, content, pinned)
                SELECT 1, gen_random_uuid(), 'fact', 'existing', false
                FROM generate_series(1, %s)
            """, (MAX_ENTRIES - 1,))
        gate = Barrier(6)

        def insert(index):
            gate.wait(timeout=10)
            return self.store.add_memory(1, 'fact', f'concurrent {index}')

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(insert, range(6)))
        inserted = [row for row in results if row is not None]
        self.assertEqual(len(inserted), 1)
        self.assertEqual(self.store.count_memories(1), MAX_ENTRIES)
        self.assertIsNone(self.store.add_memory(1, 'fact', 'full'))
        self.assertIsNotNone(self.store.add_memory(2, 'fact', 'separate account'))
        self.assertTrue(self.store.delete_memory(1, inserted[0]['id']))
        self.assertIsNotNone(self.store.add_memory(1, 'fact', 'released slot'))
        self.assertEqual(self.store.count_memories(1), MAX_ENTRIES)

    def test_disjoint_composer_patches_survive_concurrent_updates(self):
        self.store.save_composer_settings(1, {'pet': 'deepy'})
        gate = Barrier(2)

        def save(patch):
            gate.wait(timeout=5)
            self.store.save_composer_settings(1, patch)

        with ThreadPoolExecutor(max_workers=2) as pool:
            plan = pool.submit(save, {'plan': True})
            permission = pool.submit(save, {'permission': 'workspace'})
            plan.result()
            permission.result()
        self.assertEqual(self.store.composer_settings(1),
                         {'pet': 'deepy', 'plan': True, 'permission': 'workspace'})
        self.assertIsNone(self.store.composer_settings(2))

    def test_stop_request_is_account_scoped_and_survives_progress_save(self):
        receipt = processing_receipt()
        turn_id = receipt['turn_id']
        self.store.claim(1, str(uuid4()), 'fixture', receipt)
        self.assertIsNone(self.store.request_stop(2, turn_id))
        self.assertFalse(self.store.stop_requested(1, turn_id))
        self.assertEqual(self.store.request_stop(1, turn_id)['receipt'], receipt)
        self.store.save_turn(1, dict(receipt, summary='完成了一步。'))
        self.assertTrue(self.store.stop_requested(1, turn_id))
        self.assertFalse(self.store.stop_requested(2, turn_id))
        terminal = dict(receipt, status='stopped', summary='已停止。')
        self.store.save_turn(1, terminal)
        self.assertEqual(self.store.request_stop(1, turn_id)['receipt'], terminal)

    def test_agent_approval_is_account_bound_expiring_and_consumed_once(self):
        receipt = processing_receipt()
        turn_id = receipt['turn_id']
        self.store.claim(1, str(uuid4()), 'fixture', receipt)
        approval_id = str(uuid4())
        action = {'type': 'create_repository', 'name': 'student-work'}
        pending = {'approval_id': approval_id, 'action': action}
        review = dict(receipt, status='needs_confirmation')
        self.store.save_turn(1, review, pending)
        self.assertIsNone(self.store.claim_agent_approval(2, turn_id, approval_id, 'approve'))
        self.assertIsNone(self.store.claim_agent_approval(1, turn_id, str(uuid4()), 'approve'))
        gate = Barrier(2)

        def decide():
            gate.wait(timeout=5)
            return self.store.claim_agent_approval(1, turn_id, approval_id, 'approve')

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = (pool.submit(decide), pool.submit(decide))
            decisions = [future.result() for future in (first, second)]
        winner, = [result for result in decisions if result is not None]
        self.assertEqual(winner['pending']['action'], action)
        self.assertEqual(winner['receipt']['status'], 'processing')
        self.assertIsNone(self.store.get_turn(1, turn_id)['pending'])

        next_id = str(uuid4())
        self.store.save_turn(1, review, dict(pending, approval_id=next_id))
        self.assertIsNone(self.store.claim_agent_approval(1, turn_id, approval_id, 'deny'))
        with self.store.connect() as conn:
            conn.execute("UPDATE chat_turns SET updated_at = now() - interval '16 minutes' WHERE id = %s", (turn_id,))
        self.assertIsNone(self.store.claim_agent_approval(1, turn_id, next_id, 'approve'))
        self.assertEqual(self.store.get_turn(1, turn_id)['receipt']['status'], 'failed')

    def test_existing_model_table_migrates_and_search_key_updates_stay_account_scoped(self):
        with self.store.connect() as conn:
            conn.execute('ALTER TABLE chat_model_configs DROP COLUMN endpoint, DROP COLUMN search_ciphertext, DROP COLUMN settings')
            conn.execute('INSERT INTO chat_model_configs VALUES (%s, %s, %s, %s)',
                         (1, 'deepseek', 'existing', b'old-model-key'))
        self.store.migrate()
        self.store.migrate()
        self.assertEqual(self.store.model(1), {'provider': 'deepseek', 'model': 'existing',
                                              'ciphertext': b'old-model-key', 'endpoint': None,
                                              'search_ciphertext': None, 'settings': {}})
        endpoint = 'https://gateway.example/v1/chat/completions'
        self.store.put_model(1, 'custom', 'm1', b'm1-key', endpoint=endpoint,
                             search_ciphertext=b'separate-key')
        self.store.put_model(2, 'custom', 'm2', b'm2-key', endpoint=endpoint,
                             search_ciphertext=b'another-key')
        self.assertEqual(self.store.model(1)['endpoint'], endpoint)
        saved = self.store.put_model(1, 'deepseek', 'new-name', b'new-model-key')
        self.assertEqual(saved, {'provider': 'deepseek', 'model': 'new-name', 'endpoint': None,
                                 'has_search_key': True, 'settings': {}})
        self.assertEqual(self.store.model(1)['search_ciphertext'], b'separate-key')
        cleared = self.store.put_model(1, 'deepseek', 'new-name', b'new-model-key', search_ciphertext=None)
        self.assertFalse(cleared['has_search_key'])
        self.assertIsNone(self.store.model(1)['search_ciphertext'])
        self.assertEqual(self.store.model(2)['search_ciphertext'], b'another-key')

    def test_keyless_edit_cannot_recreate_revoked_key_and_switching_search_clears_key(self):
        self.store.put_model(1, 'openai', 'first', b'first', search_ciphertext=b'search',
                             settings={'search_provider': 'brave'})
        saved = self.store.put_model(1, 'openai', 'second', b'first', expected_ciphertext=b'first',
                                     settings={'search_provider': 'tavily'})
        self.assertFalse(saved['has_search_key'])
        self.assertIsNone(self.store.put_model(1, 'openai', 'third', b'old', expected_ciphertext=b'old'))
        self.store.delete_model(1)
        self.assertIsNone(self.store.put_model(1, 'openai', 'third', b'first', expected_ciphertext=b'first'))

    def test_usage_counts_successes_with_or_without_token_totals_and_expires_daily_rows(self):
        self.store.record_usage(1, 'openai', 'model-a', {'input_tokens': 11, 'output_tokens': 13})
        self.store.record_usage(1, 'openai', 'model-a', None)
        self.store.record_usage(2, 'openai', 'model-a', {'input_tokens': 30, 'output_tokens': 40})
        self.store.record_usage(1, 'openai', 'old', {'input_tokens': 1, 'output_tokens': 1})
        with self.store.connect() as conn:
            conn.execute("UPDATE chat_model_usage SET day = CURRENT_DATE - 90 WHERE model = 'old'")
        self.assertEqual(self.store.usage(1), [{'provider': 'openai', 'model': 'model-a', 'calls': 2,
                                                'reported_calls': 1, 'input_tokens': 11, 'output_tokens': 13}])
        self.assertEqual(self.store.usage(2)[0]['calls'], 1)
        self.store.purge()
        with self.store.connect() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM chat_model_usage WHERE model = 'old'").fetchone()['count'], 0)

    def test_attachments_preserve_original_contents_and_expire_with_links(self):
        first, second = self.store.upload(1, [('课程笔记.txt', b'plain'), ('empty.txt', b'')])
        foreign, = self.store.upload(2, [('foreign.txt', b'foreign')])
        ids = [second['id'], first['id']]
        self.assertEqual(self.store.attachments(1, ids), [second, first])
        self.assertEqual(self.store.visible_attachments(1, [second['id'], foreign['id'], first['id']]), [second, first])
        self.assertEqual(self.store.attachments(1, [first['id'].upper()]), [first])
        with self.assertRaises(MissingAttachment):
            self.store.attachments(1, ['invalid'])
        self.assertEqual(self.store.download(1, first['id']), ('课程笔记.txt', b'plain'))
        self.assertIsNone(self.store.download(2, first['id']))
        self.assertFalse(self.store.remove(2, first['id']))
        with self.assertRaises(MissingAttachment):
            self.store.associate(1, [first['id'], foreign['id']], 7)
        with self.store.connect() as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM chat_attachment_repositories').fetchone()['count'], 0)
        self.assertEqual(self.store.associate(1, ids, 7), [dict(second, repository_id=7), dict(first, repository_id=7)])
        self.store.associate(1, ids, 7)
        self.store.associate(1, [first['id']], 8)
        with self.store.connect() as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM chat_attachment_repositories').fetchone()['count'], 3)
            conn.execute("UPDATE chat_attachments SET expires_at = now() - interval '1 second' WHERE id = %s", (first['id'],))
        self.assertIsNone(self.store.download(1, first['id']))
        self.assertEqual(self.store.visible_attachments(1, ids), [second])
        with self.assertRaises(MissingAttachment):
            self.store.associate(1, ids, 9)
        self.assertEqual(self.store.purge(), 1)
        self.assertTrue(self.store.remove(1, second['id']))
        self.assertIsNone(self.store.download(1, second['id']))
        with self.store.connect() as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM chat_attachment_repositories').fetchone()['count'], 0)

    def test_draft_provenance_guards_current_and_previous_release_artifacts(self):
        new, = self.store.upload(1, [('new.md', b'new')], source_repository_ids=[9, 8, 8])
        old, = self.store.upload(1, [('old.md', b'old')])
        receipt = processing_receipt()
        receipt['tools'] = [{'type': 'draft_file', 'artifact': old}]
        receipt['_source_repositories'] = [9, 8]
        self.store.claim(1, str(uuid4()), 'fixture', receipt)
        self.store.migrate()

        for draft in (new, old):
            with self.subTest(draft=draft['name']):
                self.assertIsNone(self.store.download(1, draft['id']))
                self.assertIsNone(self.store.download(2, draft['id'], authorize=lambda _repo: True))
                access = {8, 9}
                self.assertEqual(self.store.download(1, draft['id'], authorize=access.__contains__)[0], draft['name'])
                access.remove(9)
                self.assertIsNone(self.store.download(1, draft['id'], authorize=access.__contains__))
                self.assertEqual(self.store.visible_attachments(1, [draft['id']], authorize=access.__contains__), [])
                with self.assertRaises(MissingAttachment):
                    self.store.associate(1, [draft['id']], 4, authorize=access.__contains__)

    def test_account_quota_applies_across_concurrent_uploads(self):
        barrier = Barrier(2)

        def upload():
            barrier.wait(timeout=10)
            try:
                return self.store.upload(1, [('file.txt', b'some')])
            except QuotaExceeded:
                return None

        with patch.multiple('chat.store', MAX_LIVE_FILES=2, MAX_LIVE_BYTES=4):
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(upload) for _ in range(2)]
                winners = [result for future in futures if (result := future.result()) is not None]
            self.assertEqual(len(winners), 1)
            self.store.upload(1, [('empty.txt', b'')])
            with self.assertRaises(QuotaExceeded):
                self.store.upload(1, [('another-empty.txt', b'')])
            self.store.upload(2, [('independent.txt', b'some')])
            self.store.remove(1, winners[0][0]['id'])
            self.store.upload(1, [('replacement.txt', b'some')])

    def test_global_quota_includes_concurrent_accounts_and_unpurged_files(self):
        barrier = Barrier(2)

        def upload(user_id):
            barrier.wait(timeout=10)
            try:
                return self.store.upload(user_id, [('notes.txt', b'test')])
            except QuotaExceeded:
                return None

        with patch.multiple('chat.store', MAX_STORED_FILES=2, MAX_STORED_BYTES=4):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(upload, (1, 2)))
            self.assertEqual(sum(result is not None for result in results), 1)
            self.store.upload(3, [('empty.txt', b'')])
            with self.assertRaises(QuotaExceeded):
                self.store.upload(4, [('another-empty.txt', b'')])
            with self.store.connect() as conn:
                conn.execute("UPDATE chat_attachments SET expires_at = now() - interval '1 second'")
            with self.assertRaises(QuotaExceeded):
                self.store.upload(4, [('after-expiry.txt', b'test')])
            self.assertEqual(self.store.purge(), 2)
            self.assertEqual(len(self.store.upload(4, [('after-purge.txt', b'test')])), 1)

    def test_concurrent_retries_share_a_single_turn(self):
        barrier = Barrier(2)

        def claim():
            barrier.wait(timeout=10)
            return self.store.claim(1, 'same-request', 'first-fingerprint', processing_receipt())

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(claim) for _ in range(2)]
            (first, first_won), (second, second_won) = [future.result() for future in futures]
        self.assertNotEqual(first_won, second_won)
        self.assertEqual(first, second)
        existing, created = self.store.claim(1, 'same-request', 'different-fingerprint', processing_receipt())
        self.assertFalse(created)
        self.assertEqual(existing['fingerprint'], 'first-fingerprint')
        self.assertEqual(self.store.get_request(1, 'same-request'), existing)
        self.assertIsNone(self.store.get_request(2, 'same-request'))
        self.assertIsNone(self.store.get_turn(2, existing['receipt']['turn_id']))
        _, created = self.store.claim(2, 'same-request', 'first-fingerprint', processing_receipt())
        self.assertTrue(created)

    def test_conversation_fork_uses_read_only_prefix_and_preserves_original(self):
        origin = self.store.create_conversation(1, workspace_id=19)['id']
        first, second, third = (processing_receipt() for _ in range(3))
        for number, receipt in enumerate((first, second, third), 1):
            self.store.claim(1, str(number), 'f', receipt, conversation_id=origin, message=f'草稿 {number}')
            self.store.save_turn(1, dict(receipt, status='succeeded', reply=f'答复 {number}'))
        snapshot = self.store.get_conversation(1, origin)
        self.assertEqual(snapshot['title'], '草稿 1')
        self.assertEqual(self.store.conversations(2), [])
        with self.assertRaisesRegex(ConversationError, 'NOT_FOUND'):
            self.store.create_conversation(2, fork_from=origin, before_turn_id=second['turn_id'])
        fork = self.store.create_conversation(1, fork_from=origin, before_turn_id=second['turn_id'])
        fork_id = fork['id']
        self.assertEqual(fork['title'], '草稿 1（分支）')
        self.assertEqual(fork['workspace_id'], 19)
        inherited = self.store.get_conversation(1, fork_id)['turns']
        self.assertEqual(inherited, [dict(snapshot['turns'][0], inherited=True)])
        with self.assertRaisesRegex(ConversationError, 'NOT_FOUND'):
            self.store.claim(1, 'forked', 'f', processing_receipt(), conversation_id=fork_id, message='分支',
                             previous_turn_id=second['turn_id'])
        self.assertIsNone(self.store.get_request(1, 'forked'))
        self.store.claim(1, 'forked', 'f', processing_receipt(), conversation_id=fork_id, message='已编辑',
                         previous_turn_id=first['turn_id'])
        self.assertEqual(self.store.get_conversation(1, origin), snapshot)
        self.assertEqual([item['message'] for item in self.store.get_conversation(1, fork_id)['turns']],
                         ['草稿 1', '已编辑'])

    def test_conversation_archive_and_duplicate_request_are_account_scoped(self):
        origin = self.store.create_conversation(1, '原始标题')['id']
        with self.assertRaisesRegex(ConversationError, 'NOT_FOUND'):
            self.store.update_conversation(2, origin, unread=True)
        receipt = processing_receipt()
        self.store.claim(1, 'first', 'f', receipt, conversation_id=origin, message='新消息')
        saved = self.store.update_conversation(1, origin, title='已重命名', unread=True, archived=True)
        self.assertTrue(saved['unread'])
        self.assertEqual(saved['title'], '已重命名')
        self.assertEqual(self.store.conversations(1), [])
        self.assertEqual(self.store.conversations(1, archived=True), [saved])
        row, claimed = self.store.claim(1, 'first', 'f', processing_receipt(),
                                        conversation_id=origin, message='新消息')
        self.assertFalse(claimed)
        self.assertEqual(row['receipt'], receipt)
        with self.assertRaisesRegex(ConversationError, 'CONVERSATION_ARCHIVED'):
            self.store.claim(1, 'new', 'f', processing_receipt(), conversation_id=origin, message='另一条消息')
        self.assertIsNone(self.store.get_request(1, 'new'))
        self.assertFalse(self.store.update_conversation(1, origin, archived=False)['archived'])
        self.assertEqual(len(self.store.get_conversation(1, origin)['turns']), 1)

    def test_workspace_changes_only_before_first_turn_and_is_captured_on_claim(self):
        conversation = self.store.create_conversation(1, workspace_id=19)['id']
        self.assertEqual(self.store.update_conversation(1, conversation, workspace_id=None)['workspace_id'], None)
        self.assertEqual(self.store.update_conversation(1, conversation, workspace_id=27)['workspace_id'], 27)
        row, claimed = self.store.claim(1, 'first', 'fixture', processing_receipt(), conversation_id=conversation,
                                       message='开始工作')
        self.assertTrue(claimed)
        self.assertEqual(row['workspace_id'], 27)
        with self.assertRaisesRegex(ConversationError, 'CONVERSATION_WORKSPACE_LOCKED'):
            self.store.update_conversation(1, conversation, workspace_id=19)
        self.assertEqual(self.store.update_conversation(1, conversation, unread=True)['workspace_id'], 27)

    def test_conversation_search_is_literal_bounded_and_private_across_archives(self):
        first = self.store.create_conversation(1, '办事流程', workspace_id=19)
        foreign = self.store.create_conversation(2, '同学纪要')
        for user, conversation in ((1, first), (2, foreign)):
            receipt = processing_receipt()
            self.store.claim(user, f'request-{user}', 'fixture', receipt, conversation_id=conversation['id'],
                             message='开始' * 100 + ' TEST_% ' + '尾' * 200)
            self.store.save_turn(user, dict(receipt, status='succeeded', reply='这里的回答是参加答辩'))
        self.store.update_conversation(1, first['id'], archived=True)
        result, = self.store.search_conversations(1, 'test_%')
        self.assertTrue(result['archived'])
        self.assertEqual(result['workspace_id'], 19)
        self.assertEqual(result['id'], first['id'])
        self.assertEqual(result['role'], 'user')
        self.assertIn(' TEST_% ', result['excerpt'])
        self.assertEqual(len(result['excerpt']), 162)
        self.assertEqual(self.store.search_conversations(1, '_%foo'), [])
        by_reply, = self.store.search_conversations(1, '参加答辩')
        self.assertEqual(by_reply['role'], 'assistant')
        self.assertEqual(by_reply['turn_id'], result['turn_id'])
        by_title, = self.store.search_conversations(1, '办事')
        self.assertIsNone(by_title['excerpt'])
        self.assertIsNone(by_title['turn_id'])
        self.assertEqual([item['id'] for item in self.store.search_conversations(2, 'test_%')], [foreign['id']])
        self.assertEqual(self.store.search_conversations(3, 'test_%'), [])

    def test_confirmation_is_exact_and_concurrently_consumed_once(self):
        receipt = processing_receipt()
        turn_id = receipt['turn_id']
        self.store.claim(1, 'confirm-request', 'f', receipt)
        pending = {'name': 'course-notes'}
        self.store.save_turn(1, dict(receipt, status='needs_confirmation'), pending)
        self.assertIsNone(self.store.claim_confirmation(2, turn_id, 'course-notes'))
        self.assertIsNone(self.store.claim_confirmation(1, turn_id, 'Course-notes'))
        barrier = Barrier(2)

        def confirm():
            barrier.wait(timeout=10)
            return self.store.claim_confirmation(1, turn_id, 'course-notes')

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(confirm) for _ in range(2)]
            winners = [result for future in futures if (result := future.result()) is not None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(winners[0]['pending'], pending)
        self.assertEqual(winners[0]['receipt']['status'], 'processing')
        self.assertIsNone(self.store.get_turn(1, turn_id)['pending'])
        self.store.save_turn(1, dict(receipt, status='succeeded'))
        self.assertIsNone(self.store.claim_confirmation(1, turn_id, 'course-notes'))

    def test_expired_confirmations_cannot_execute_and_drop_the_pending_action(self):
        for index in range(2):
            receipt = processing_receipt()
            self.store.claim(1, 'confirm-' + str(index), 'f', receipt)
            self.store.save_turn(1, dict(receipt, status='needs_confirmation'), {'name': 'course-notes'})
        with self.store.connect() as conn:
            conn.execute("UPDATE chat_turns SET updated_at = now() - interval '16 minutes'")
        self.assertIsNone(self.store.claim_confirmation(1, receipt['turn_id'], 'course-notes'))
        self.assertEqual(self.store.get_turn(1, receipt['turn_id'])['receipt']['status'], 'failed')
        self.assertEqual(self.store.purge(), 0)
        with self.store.connect() as conn:
            rows = conn.execute('SELECT receipt, pending FROM chat_turns').fetchall()
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIsNone(row['pending'])
            self.assertEqual(row['receipt']['status'], 'failed')

    def test_abandoned_turn_keeps_checkpoint_and_disallows_late_updates(self):
        receipt = processing_receipt()
        turn_id = receipt['turn_id']
        self.store.claim(1, 'interrupted-request', 'f', receipt)
        actions = [{'type': 'create_private_repository', 'status': 'succeeded', 'repository_id': 10}]
        self.store.save_turn(1, dict(receipt, actions=actions))
        with self.store.connect() as conn:
            conn.execute("UPDATE chat_turns SET updated_at = now() - interval '6 minutes' WHERE id = %s", (turn_id,))
        with self.assertRaises(StaleTurn):
            self.store.save_turn(1, dict(receipt, status='succeeded'))
        existing, created = self.store.claim(1, 'interrupted-request', 'f', processing_receipt())
        self.assertFalse(created)
        self.assertEqual(existing['receipt']['status'], 'unknown')
        self.assertEqual(existing['receipt']['actions'], actions)
        with self.assertRaises(StaleTurn):
            self.store.save_turn(1, dict(receipt, status='succeeded'))


if __name__ == '__main__':
    unittest.main()
