/* Progressive file-page preview and clearer repository actions. */
(() => {
  'use strict';

  const DOCUMENT_EXTENSIONS = new Set(['docx', 'xlsx', 'pptx', 'pdf']);
  const DOCUMENT_LABELS = {
    docx: ['W', 'Word 文档'],
    xlsx: ['X', 'Excel 表格'],
    pptx: ['P', 'PowerPoint 演示文稿'],
    pdf: ['PDF', 'PDF 文档'],
  };
  const OFFICE_STATUS_LABELS = new Map([
    ['ready', '文档已打开，可编辑'],
    ['readonly', '文档已打开，可查看'],
    ['error', '在线编辑器加载失败，可重新加载'],
  ]);
  const OFFICE_READY_TIMEOUT_MS = 60000;
  const IMAGE_EXTENSIONS = new Set(['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp']);
  const IMAGE_MIN_ZOOM = 0.25;
  const IMAGE_MAX_ZOOM = 4;

  function extension(path) {
    const base = String(path || '').split('/').pop();
    const dot = base.lastIndexOf('.');
    return dot > 0 ? base.slice(dot + 1).toLowerCase() : '';
  }

  function encodePath(path) {
    return String(path || '').split('/').map((part) => encodeURIComponent(part)).join('/');
  }

  function supportsNativeEdit(path) {
    return !DOCUMENT_EXTENSIONS.has(extension(path));
  }

  function supportsImagePreview(path) {
    return IMAGE_EXTENSIONS.has(extension(path));
  }

  function clampImageZoom(value) {
    return Math.min(IMAGE_MAX_ZOOM, Math.max(IMAGE_MIN_ZOOM, Number(value) || 1));
  }

  function normalizeRotation(value) {
    return ((Number(value) || 0) % 360 + 360) % 360;
  }

  function sourceSegments(doc, link, refType) {
    const page = new URL(doc.defaultView.location.href);
    const url = new URL(link.href, page);
    const prefix = `${doc.defaultView.config?.appSubUrl || ''}/`;
    if (url.origin !== page.origin || !url.pathname.startsWith(prefix)) return null;
    const segments = url.pathname.slice(prefix.length).split('/');
    if (!segments[0] || !segments[1] || segments[2] !== 'src' ||
        segments[3] !== refType || !segments[4]) return null;
    return segments.map(decodeURIComponent);
  }

  function parseFileContext(doc) {
    for (const link of doc.querySelectorAll('.file-actions a[href*="/src/commit/"]')) {
      const segments = sourceSegments(doc, link, 'commit');
      if (!segments || segments.length < 6) continue;
      const [owner, repo, , , commit, ...file] = segments;
      const path = file.join('/');
      const base = doc.defaultView.config?.appSubUrl || '';
      return {
        owner, repo, commit, path,
        mediaUrl: `${base}/api/v1/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/media/${encodePath(path)}?ref=${encodeURIComponent(commit)}`,
      };
    }
    return null;
  }

  function parseBranch(doc) {
    const branchLink = doc.querySelector('.breadcrumb > a.section[href*="/src/branch/"]');
    if (!branchLink) return null;
    const segments = sourceSegments(doc, branchLink, 'branch');
    return segments ? segments.slice(4).join('/') : null;
  }

  function actionLink(doc, href, text, className = '') {
    const link = doc.createElement('a');
    link.href = href;
    link.className = `ui compact button lj-file-action ${className}`.trim();
    link.textContent = text;
    return link;
  }

  function officeEditorUrl(base, context, branch) {
    const query = new URLSearchParams({
      owner: context.owner, repo: context.repo, branch, path: context.path, embed: '1',
    });
    return `${base}/platform/office/editor?${query}`;
  }

  function repositoryFilesUrl(base, context, branch) {
    const directory = context.path.split('/').slice(0, -1).join('/');
    const root = `${base}/${encodeURIComponent(context.owner)}/${encodeURIComponent(context.repo)}` +
      `/src/branch/${encodePath(branch)}`;
    return directory ? `${root}/${encodePath(directory)}` : root;
  }

  function addActions(doc, context) {
    const actions = doc.querySelector('.file-header .file-actions');
    if (!actions || DOCUMENT_EXTENSIONS.has(extension(context.path)) || actions.querySelector('.lj-file-action')) return;
    actions.dataset.ljOnboardingTarget = 'file-actions';
    const download = actionLink(doc, context.mediaUrl, '下载原件');
    download.setAttribute('download', context.path.split('/').pop() || 'file');
    download.setAttribute('data-tooltip-content', '下载当前版本的真实文件，不会下载 LFS 指针');
    actions.prepend(download);

    const nativeEdit = actions.querySelector('a[href*="/_edit/"]');
    if (nativeEdit && supportsNativeEdit(context.path)) {
      actions.prepend(actionLink(doc, nativeEdit.href, '在线编辑文本', 'primary'));
    }
  }

  function viewerButton(doc, text, label, action) {
    const button = doc.createElement('button');
    button.type = 'button';
    button.className = 'ui compact button';
    button.textContent = text;
    button.setAttribute('aria-label', label);
    button.addEventListener('click', action);
    return button;
  }

  function showImage(doc, context) {
    if (!supportsImagePreview(context.path)) return;
    const view = doc.querySelector('.file-view-container .file-view');
    if (!view || view.dataset.luojiaImage) return;
    view.dataset.luojiaImage = 'true';
    view.replaceChildren();

    let zoom = 1;
    let rotation = 0;
    let fitted = true;
    const shell = doc.createElement('section');
    shell.className = 'lj-image-viewer';
    shell.setAttribute('aria-label', `${context.path.split('/').pop()} 图片查看器`);
    const toolbar = doc.createElement('div');
    toolbar.className = 'lj-image-toolbar';
    const title = doc.createElement('strong');
    title.textContent = context.path.split('/').pop() || '图片';
    const controls = doc.createElement('div');
    controls.className = 'lj-image-controls';
    const status = doc.createElement('span');
    status.className = 'lj-image-status';
    status.setAttribute('aria-live', 'polite');

    const stage = doc.createElement('div');
    stage.className = 'lj-image-stage is-fitted';
    const image = doc.createElement('img');
    image.src = context.mediaUrl;
    image.alt = context.path.split('/').pop() || '仓库图片';
    image.loading = 'eager';
    image.decoding = 'async';

    const render = () => {
      const effectiveZoom = clampImageZoom(zoom);
      rotation = normalizeRotation(rotation);
      image.style.transform = `rotate(${rotation}deg) scale(${effectiveZoom})`;
      stage.classList.toggle('is-fitted', fitted);
      status.textContent = `${Math.round(effectiveZoom * 100)}% · 旋转 ${rotation}°`;
    };
    const changeZoom = (step) => {
      fitted = false;
      zoom = clampImageZoom(zoom + step);
      render();
    };
    controls.append(
      viewerButton(doc, '−', '缩小图片', () => changeZoom(-0.25)),
      viewerButton(doc, '+', '放大图片', () => changeZoom(0.25)),
      viewerButton(doc, '↻', '顺时针旋转图片', () => { fitted = false; rotation += 90; render(); }),
      viewerButton(doc, '适应窗口', '让图片适应查看区域', () => { fitted = true; zoom = 1; rotation = 0; render(); }),
    );
    const original = actionLink(doc, context.mediaUrl, '打开原图');
    original.target = '_blank';
    original.rel = 'noreferrer';
    controls.append(original);
    toolbar.append(title, status, controls);
    stage.append(image);
    shell.append(toolbar, stage);
    view.append(shell);
    render();
  }

  function showOffice(doc, context) {
    const kind = extension(context.path);
    if (!DOCUMENT_EXTENSIONS.has(kind)) return null;
    const branch = parseBranch(doc);
    const view = doc.querySelector('.file-view-container .file-view');
    if (!branch || !view || view.dataset.luojiaOffice) return null;
    view.dataset.luojiaOffice = 'true';
    view.replaceChildren();

    const base = (doc.defaultView.config && doc.defaultView.config.appSubUrl) || '';
    const filename = context.path.split('/').pop() || '文档';
    const shell = doc.createElement('section');
    shell.className = `lj-office-inline is-${kind}`;
    shell.setAttribute('aria-label', `${filename} 在线编辑器`);
    const toolbar = doc.createElement('header');
    toolbar.className = 'lj-office-inline-toolbar';
    const back = actionLink(doc, repositoryFilesUrl(base, context, branch), '← 返回文件列表', 'lj-office-back');
    back.setAttribute('aria-label', '返回当前文件所在的仓库目录');
    const mark = doc.createElement('span');
    mark.className = 'lj-office-inline-mark';
    mark.textContent = DOCUMENT_LABELS[kind][0];
    mark.setAttribute('aria-hidden', 'true');
    const copy = doc.createElement('div');
    copy.className = 'lj-office-inline-copy';
    const title = doc.createElement('strong');
    title.textContent = filename;
    const description = doc.createElement('span');
    description.textContent = kind === 'pdf'
      ? 'PDF 文档 · 可查看、批注和基础编辑，保存后生成仓库新版本'
      : `${DOCUMENT_LABELS[kind][1]} · 修改会保存为仓库新版本`;
    copy.append(title, description);
    const status = doc.createElement('span');
    status.className = 'lj-office-inline-status';
    status.setAttribute('aria-live', 'polite');
    const win = doc.defaultView;
    const origin = win.location.origin;
    const editorUrl = officeEditorUrl(base, context, branch);
    const createFrame = () => {
      const iframe = doc.createElement('iframe');
      iframe.className = 'lj-office-inline-frame';
      iframe.src = editorUrl;
      iframe.title = `${filename} 在线编辑器`;
      iframe.setAttribute('loading', 'eager');
      iframe.setAttribute('allowfullscreen', '');
      iframe.setAttribute('allow', 'clipboard-read; clipboard-write');
      return iframe;
    };
    let frame = createFrame();
    let statusTimer;
    const waitForDocument = (label) => {
      status.textContent = label;
      win.clearTimeout(statusTimer);
      statusTimer = win.setTimeout(() => {
        status.textContent = '在线编辑器尚未就绪，可重新加载';
      }, OFFICE_READY_TIMEOUT_MS);
    };
    win.addEventListener('message', ({origin: sender, source, data}) => {
      if (sender !== origin || source !== frame.contentWindow ||
          data?.type !== 'luojia-office-status') return;
      const label = OFFICE_STATUS_LABELS.get(data.status);
      if (!label) return;
      win.clearTimeout(statusTimer);
      status.textContent = label;
    });
    const reload = viewerButton(doc, '重新加载', '重新加载在线编辑器', () => {
      const previousFrame = frame;
      frame = createFrame();
      waitForDocument('正在重新连接…');
      previousFrame.replaceWith(frame);
    });
    toolbar.append(back, mark, copy, status, reload);
    waitForDocument('正在连接在线编辑器…');
    shell.append(toolbar, frame);
    view.append(shell);
    return shell;
  }

  function addDocumentActions(doc, context) {
    if (!DOCUMENT_EXTENSIONS.has(extension(context.path))) return;
    const branch = parseBranch(doc);
    const actions = doc.querySelector('.file-header .file-actions');
    if (!branch || !actions || actions.dataset.luojiaDocumentActions) return;
    actions.dataset.luojiaDocumentActions = 'true';
    actions.dataset.ljOnboardingTarget = 'file-actions';
    actions.classList.add('lj-document-actions');

    const originalItems = Array.from(actions.children);
    const historySource = actions.querySelector('a[href*="/commits/"]');
    const button = viewerButton(doc, '查看与编辑', '定位到当前页面中的查看与编辑区域', () => {
      const editor = doc.querySelector('.lj-office-inline');
      if (editor) editor.scrollIntoView({behavior: 'smooth', block: 'start'});
    });
    button.className += ' primary lj-file-action lj-office-action';

    const download = actionLink(doc, context.mediaUrl, '下载');
    download.setAttribute('download', context.path.split('/').pop() || 'document');
    download.setAttribute('data-tooltip-content', '下载当前版本的真实文件');
    const compact = [button, download];
    if (historySource) compact.push(actionLink(doc, historySource.href, '历史'));

    if (originalItems.length) {
      const more = doc.createElement('details');
      more.className = 'lj-file-more';
      const summary = doc.createElement('summary');
      summary.className = 'ui compact button lj-file-more-summary';
      summary.textContent = '更多';
      summary.setAttribute('aria-label', '更多文件操作');
      const panel = doc.createElement('div');
      panel.className = 'lj-file-more-panel';
      panel.append(...originalItems);
      more.append(summary, panel);
      compact.push(more);
    }
    actions.replaceChildren(...compact);
  }

  function enhance(doc) {
    const context = parseFileContext(doc);
    if (!context) return;
    addActions(doc, context);
    showImage(doc, context);
    showOffice(doc, context);
    addDocumentActions(doc, context);
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => enhance(document));
    else enhance(document);
  }
  if (typeof module !== 'undefined') module.exports = {
    DOCUMENT_EXTENSIONS, DOCUMENT_LABELS, IMAGE_EXTENSIONS, extension, encodePath, supportsNativeEdit,
    supportsImagePreview, clampImageZoom, normalizeRotation,
    parseFileContext, parseBranch, officeEditorUrl, repositoryFilesUrl, showOffice, addDocumentActions, enhance,
  };
})();
