/* Progressive file-page preview and clearer repository actions. */
(() => {
  'use strict';

  const OFFICE_EXTENSIONS = new Set(['docx', 'xlsx', 'pptx']);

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

  function addActions(doc, context) {
    const actions = doc.querySelector('.file-header .file-actions');
    if (!actions || actions.querySelector('.lj-file-action')) return;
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

  function markOfficeFile(doc, context) {
    if (!OFFICE_EXTENSIONS.has(extension(context.path))) return;
    const header = doc.querySelector('.file-header');
    if (!header || header.querySelector('.lj-office-note')) return;
    const note = doc.createElement('span');
    note.className = 'lj-office-note';
    note.textContent = 'Office 文件可下载原件和查看历史；在线预览与编辑需要文档服务。';
    header.after(note);
  }

  async function addOfficeAction(doc, context) {
    if (!OFFICE_EXTENSIONS.has(extension(context.path))) return;
    const branch = parseBranch(doc);
    const actions = doc.querySelector('.file-header .file-actions');
    if (!branch || !actions || actions.querySelector('.lj-office-action')) return;
    const win = doc.defaultView;
    const base = (win.config && win.config.appSubUrl) || '';
    try {
      const health = await win.fetch(`${base}/platform/api/v1/office/health`, {
        credentials: 'same-origin', headers: {Accept: 'application/json'},
      });
      if (!health.ok) return;
      const response = await win.fetch(`${base}/api/v1/repos/${encodeURIComponent(context.owner)}/${encodeURIComponent(context.repo)}`, {
        credentials: 'same-origin', headers: {Accept: 'application/json'},
      });
      if (!response.ok) return;
      const repository = await response.json();
      if (!Number.isSafeInteger(repository.id) || repository.id <= 0) return;
      const query = new URLSearchParams({repository_id: String(repository.id), branch, path: context.path});
      const link = actionLink(doc, `${base}/platform/office/editor?${query}`, '在线预览/编辑 Office', 'primary lj-office-action');
      actions.prepend(link);
      doc.querySelector('.lj-office-note')?.remove();
    } catch { /* Native download/history remain available when integration is offline. */ }
  }

  function enhance(doc) {
    const context = parseFileContext(doc);
    if (!context) return;
    addActions(doc, context);
    showPdf(doc, context);
    markOfficeFile(doc, context);
    addOfficeAction(doc, context);
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => enhance(document));
    else enhance(document);
  }
  if (typeof module !== 'undefined') module.exports = {
    OFFICE_EXTENSIONS, extension, encodePath, supportsNativeEdit,
    parseFileContext, parseBranch, enhance,
  };
})();
