"""Verify content tools and their receipt/data boundaries."""
from copy import deepcopy
from io import BytesIO
import unittest
from unittest.mock import Mock
from zipfile import ZipFile

from c03.app import BoundaryError
from chat.agent import Agent
from chat.attachments import CHUNK, MAX_TEXT, extract_text

FILE_ID = '459a87d2-5355-4eba-8cbf-cf7eb27f4454'
OTHER_ID = '89063f05-6a1a-4951-a3ec-bb0887c33341'
URL = 'https://public.example/manual'
TEXT = '项目节点包括开题和答辩。'


def zip_data(entries):
    raw = BytesIO()
    with ZipFile(raw, 'w') as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return raw.getvalue()


class AttachmentContentTests(unittest.TestCase):
    def test_text_chunk_and_chinese_encoding(self):
        data = ('中' * (CHUNK + 3)).encode('gb18030')
        result = extract_text('笔记.txt', data, 0)
        self.assertEqual(result['content'], '中' * CHUNK)
        self.assertEqual(result['next_offset'], CHUNK)
        self.assertEqual(extract_text('笔记.txt', data, CHUNK)['content'], '中' * 3)

    def test_docx_and_spreadsheet_actual_contents(self):
        doc = zip_data({'word/document.xml': '<doc><p><t>标题</t><t>一</t></p><p><t>正文</t></p></doc>'})
        self.assertEqual(extract_text('计划.docx', doc, 0)['content'], '标题一\n正文')
        xlsx = zip_data({'xl/sharedStrings.xml': '<sst><si><t>班级</t></si></sst>',
                         'xl/worksheets/sheet1.xml': '<sheet><row><c t="s"><v>0</v></c><c><v>22</v></c></row></sheet>'})
        self.assertEqual(extract_text('列表.xlsx', xlsx, 0)['content'], '班级\t22')

    def test_excel_repeated_shared_cell_content_is_bounded(self):
        entries = {'xl/sharedStrings.xml': '<sst><si><t>' + 'A' * (MAX_TEXT // 2) + '</t></si></sst>',
                   'xl/worksheets/sheet1.xml': '<sheet><row>' + '<c t="s"><v>0</v></c>' * 500 + '</row></sheet>'}
        result = extract_text('staged.xlsx', zip_data(entries), (MAX_TEXT - 2))
        self.assertEqual(result['content'], 'AA')
        self.assertTrue(result['content_truncated'])

    def test_rejects_dtd_deep_xml_and_binary_files(self):
        dtd = zip_data({'word/document.xml': '<!DOCTYPE d [<!ENTITY x "example">]><d>&x;</d>'})
        with self.assertRaisesRegex(BoundaryError, 'ATTACHMENT_UNSUPPORTED'):
            extract_text('unsafe.docx', dtd, 0)
        too_deep = zip_data({'word/document.xml': '<d>' * 66 + '</d>' * 66})
        with self.assertRaisesRegex(BoundaryError, 'ATTACHMENT_CONTENT_TOO_LARGE'):
            extract_text('oversized.docx', too_deep, 0)
        with self.assertRaisesRegex(BoundaryError, 'ATTACHMENT_UNSUPPORTED'):
            extract_text('other.pdf', b'%PDF-1.7', 0)


class AgentTests(unittest.TestCase):
    def create(self, proposals, *, mode='auto', shared=()):
        self.runner = Mock()
        self.runner.receipt = {'tools': []}
        self.runner.user = {'id': 8}
        self.runner.store.download.return_value = ('notes.txt', TEXT.encode())
        self.web = Mock()
        self.web.url.side_effect = lambda url: url
        self.web.search.return_value = {'type': 'web_search', 'status': 'succeeded', 'summary': '找到网页。',
                                        'sources': [{'title': '公开资料', 'url': URL, 'snippet': '简介', 'excerpt': '全文节选'}]}
        self.web.fetch.return_value = {'type': 'web_fetch', 'status': 'succeeded', 'summary': '网页已读取。',
                                       'sources': [{'title': '公开资料', 'url': URL}], 'content': '页面正文'}
        self.model = Mock()
        self.requests = []
        proposals = iter(proposals)

        def completion(config, key, context, payload, **_):
            self.requests.append(deepcopy(payload))
            return next(proposals)

        self.model.propose.side_effect = completion
        return Agent(self.model, self.web, self.runner, config={}, key='model-fixture-key',
                     web_key='other-fixture-key', mode=mode, shared=set(shared))

    def test_reads_file_before_reply_and_persists_only_trace(self):
        agent = self.create([{'tool': {'type': 'read_attachment', 'attachment_id': FILE_ID}}, {'reply': '附件摘要'}],
                            shared=[FILE_ID])
        result = agent.run([], {'message': '请总结附件'}, {FILE_ID})
        self.assertEqual(result, {'reply': '附件摘要'})
        self.runner.store.download.assert_called_once_with(8, FILE_ID,
                                                           authorize=self.runner.authorize_attachment_source)
        self.assertEqual(self.requests[1]['observations'][0]['content'], TEXT)
        self.assertNotIn('content', self.runner.receipt['tools'][0])

    def test_draft_file_records_repository_sources_before_storage(self):
        draft = {'type': 'draft_file', 'name': 'report.md', 'content': TEXT}
        agent = self.create([{'tool': draft}, {'reply': '草稿已准备。'}])
        self.runner.receipt['_source_repositories'] = [61]
        self.runner.store.upload.return_value = [{'id': FILE_ID, 'name': draft['name']}]

        agent.run([], {'message': '把项目说明整理成文件'}, set())

        self.runner.store.upload.assert_called_once_with(
            8, [('report.md', TEXT.encode())], source_repository_ids=[61],
        )
        self.assertNotIn('source_repository_ids', self.runner.receipt['tools'][0]['artifact'])

    def test_autosearch_reads_only_discovered_urls_and_returns_citations(self):
        agent = self.create([{'tool': {'type': 'web_search', 'query': '武汉大学 校历'}},
                             {'tool': {'type': 'web_fetch', 'url': URL}},
                             {'reply': '有了时间依据'}])
        result = agent.run([], {'message': '查 武汉大学  校历'}, set())
        self.assertEqual(result, {'reply': '有了时间依据'})
        self.web.search.assert_called_once_with('other-fixture-key', '武汉大学 校历')
        self.web.fetch.assert_called_once_with('other-fixture-key', URL)
        self.assertEqual(self.requests[2]['observations'][1]['content'], '页面正文')
        self.assertEqual(self.runner.receipt['tools'][0]['sources'][0]['url'], URL)
        self.assertNotIn('excerpt', self.runner.receipt['tools'][0]['sources'][0])
        self.assertNotIn('content', self.runner.receipt['tools'][1])

    def test_manual_search_precedes_model_and_closed_means_no_network(self):
        agent = self.create([{'reply': '结果'}], mode='on')
        agent.run([], {'message': '武汉大学校历'}, set())
        self.assertEqual(self.requests[0]['observations'][0]['type'], 'web_search')
        closed = self.create([{'tool': {'type': 'web_search', 'query': '武汉大学校历'}}], mode='off')
        with self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
            closed.run([], {'message': '武汉大学校历'}, set())
        self.web.search.assert_not_called()

    def test_unshared_file_fetch_without_reference_and_secret_query_are_denied(self):
        agent = self.create([{'tool': {'type': 'read_attachment', 'attachment_id': OTHER_ID}},
                             {'tool': {'type': 'web_search', 'query': '附件的私有字串'}},
                             {'tool': {'type': 'web_fetch', 'url': URL}},
                             {'reply': '请补充信息'}], shared=[FILE_ID])
        agent.run([], {'message': '帮我总结这份材料'}, {FILE_ID})
        self.runner.store.download.assert_not_called()
        self.web.search.assert_not_called()
        self.web.fetch.assert_not_called()
        self.assertEqual([tool['code'] for tool in self.runner.receipt['tools']],
                         ['ATTACHMENT_NOT_SHARED', 'WEB_INVALID_QUERY', 'WEB_INVALID_URL'])

    def test_tool_plan_cannot_write_and_tool_loop_is_bounded(self):
        agent = self.create([{'tool': {'type': 'inspect_repository',
                                      'action': {'type': 'create_repository', 'name': 'private'}}}] * 5)
        with self.assertRaisesRegex(BoundaryError, 'AGENT_STEP_LIMIT'):
            agent.run([], {'message': '看仓库'}, set())
        self.runner.perform.assert_not_called()
        self.assertEqual(len(self.runner.receipt['tools']), 4)
        self.assertEqual(self.requests[-1]['available_tools'], [])

    def test_public_repository_search_uses_only_grounded_keywords(self):
        matching = {'type': 'search_public_repositories', 'query': 'vector database', 'match': 'readme', 'sort': 'stars'}
        agent = self.create([{'tool': {**matching, 'query': 'private file text'}},
                             {'tool': matching}, {'reply': '公开仓库结果'}])
        search = Mock()
        search.search.return_value = {'type': matching['type'], 'status': 'succeeded', 'summary': '发现公开项目。',
                                      'repositories': [], 'sources': []}
        agent.public_search = search
        agent.available.add(matching['type'])
        agent.run([], {'message': '找 GitHub 上 README 提到 vector database 的公开仓库'}, set())
        search.search.assert_called_once_with('vector database', match='readme', sort='stars')
        self.assertEqual(self.runner.receipt['tools'][0]['code'], 'PUBLIC_REPOSITORY_SEARCH_INVALID_QUERY')
        self.assertEqual(self.runner.receipt['tools'][1], search.search.return_value)


if __name__ == '__main__':
    unittest.main()
