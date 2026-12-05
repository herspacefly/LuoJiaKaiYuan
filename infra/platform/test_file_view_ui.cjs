const {test} = require('node:test');
const assert = require('node:assert/strict');
const {
  DOCUMENT_EXTENSIONS, DOCUMENT_LABELS, IMAGE_EXTENSIONS, extension, encodePath, supportsNativeEdit,
  supportsImagePreview, clampImageZoom, normalizeRotation,
  parseFileContext, parseBranch, officeEditorUrl, repositoryFilesUrl, showOffice, addDocumentActions, watchFileView,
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
    querySelectorAll(selector) {
      if (selector.includes('/src/commit/')) {
        return [{href: 'https://example.edu/git/alice/course/src/commit/abc123/docs/%E7%AD%94%E8%BE%A9%20%E6%9D%90%E6%96%99.pdf'}];
      }
      return [];
    },
  };
  assert.deepEqual(parseFileContext(doc), {
    owner: 'alice', repo: 'course', commit: 'abc123', path: 'docs/答辩 材料.pdf',
    mediaUrl: '/git/api/v1/repos/alice/course/media/docs/%E7%AD%94%E8%BE%A9%20%E6%9D%90%E6%96%99.pdf?ref=abc123',
  });
});

test('ignores pages without an immutable file permalink', () => {
  const doc = {
    querySelectorAll: () => [],
    defaultView: {location: {href: 'https://example.edu/'}},
  };
  assert.equal(parseFileContext(doc), null);
});

test('distinguishes the source URL from folders named src and commit', () => {
  const root = 'https://example.edu/git/alice/course';
  const filePath = 'src/commit/guide.pdf';
  const links = [
    {href: `${root}/raw/branch/main/${filePath}`},
    {href: `${root}/src/commit/abc123/${filePath}`},
  ];
  const doc = {
    defaultView: {location: {href: `${root}/src/branch/main/${filePath}`}, config: {appSubUrl: '/git'}},
    querySelectorAll: () => links,
  };
  assert.deepEqual(parseFileContext(doc), {
    owner: 'alice', repo: 'course', commit: 'abc123', path: filePath,
    mediaUrl: '/git/api/v1/repos/alice/course/media/src/commit/guide.pdf?ref=abc123',
  });
});

test('uses the native branch breadcrumb for Office saves', () => {
  const doc = {
    defaultView: {
      location: {href: 'https://example.edu/git/alice/course/src/branch/feature/src/docs/课件/答辩.pptx'},
      config: {appSubUrl: '/git'},
    },
    querySelector(selector) {
      if (selector.includes('/src/branch/')) {
        return {href: 'https://example.edu/git/alice/course/src/branch/feature/src/docs'};
      }
      return null;
    },
  };
  assert.equal(parseBranch(doc), 'feature/src/docs');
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
  '/git/alice/course/src/branch/feature/docs/%E8%AF%BE%E7%A8%8B%20%E8%B5%84%E6%96%99');
});

test('labels every editable document format for the inline repository viewer', () => {
  assert.deepEqual(DOCUMENT_LABELS.docx, ['W', 'Word 文档']);
  assert.deepEqual(DOCUMENT_LABELS.xlsx, ['X', 'Excel 表格']);
  assert.deepEqual(DOCUMENT_LABELS.pptx, ['P', 'PowerPoint 演示文稿']);
  assert.deepEqual(DOCUMENT_LABELS.pdf, ['PDF', 'PDF 文档']);
});

test('renders the Office editor and saves before enabling the commit form', async () => {
  function node(tag) {
    return {
      tag, children: [], dataset: {}, attributes: {}, className: '', textContent: '',
      append(...children) {
        for (const child of children) child.parent = this;
        this.children.push(...children);
      },
      replaceChildren(...children) { this.children = children; },
      replaceWith(replacement) {
        const siblings = this.parent.children;
        siblings[siblings.indexOf(this)] = replacement;
        replacement.parent = this.parent;
      },
      reset() {},
      contentWindow: tag === 'iframe' ? {} : undefined,
      setAttribute(name, value) { this.attributes[name] = value; },
      addEventListener(name, handler) { this[`on${name}`] = handler; },
    };
  }
  const view = node('div');
  let onMessage;
  let onPopState;
  let leaveAllowed = true;
  let restoredUrl;
  let snapshotSequence = 0;
  let expire;
  const requests = [];
  const origin = 'https://example.edu';
  const doc = {
    defaultView: {
      location: {href: origin + '/alice/course/src/branch/main/docs/report.docx', origin},
      config: {appSubUrl: ''},
      addEventListener(type, handler) {
        if (type === 'message') onMessage = handler;
        if (type === 'popstate') onPopState = handler;
      },
      crypto: {randomUUID: () => `save-request-${String(++snapshotSequence).padStart(32, '0')}`},
      history: {state: {treePath: 'docs/report.docx'}, pushState(state, title, url) { restoredUrl = url; }},
      setTimeout(handler) { expire = handler; return 1; },
      clearTimeout() { expire = undefined; },
      confirm: () => leaveAllowed,
      async fetch(url, options) {
        requests.push({url, options});
        return {ok: true, json: async () => url.includes('/draft/') ?
          {status: 'saved', id: JSON.parse(options.body).id} : {blob_sha: 'abc'}};
      },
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
  const parsed = new URL(frame.src, origin);
  assert.equal(parsed.pathname, '/platform/office/editor');
  assert.equal(parsed.searchParams.get('embed'), '1');
  assert.equal(parsed.searchParams.get('path'), 'docs/report.docx');

  const [, , , status, reload, save] = toolbar.children;
  const form = shell.children[2];
  const submit = form.children[4];
  frame.onload?.();
  assert.equal(status.textContent, '正在连接在线编辑器…');
  const sendStatus = (source, value, messageOrigin = origin, extra = {}) => {
    onMessage({origin: messageOrigin, source, data: {type: 'luojia-office-status', status: value, ...extra}});
  };
  sendStatus({}, 'ready');
  sendStatus(frame.contentWindow, 'ready', 'https://document.example.edu');
  assert.equal(status.textContent, '正在连接在线编辑器…');
  expire();
  assert.equal(status.textContent, '在线编辑器尚未就绪，可重新加载');
  sendStatus(frame.contentWindow, 'readonly');
  assert.equal(status.textContent, '文档已打开，可查看');
  assert.equal(save.hidden, true);
  assert.equal(form.hidden, true);
  assert.equal(expire, undefined);

  reload.onclick();
  const replacement = shell.children[1];
  assert.notEqual(replacement, frame);
  assert.equal(replacement.src, frame.src);
  sendStatus(frame.contentWindow, 'ready');
  assert.equal(status.textContent, '正在重新连接…');
  sendStatus(replacement.contentWindow, 'error');
  assert.equal(status.textContent, '在线编辑器加载失败，可重新加载');
  const editId = 'a'.repeat(43);
  sendStatus(replacement.contentWindow, 'ready', origin, {editId, csrf: 'csrf'});
  assert.equal(status.textContent, '文档已打开，可编辑');
  assert.equal(save.hidden, false);
  assert.equal(submit.disabled, true);
  sendStatus(replacement.contentWindow, 'editing');
  assert.equal(save.disabled, true);
  sendStatus(replacement.contentWindow, 'synced');
  leaveAllowed = false;
  let stopped = false;
  onPopState({stopImmediatePropagation() { stopped = true; }});
  assert.equal(stopped, true);
  assert.equal(restoredUrl, doc.defaultView.location.href);
  leaveAllowed = true;
  await save.onclick();
  assert.equal(status.textContent, '草稿已保存，可在下方提交');
  assert.equal(submit.disabled, false);
  assert.equal(requests[0].url, '/platform/api/v1/office/draft/' + editId);
  sendStatus(replacement.contentWindow, 'editing');
  sendStatus(replacement.contentWindow, 'synced');
  assert.equal(submit.disabled, true);
  await save.onclick();
  const summary = form.children[2].children[1];
  const description = form.children[3].children[1];
  summary.value = '更新文档';
  description.value = '校对第三页';
  await form.onsubmit({preventDefault() {}});
  assert.equal(requests[2].url, '/platform/api/v1/office/commit/' + editId);
  assert.equal(requests[2].options.headers['X-CSRF-Token'], 'csrf');
  assert.deepEqual(JSON.parse(requests[2].options.body),
    {id: JSON.parse(requests[1].options.body).id, summary: '更新文档', description: '校对第三页'});
  assert.equal(status.textContent, '已提交到 main');
  assert.equal(submit.disabled, true);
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
  const icon = node('svg');
  edit.querySelector = () => icon;
  raw.matches = () => false;
  actions.children = [raw, history, edit];
  history.remove = () => { actions.children = [raw, edit]; };
  actions.querySelector = (selector) => {
    if (selector.includes('/commits/')) return history;
    if (selector.includes('/_edit/')) return edit;
    return null;
  };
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
  const pencil = actions.children[3];
  assert.equal(pencil.tag, 'button');
  assert.equal(pencil.attributes['aria-label'], '在线编辑文档');
  assert.equal(pencil.children[0], icon);
  assert.equal(pencil.disabled, true);
  const more = actions.children[4];
  assert.equal(more.tag, 'details');
  assert.equal(more.children[0].textContent, '更多');
  assert.deepEqual(more.children[1].children, [raw]);
});

test('enhances each replacement file view after sidebar navigation', () => {
  let view = {};
  let file = 'first.txt';
  let refresh;
  const result = [];
  const root = 'https://example.edu/alice/course';
  const doc = {
    defaultView: {
      location: {href: root + '/src/branch/main/first.txt'},
      MutationObserver: class {
        constructor(callback) { refresh = callback; }
        observe(element, options) {
          assert.equal(element, container);
          assert.deepEqual(options, {childList: true, subtree: true});
        }
      },
    },
    createElement: () => ({setAttribute() {}}),
    querySelector: (selector) => selector === '.repo-view-content' ? container : actions,
    querySelectorAll: () => file ? [{href: root + '/src/commit/abc123/' + file}] : [],
  };
  const container = {querySelector: () => view};
  const actions = {
    dataset: {},
    querySelector: () => null,
    prepend(link) { result.push(link.href); },
  };
  watchFileView(doc);
  refresh();
  view = {};
  file = 'second.txt';
  refresh();
  view = null;
  file = null;
  refresh();
  view = {};
  file = 'first.txt';
  refresh();
  assert.deepEqual(result, ['first.txt', 'second.txt', 'first.txt']
    .map((name) => '/api/v1/repos/alice/course/media/' + name + '?ref=abc123'));
});
