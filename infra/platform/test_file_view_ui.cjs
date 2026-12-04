const {test} = require('node:test');
const assert = require('node:assert/strict');
const {
  DOCUMENT_EXTENSIONS, DOCUMENT_LABELS, IMAGE_EXTENSIONS, extension, encodePath, supportsNativeEdit,
  supportsImagePreview, clampImageZoom, normalizeRotation,
  parseFileContext, parseBranch, officeEditorUrl, repositoryFilesUrl, showOffice, addDocumentActions,
} = require('./gitea-custom/public/assets/luojia-file-view.js');

test('recognizes every editable document format regardless of case', () => {
  assert.equal(DOCUMENT_EXTENSIONS.has(extension('答辩.PPTX')), true);
  assert.equal(DOCUMENT_EXTENSIONS.has(extension('报告.docx')), true);
  assert.equal(DOCUMENT_EXTENSIONS.has(extension('论文.PDF')), true);
  assert.equal(DOCUMENT_EXTENSIONS.has(extension('旧格式.doc')), false);
  assert.equal(extension('无扩展名'), '');
});

test('never sends binary documents to the native text editor', () => {
  assert.equal(supportsNativeEdit('报告.docx'), false);
  assert.equal(supportsNativeEdit('数据.XLSX'), false);
  assert.equal(supportsNativeEdit('答辩.pptx'), false);
  assert.equal(supportsNativeEdit('论文.pdf'), false);
  assert.equal(supportsNativeEdit('README.md'), true);
});

test('recognizes common photo formats and keeps transformations bounded', () => {
  for (const name of ['照片.JPG', '截图.png', '海报.webp', '动画.gif', '扫描.bmp']) {
    assert.equal(IMAGE_EXTENSIONS.has(extension(name)), true, name);
    assert.equal(supportsImagePreview(name), true, name);
  }
  assert.equal(supportsImagePreview('矢量.svg'), false);
  assert.equal(clampImageZoom(0), 1);
  assert.equal(clampImageZoom(0.1), 0.25);
  assert.equal(clampImageZoom(5), 4);
  assert.equal(normalizeRotation(-90), 270);
  assert.equal(normalizeRotation(450), 90);
});

test('encodes each file path component without losing directories', () => {
  assert.equal(encodePath('课程 资料/第一讲/答辩#.pdf'),
    '%E8%AF%BE%E7%A8%8B%20%E8%B5%84%E6%96%99/%E7%AC%AC%E4%B8%80%E8%AE%B2/%E7%AD%94%E8%BE%A9%23.pdf');
});

test('pins the media URL to the commit represented by the file page', () => {
  const doc = {
    defaultView: {
      location: {href: 'https://example.edu/git/alice/course/src/branch/main/docs/demo.pdf'},
      config: {appSubUrl: '/git'},
    },
    querySelector(selector) {
      if (selector.includes('/src/commit/')) {
        return {href: 'https://example.edu/git/alice/course/src/commit/abc123/docs/%E7%AD%94%E8%BE%A9%20%E6%9D%90%E6%96%99.pdf'};
      }
      return null;
    },
  };
  assert.deepEqual(parseFileContext(doc), {
    owner: 'alice', repo: 'course', commit: 'abc123', path: 'docs/答辩 材料.pdf',
    mediaUrl: '/git/api/v1/repos/alice/course/media/docs/%E7%AD%94%E8%BE%A9%20%E6%9D%90%E6%96%99.pdf?ref=abc123',
  });
});

test('ignores pages without an immutable file permalink', () => {
  const doc = {querySelector: () => null};
  assert.equal(parseFileContext(doc), null);
});

test('uses the native branch breadcrumb for Office saves', () => {
  const doc = {
    defaultView: {location: {href: 'https://example.edu/git/alice/course/src/branch/feature/docs/课件/答辩.pptx'}},
    querySelector(selector) {
      if (selector.includes('/src/branch/')) {
        return {href: 'https://example.edu/git/alice/course/src/branch/feature/docs'};
      }
      return null;
    },
  };
  assert.equal(parseBranch(doc), 'feature/docs');
  assert.equal(parseBranch({querySelector: () => null}), null);
});

test('builds a deterministic Office entry without a browser API lookup', () => {
  const url = officeEditorUrl('/git', {
    owner: 'alice', repo: 'course', path: '课件/答辩 v2.pptx',
  }, 'feature/docs');
  const parsed = new URL(url, 'https://example.edu');
  assert.equal(parsed.pathname, '/git/platform/office/editor');
  assert.deepEqual(Object.fromEntries(parsed.searchParams), {
    owner: 'alice', repo: 'course', branch: 'feature/docs', path: '课件/答辩 v2.pptx',
    embed: '1',
  });
  assert.equal(url.includes('/api/v1/repos/'), false);
});

test('builds a return link to the current repository directory', () => {
  assert.equal(repositoryFilesUrl('/git', {
    owner: 'alice', repo: 'course', path: '课程 资料/论文.pdf',
  }, 'feature/docs'),
  '/git/alice/course/src/branch/feature%2Fdocs/%E8%AF%BE%E7%A8%8B%20%E8%B5%84%E6%96%99');
});

test('labels every editable document format for the inline repository viewer', () => {
  assert.deepEqual(DOCUMENT_LABELS.docx, ['W', 'Word 文档']);
  assert.deepEqual(DOCUMENT_LABELS.xlsx, ['X', 'Excel 表格']);
  assert.deepEqual(DOCUMENT_LABELS.pptx, ['P', 'PowerPoint 演示文稿']);
  assert.deepEqual(DOCUMENT_LABELS.pdf, ['PDF', 'PDF 文档']);
});

test('renders the Office editor as an iframe inside the current file view', () => {
  function node(tag) {
    return {
      tag, children: [], dataset: {}, attributes: {}, className: '', textContent: '',
      append(...children) { this.children.push(...children); },
      replaceChildren(...children) { this.children = children; },
      setAttribute(name, value) { this.attributes[name] = value; },
      addEventListener(name, handler) { this[`on${name}`] = handler; },
    };
  }
  const view = node('div');
  const doc = {
    defaultView: {
      location: {href: 'https://example.edu/alice/course/src/branch/main/docs/report.docx'},
      config: {appSubUrl: ''},
    },
    createElement: node,
    querySelector(selector) {
      if (selector.includes('/src/branch/')) {
        return {href: 'https://example.edu/alice/course/src/branch/main'};
      }
      if (selector === '.file-view-container .file-view') return view;
      return null;
    },
  };
  const shell = showOffice(doc, {
    owner: 'alice', repo: 'course', path: 'docs/report.docx', commit: 'abc', mediaUrl: '/media',
  });
  assert.equal(view.children[0], shell);
  assert.match(shell.className, /lj-office-inline/);
  const toolbar = shell.children[0];
  const back = toolbar.children[0];
  assert.equal(back.textContent, '← 返回文件列表');
  assert.equal(back.href, '/alice/course/src/branch/main/docs');
  const frame = shell.children[1];
  assert.equal(frame.tag, 'iframe');
  assert.equal(frame.className, 'lj-office-inline-frame');
  assert.equal(frame.attributes.allow, 'clipboard-read; clipboard-write');
  const parsed = new URL(frame.src, 'https://example.edu');
  assert.equal(parsed.pathname, '/platform/office/editor');
  assert.equal(parsed.searchParams.get('embed'), '1');
  assert.equal(parsed.searchParams.get('path'), 'docs/report.docx');
});

test('keeps common document actions visible and moves native actions under More', () => {
  function node(tag) {
    const value = {
      tag, children: [], dataset: {}, attributes: {}, className: '', textContent: '', href: '',
      append(...children) { this.children.push(...children); },
      replaceChildren(...children) { this.children = children; },
      setAttribute(name, content) { this.attributes[name] = content; },
      addEventListener(name, handler) { this[`on${name}`] = handler; },
    };
    value.classList = {add(name) { value.className += `${value.className ? ' ' : ''}${name}`; }};
    return value;
  }
  const actions = node('div');
  const raw = node('a'); raw.href = '/alice/course/raw/branch/main/report.pdf';
  const history = node('a'); history.href = '/alice/course/commits/branch/main/report.pdf';
  const edit = node('a'); edit.href = '/alice/course/_edit/main/report.pdf';
  actions.children = [raw, history, edit];
  actions.querySelector = (selector) => selector.includes('/commits/') ? history : null;
  const doc = {
    defaultView: {location: {href: 'https://example.edu/alice/course/src/branch/main/report.pdf'}},
    createElement: node,
    querySelector(selector) {
      if (selector.includes('/src/branch/')) return {href: '/alice/course/src/branch/main'};
      if (selector === '.file-header .file-actions') return actions;
      return null;
    },
  };

  addDocumentActions(doc, {
    owner: 'alice', repo: 'course', path: 'report.pdf', mediaUrl: '/api/media/report.pdf',
  });

  assert.match(actions.className, /lj-document-actions/);
  assert.deepEqual(actions.children.slice(0, 3).map((item) => item.textContent),
    ['查看与编辑', '下载', '历史']);
  const more = actions.children[3];
  assert.equal(more.tag, 'details');
  assert.equal(more.children[0].textContent, '更多');
  assert.deepEqual(more.children[1].children, [raw, history, edit]);
});
