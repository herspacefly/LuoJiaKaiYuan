/* Progressive file-page preview and clearer repository actions. */
(() => {
  'use strict';

  const OFFICE_EXTENSIONS = new Set(['docx', 'xlsx', 'pptx']);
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
    return !OFFICE_EXTENSIONS.has(extension(path));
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

  function parseFileContext(doc) {
    const permalink = doc.querySelector('.file-actions a[href*="/src/commit/"]');
    if (!permalink) return null;
    const url = new URL(permalink.href, doc.defaultView.location.href);
    const segments = url.pathname.split('/').filter(Boolean);
    const marker = segments.lastIndexOf('src');
    if (marker < 2 || segments[marker + 1] !== 'commit' || marker + 3 >= segments.length) return null;
    const owner = decodeURIComponent(segments[marker - 2]);
    const repo = decodeURIComponent(segments[marker - 1]);
    const commit = decodeURIComponent(segments[marker + 2]);
    const path = segments.slice(marker + 3).map(decodeURIComponent).join('/');
    const base = (doc.defaultView.config && doc.defaultView.config.appSubUrl) || '';
    return {
      owner, repo, commit, path,
      mediaUrl: `${base}/api/v1/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/media/${encodePath(path)}?ref=${encodeURIComponent(commit)}`,
    };
  }

  function parseBranch(doc) {
    const branchLink = doc.querySelector('.breadcrumb a.section[href*="/src/branch/"]');
    if (!branchLink) return null;
    const url = new URL(branchLink.href, doc.defaultView.location.href);
    const segments = url.pathname.split('/').filter(Boolean);
    const marker = segments.lastIndexOf('src');
    if (marker < 0 || segments[marker + 1] !== 'branch' || marker + 2 >= segments.length) return null;
    return segments.slice(marker + 2).map(decodeURIComponent).join('/');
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
      owner: context.owner, repo: context.repo, branch, path: context.path,
    });
    return `${base}/platform/office/editor?${query}`;
  }

  function addActions(doc, context) {
    const actions = doc.querySelector('.file-header .file-actions');
    if (!actions || actions.querySelector('.lj-file-action')) return;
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

  function showPdf(doc, context) {
    if (extension(context.path) !== 'pdf') return;
    const view = doc.querySelector('.file-view-container .file-view');
    if (!view || view.dataset.luojiaPdf) return;
    view.dataset.luojiaPdf = 'true';
    view.replaceChildren();

    const object = doc.createElement('object');
    object.className = 'lj-pdf-preview';
    object.data = context.mediaUrl;
    object.type = 'application/pdf';
    object.setAttribute('aria-label', `${context.path.split('/').pop()} PDF 预览`);

    const fallback = doc.createElement('div');
    fallback.className = 'ui info message lj-preview-fallback';
    fallback.append('浏览器无法直接显示这个 PDF。');
    const link = doc.createElement('a');
    link.href = context.mediaUrl;
    link.textContent = '下载原件';
    link.setAttribute('download', context.path.split('/').pop() || 'document.pdf');
    fallback.append(' ', link, ' 后仍可正常查看。');
    object.append(fallback);
    view.append(object);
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

  function markOfficeFile(doc, context) {
    if (!OFFICE_EXTENSIONS.has(extension(context.path))) return;
    const header = doc.querySelector('.file-header');
    if (!header || header.querySelector('.lj-office-note')) return;
    const note = doc.createElement('span');
    note.className = 'lj-office-note';
    note.textContent = 'Office 文件可下载原件和查看历史；在线预览与编辑需要文档服务。';
    header.after(note);
  }

  function addOfficeAction(doc, context) {
    if (!OFFICE_EXTENSIONS.has(extension(context.path))) return;
    const branch = parseBranch(doc);
    const actions = doc.querySelector('.file-header .file-actions');
    if (!branch || !actions || actions.querySelector('.lj-office-action')) return;
    actions.dataset.ljOnboardingTarget = 'file-actions';
    const win = doc.defaultView;
    const base = (win.config && win.config.appSubUrl) || '';
    const link = actionLink(doc, officeEditorUrl(base, context, branch),
      '在线预览/编辑 Office', 'primary lj-office-action');
    actions.prepend(link);
    doc.querySelector('.lj-office-note')?.remove();
  }

  function enhance(doc) {
    const context = parseFileContext(doc);
    if (!context) return;
    addActions(doc, context);
    showPdf(doc, context);
    showImage(doc, context);
    markOfficeFile(doc, context);
    addOfficeAction(doc, context);
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => enhance(document));
    else enhance(document);
  }
  if (typeof module !== 'undefined') module.exports = {
    OFFICE_EXTENSIONS, IMAGE_EXTENSIONS, extension, encodePath, supportsNativeEdit,
    supportsImagePreview, clampImageZoom, normalizeRotation,
    parseFileContext, parseBranch, officeEditorUrl, enhance,
  };
})();
