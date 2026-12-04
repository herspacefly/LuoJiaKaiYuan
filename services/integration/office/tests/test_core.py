import copy
import time
import unittest

from office.core import (CallbackAction, MAX_FILE_BYTES, OfficeBoundaryError,
                         OfficeTarget, build_editor_config, parse_callback,
                         sign_jwt, validate_document_server_url,
                         validate_storage_origin)


SECRET = b's' * 32


class OfficeCoreTests(unittest.TestCase):
    def target(self, **changes):
        values = dict(repository_id=7, branch='main', path='课件/答辩.PPTX',
                      blob_sha='a' * 40, size=MAX_FILE_BYTES)
        values.update(changes)
        return OfficeTarget(**values)

    def test_exact_100mb_and_supported_types(self):
        self.assertEqual(self.target().size, 100_000_000)
        self.assertEqual(self.target(path='课件/答辩.pdf').extension, 'pdf')
        with self.assertRaisesRegex(OfficeBoundaryError, 'FILE_TOO_LARGE'):
            self.target(size=100_000_001)
        with self.assertRaisesRegex(OfficeBoundaryError, 'UNSUPPORTED_FILE_TYPE'):
            self.target(path='课件/答辩.txt')

    def test_path_branch_and_sha_are_not_freeform(self):
        for path in ('../secret.docx', '/root.docx', 'a//b.docx', 'a\\b.docx'):
            with self.subTest(path=path), self.assertRaises(OfficeBoundaryError):
                self.target(path=path)
        for branch in ('-main', 'refs/heads/main.lock', 'main..old', 'bad branch'):
            with self.subTest(branch=branch), self.assertRaises(OfficeBoundaryError):
                self.target(branch=branch)
        with self.assertRaisesRegex(OfficeBoundaryError, 'INVALID_BLOB_SHA'):
            self.target(blob_sha='not-a-sha')

    def test_document_key_changes_with_the_git_version(self):
        before = self.target(blob_sha='a' * 40).document_key
        after = self.target(blob_sha='b' * 40).document_key
        self.assertNotEqual(before, after)
        self.assertEqual(len(before), 64)

    def test_editor_config_is_simple_signed_and_version_pinned(self):
        expiry = int(time.time()) + 600
        config = build_editor_config(self.target(), title='答辩.PPTX', user_id=9,
            user_name='珞珈同学', session_id='A' * 32, read_capability='B' * 32,
            public_origin='https://code.example.edu', jwt_secret=SECRET, expires=expiry)
        self.assertEqual(config['documentType'], 'slide')
        self.assertEqual(config['document']['key'], self.target().document_key)
        self.assertTrue(config['document']['url'].startswith('https://code.example.edu/platform/api/v1/office/file/'))
        self.assertNotIn('token=', config['document']['url'])
        self.assertFalse(config['document']['permissions']['chat'])
        self.assertFalse(config['document']['permissions']['review'])
        self.assertTrue(config['editorConfig']['customization']['autosave'])
        self.assertTrue(config['editorConfig']['customization']['compactHeader'])
        self.assertTrue(config['editorConfig']['customization']['hideRightMenu'])
        self.assertEqual(config['height'], '100%')
        self.assertEqual(config['width'], '100%')
        self.assertIn('token', config)

    def test_pdf_config_enables_only_pdf_annotation_and_form_tools(self):
        expiry = int(time.time()) + 600
        config = build_editor_config(self.target(path='资料/论文.pdf'), title='论文.pdf',
            user_id=9, user_name='珞珈同学', session_id='A' * 32,
            read_capability='B' * 32, public_origin='https://code.example.edu',
            jwt_secret=SECRET, expires=expiry)
        self.assertEqual(config['documentType'], 'pdf')
        self.assertEqual(config['document']['fileType'], 'pdf')
        self.assertTrue(config['document']['permissions']['edit'])
        self.assertTrue(config['document']['permissions']['comment'])
        self.assertTrue(config['document']['permissions']['fillForms'])

        readonly = build_editor_config(self.target(path='资料/论文.pdf'), title='论文.pdf',
            user_id=9, user_name='珞珈同学', session_id='C' * 32,
            read_capability='D' * 32, public_origin='https://code.example.edu',
            jwt_secret=SECRET, expires=expiry, editable=False)
        self.assertEqual(readonly['editorConfig']['mode'], 'view')
        self.assertFalse(readonly['document']['permissions']['edit'])
        self.assertFalse(readonly['document']['permissions']['comment'])
        self.assertFalse(readonly['document']['permissions']['fillForms'])

    def test_editor_config_can_use_a_narrow_internal_storage_origin(self):
        expiry = int(time.time()) + 600
        config = build_editor_config(self.target(), title='答辩.PPTX', user_id=9,
            user_name='珞珈同学', session_id='A' * 32, read_capability='B' * 32,
            public_origin='https://code.example.edu', storage_origin='http://caddy:8081',
            jwt_secret=SECRET, expires=expiry)
        self.assertTrue(config['document']['url'].startswith(
            'http://caddy:8081/platform/api/v1/office/file/'))
        self.assertTrue(config['editorConfig']['callbackUrl'].startswith(
            'http://caddy:8081/platform/api/v1/office/callback/'))
        self.assertEqual(validate_storage_origin('http://caddy:8081'), 'http://caddy:8081')
        for origin in ('http://127.0.0.1:8081', 'http://localhost:8081',
                       'http://caddy.example:8081', 'http://caddy',
                       'http://user@caddy:8081'):
            with self.subTest(origin=origin), self.assertRaisesRegex(
                    OfficeBoundaryError, 'INVALID_STORAGE_ORIGIN'):
                validate_storage_origin(origin)

    def callback(self, status=2, url='https://office.example.edu/cache/edited.pptx'):
        body = {'key': self.target().document_key, 'status': status}
        if status in (2, 3, 6, 7):
            body['url'] = url
        signed = {**body, 'exp': 2_000}
        body['token'] = sign_jwt(signed, SECRET)
        return body

    def test_final_and_force_save_are_distinct(self):
        action, url, status = parse_callback(self.callback(2), expected_key=self.target().document_key,
            jwt_secret=SECRET, document_server_origin='https://office.example.edu', clock=lambda: 1_000)
        self.assertEqual((action, url, status),
                         (CallbackAction.SAVE_FINAL, 'https://office.example.edu/cache/edited.pptx', 2))
        action, _, status = parse_callback(self.callback(6), expected_key=self.target().document_key,
            jwt_secret=SECRET, document_server_origin='https://office.example.edu', clock=lambda: 1_000)
        self.assertEqual((action, status), (CallbackAction.SAVE_FORCE, 6))

    def test_no_change_callback_needs_no_download_url(self):
        action, url, status = parse_callback(self.callback(4), expected_key=self.target().document_key,
            jwt_secret=SECRET, document_server_origin='https://office.example.edu', clock=lambda: 1_000)
        self.assertEqual((action, url, status), (CallbackAction.ACK, None, 4))

    def test_official_outbox_shape_without_exp_is_accepted(self):
        payload = {'payload': {'key': self.target().document_key, 'status': 4},
                   'operation': 'callback'}
        body = {'key': self.target().document_key, 'status': 4}
        action, url, status = parse_callback(body, expected_key=self.target().document_key,
            jwt_secret=SECRET, document_server_origin='https://office.example.edu',
            authorization_token=sign_jwt(payload, SECRET), clock=lambda: 1_000)
        self.assertEqual((action, url, status), (CallbackAction.ACK, None, 4))

    def test_real_force_save_metadata_is_accepted_but_type_checked(self):
        payload = {'key': self.target().document_key, 'status': 6,
                   'url': 'https://office.example.edu/cache/edited.pptx',
                   'changesurl': 'https://office.example.edu/cache/changes.zip',
                   'encrypted': False, 'filetype': 'pptx', 'forcesavetype': 1,
                   'lastsave': '2026-11-27T03:11:29.000Z', 'notmodified': False,
                   'users': ['9']}
        claims = {'payload': payload, 'operation': 'callback'}
        body = {**payload, 'token': sign_jwt(claims, SECRET)}
        action, url, status = parse_callback(body,
            expected_key=self.target().document_key, jwt_secret=SECRET,
            document_server_origin='https://office.example.edu', clock=lambda: 1_000)
        self.assertEqual((action, url, status),
                         (CallbackAction.SAVE_FORCE,
                          'https://office.example.edu/cache/edited.pptx', 6))
        for field, value in (('lastsave', 'bad\nvalue'), ('notmodified', 'false'),
                             ('encrypted', 'false')):
            with self.subTest(field=field), self.assertRaisesRegex(
                    OfficeBoundaryError, 'INVALID_CALLBACK'):
                invalid = {**payload, field: value}
                parse_callback({**invalid, 'token': sign_jwt(
                    {'payload': invalid, 'operation': 'callback'}, SECRET)},
                    expected_key=self.target().document_key, jwt_secret=SECRET,
                    document_server_origin='https://office.example.edu', clock=lambda: 1_000)

    def test_token_only_outbox_body_uses_signed_payload(self):
        claims = {'payload': {'key': self.target().document_key, 'status': 2,
                              'url': 'https://office.example.edu/cache/edited.pptx'},
                  'operation': 'callback'}
        body = {'token': sign_jwt(claims, SECRET)}
        action, url, status = parse_callback(body, expected_key=self.target().document_key,
            jwt_secret=SECRET, document_server_origin='https://office.example.edu', clock=lambda: 1_000)
        self.assertEqual((action, url, status),
                         (CallbackAction.SAVE_FINAL, 'https://office.example.edu/cache/edited.pptx', 2))

    def test_callback_tampering_wrong_key_and_save_errors_fail_closed(self):
        body = self.callback(2)
        body['url'] = 'https://attacker.example/steal'
        with self.assertRaisesRegex(OfficeBoundaryError, 'CALLBACK_SIGNATURE_MISMATCH'):
            parse_callback(body, expected_key=self.target().document_key, jwt_secret=SECRET,
                           document_server_origin='https://office.example.edu', clock=lambda: 1_000)
        with self.assertRaisesRegex(OfficeBoundaryError, 'DOCUMENT_KEY_MISMATCH'):
            parse_callback(self.callback(2), expected_key='f' * 64, jwt_secret=SECRET,
                           document_server_origin='https://office.example.edu', clock=lambda: 1_000)
        with self.assertRaisesRegex(OfficeBoundaryError, 'DOCUMENT_SERVER_SAVE_FAILED'):
            parse_callback(self.callback(7), expected_key=self.target().document_key, jwt_secret=SECRET,
                           document_server_origin='https://office.example.edu', clock=lambda: 1_000)

    def test_document_download_must_stay_on_the_configured_origin(self):
        self.assertEqual(validate_document_server_url(
            'https://office.example.edu/cache/file.docx?sig=opaque', 'https://office.example.edu'),
            'https://office.example.edu/cache/file.docx?sig=opaque')
        for value in ('http://office.example.edu/cache/file.docx',
                      'https://office.example.edu.attacker.invalid/file.docx',
                      'https://user@office.example.edu/file.docx'):
            with self.subTest(value=value), self.assertRaisesRegex(OfficeBoundaryError, 'UNSAFE_DOCUMENT_URL'):
                validate_document_server_url(value, 'https://office.example.edu')


if __name__ == '__main__':
    unittest.main()
