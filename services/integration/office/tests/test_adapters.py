import base64
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from office.adapters import DocumentServerAdapter, GiteaOfficeAdapter, HttpResponse
from office.core import MAX_FILE_BYTES, OfficeBoundaryError, verify_jwt


class FakeTransport:
    def __init__(self):
        self.calls = []
        self.responses = []

    def queue(self, status, body=b'{}', headers=None):
        self.responses.append(HttpResponse(status, headers or {'Content-Type': 'application/json'}, body))

    def __call__(self, method, url, headers, body, max_bytes):
        self.calls.append((method, url, headers, body, max_bytes))
        return self.responses.pop(0)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.transport = FakeTransport()
        self.client = GiteaOfficeAdapter('https://code.example.edu', 't' * 40,
                                          transport=self.transport)
        self.repo = {'id': 7, 'name': 'course', 'owner': {'login': 'alice'},
                     'permissions': {'pull': True, 'push': True}}

    def test_metadata_uses_fixed_origin_encoded_path_and_ref(self):
        metadata = {'type': 'file', 'path': '课件/答辩.pptx', 'sha': 'a' * 40,
                    'size': 130, 'lfs_size': 500}
        self.transport.queue(200, json.dumps(metadata).encode())
        self.assertEqual(self.client.file_metadata(self.repo, 'feature/docs', metadata['path']), metadata)
        method, url, headers, body, limit = self.transport.calls[0]
        parsed = urlsplit(url)
        self.assertEqual(method, 'GET')
        self.assertEqual(parsed.netloc, 'code.example.edu')
        self.assertIn('%E8%AF%BE%E4%BB%B6/%E7%AD%94%E8%BE%A9.pptx', parsed.path)
        self.assertEqual(parse_qs(parsed.query), {'ref': ['feature/docs']})
        self.assertEqual(headers['Authorization'], 'Bearer ' + 't' * 40)
        self.assertIsNone(body)

    def test_media_returns_lfs_content_not_pointer(self):
        raw = b'actual office binary'
        self.transport.queue(200, raw, {'Content-Type': 'application/octet-stream'})
        self.assertEqual(self.client.download_file(self.repo, 'a' * 40, '课件/答辩.pptx'), raw)
        self.assertIn('/media/', self.transport.calls[0][1])
        self.assertEqual(self.transport.calls[0][4], MAX_FILE_BYTES)

    def test_update_sends_branch_expected_sha_and_normalizes_new_blob(self):
        self.transport.queue(200, json.dumps({'content': {'sha': 'b' * 40},
                                              'commit': {'sha': 'c' * 40}}).encode())
        result = self.client.update_file(self.repo, 'main', '课件/答辩.pptx', b'new bytes',
                                         expected_blob_sha='a' * 40, message='docs: save')
        self.assertEqual(result, {'sha': 'b' * 40})
        method, _, _, raw, _ = self.transport.calls[0]
        payload = json.loads(raw)
        self.assertEqual(method, 'PUT')
        self.assertEqual(payload['sha'], 'a' * 40)
        self.assertEqual(payload['branch'], 'main')
        self.assertEqual(base64.b64decode(payload['content']), b'new bytes')

    def test_lfs_create_commits_attributes_then_original_content(self):
        client = GiteaOfficeAdapter('https://code.example.edu', 't' * 40,
            transport=self.transport)
        self.transport.queue(404)
        self.transport.queue(201, json.dumps({'content': {'sha': 'd' * 40}}).encode())
        self.transport.queue(201, json.dumps({'content': {'sha': 'b' * 40}}).encode())
        result = client.create_lfs_file(self.repo, 'main', '课件/答辩.pptx', b'new',
                                        message='docs: upload')
        self.assertEqual(result, {'sha': 'b' * 40})
        attrs_payload = json.loads(self.transport.calls[1][3])
        attrs = base64.b64decode(attrs_payload['content']).decode()
        self.assertIn('"课件/答辩.pptx" filter=lfs', attrs)
        committed = base64.b64decode(json.loads(self.transport.calls[2][3])['content'])
        self.assertEqual(committed, b'new')

    def test_gitea_error_body_is_never_returned(self):
        self.transport.queue(403, b'{"message":"private detail"}')
        with self.assertRaisesRegex(OfficeBoundaryError, 'REPOSITORY_NOT_FOUND'):
            self.client.repository(7)

    def test_document_server_is_exact_origin_and_bounded(self):
        transport = FakeTransport()
        transport.queue(200, b'edited')
        client = DocumentServerAdapter('https://office.example.edu', transport=transport)
        self.assertEqual(client.download_edited('https://office.example.edu/cache/file.docx?sig=x'), b'edited')
        self.assertEqual(transport.calls[0][4], MAX_FILE_BYTES)
        with self.assertRaisesRegex(OfficeBoundaryError, 'UNSAFE_DOCUMENT_URL'):
            client.download_edited('https://office.example.edu.attacker.invalid/file.docx')


    def test_force_save_sends_signed_fixed_origin_command(self):
        key, request_id, secret = 'a' * 64, 'snapshot-request', b'j' * 32
        self.transport.queue(200, json.dumps({'key': key, 'error': 0}).encode())
        self.transport.queue(200, b'{"error":4}')
        client = DocumentServerAdapter('https://office.example.edu', transport=self.transport)
        self.assertTrue(client.force_save(key, request_id, secret))
        method, url, _, raw, _ = self.transport.calls[0]
        self.assertEqual(method, 'POST')
        target = urlsplit(url)
        self.assertEqual((target.netloc, target.path),
                         ('office.example.edu', '/coauthoring/CommandService.ashx'))
        self.assertEqual(parse_qs(target.query), {'shardkey': [key]})
        payload = json.loads(raw)
        signed = verify_jwt(payload.pop('token'), secret)
        self.assertEqual(payload, {'c': 'forcesave', 'key': key, 'userdata': request_id})
        self.assertEqual(signed['userdata'], request_id)
        self.assertEqual(signed['operation'], 'command')
        self.assertFalse(client.force_save(key, request_id, secret))


if __name__ == '__main__':
    unittest.main()
