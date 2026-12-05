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
  const OFFICE_DRAFT_TIMEOUT_MS = 80000;
  const officeCleanup = new WeakMap();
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

  function draftControls(doc, context, branch, status, signal) {
    const win = doc.defaultView;
    const base = win.config?.appSubUrl || '';
    let access, snapshot;
    let saveAttempt;
    let revision = 0;
    let savedRevision = 0;
    let committedRevision = 0;
    let syncing = false;
    let busy = false;
    let ready = false;

    const form = doc.createElement('form');
    form.className = 'ui form lj-office-commit';
    form.hidden = true;
    const heading = doc.createElement('h3');
    heading.textContent = '提交更改';
    const target = doc.createElement('p');
    target.textContent = `提交到当前分支 ${branch}`;
    const summary = doc.createElement('input');
    summary.type = 'text';
    summary.name = 'commit_summary';
    summary.maxLength = 100;
    summary.required = true;
    summary.defaultValue = `更新 ${context.path.split('/').pop()}`.slice(0, 100);
    const description = doc.createElement('textarea');
    description.name = 'commit_message';
    description.maxLength = 1000;
    description.rows = 3;
    const field = (name, input) => {
      const label = doc.createElement('label');
      label.className = 'field';
      const caption = doc.createElement('span');
      caption.textContent = name;
      label.append(caption, input);
      return label;
    };
    const submit = doc.createElement('button');
    submit.type = 'submit';
    submit.className = 'ui primary button';
    submit.textContent = '提交更改';
    const feedback = doc.createElement('div');
    feedback.setAttribute('role', 'status');
    form.append(heading, target, field('提交标题', summary),
      field('详细说明（选填）', description), submit, feedback);

    const save = viewerButton(doc, '保存', '保存文档草稿', async () => {
      if (!ready || save.disabled) return;
      const savingRevision = revision;
      if (!saveAttempt || saveAttempt.revision !== savingRevision) {
        saveAttempt = {id: win.crypto.randomUUID(), revision: savingRevision};
      }
      const requestId = saveAttempt.id;
      busy = true;
      render();
      status.textContent = '正在保存草稿…';
      let result;
      try {
        const deadline = Date.now() + OFFICE_DRAFT_TIMEOUT_MS;
        result = await api('draft', {id: requestId});
        while (result.status === 'pending' && !signal.aborted && Date.now() < deadline) {
          await new Promise((resolve) => win.setTimeout(resolve, 1000));
          if (signal.aborted) return;
          result = await api('draft', undefined, result.id);
        }
        if (result.status === 'saved' && result.id === requestId) {
          snapshot = result.id;
          savedRevision = savingRevision;
          status.textContent = '草稿已保存，可在下方提交';
          feedback.textContent = '草稿已保存';
        } else if (result.status === 'unchanged') {
          snapshot = undefined;
          committedRevision = savingRevision;
          status.textContent = '没有需要保存的修改';
          feedback.textContent = '';
        } else {
          throw new Error('DRAFT_UNAVAILABLE');
        }
      } catch (error) {
        if (!signal.aborted) status.textContent = message(error, '保存失败，请重试');
      } finally {
        busy = false;
        render();
      }
    });
    save.className += ' primary lj-office-save';

    function render() {
      save.hidden = !access;
      save.disabled = !ready || syncing || busy;
      form.hidden = !access;
      submit.disabled = busy || syncing || !snapshot || savedRevision !== revision;
    }

    function message(error, fallback) {
      if (error.message === 'VERSION_CONFLICT' || error.message === 'UPSTREAM_CONFLICT') {
        return '文件已有新版本，当前草稿仍在本次会话中';
      }
      if (error.message === 'UNAUTHENTICATED' || error.message === 'NOT_FOUND') {
        return '编辑会话已过期或写入权限已变更';
      }
      if (error.message === 'DRAFT_IN_PROGRESS') return '上次保存仍在处理中，请稍后重新保存';
      if (error.message === 'DRAFT_NOT_READY') return '尚未取得本次修改的草稿，请先在编辑器内保存后重试';
      return fallback;
    }

    async function api(action, payload, requestId) {
      const url = `${base}/platform/api/v1/office/${action}/${encodeURIComponent(access.editId)}` +
        (requestId ? `/${encodeURIComponent(requestId)}` : '');
      const response = await win.fetch(url, payload === undefined ? {signal} : {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': access.csrf},
        body: JSON.stringify(payload),
        signal,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error?.code);
      return result;
    }

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (submit.disabled) return;
      const submittingRevision = savedRevision;
      busy = true;
      render();
      feedback.textContent = '正在提交更改…';
      try {
        await api('commit', {id: snapshot, summary: summary.value, description: description.value});
        snapshot = undefined;
        committedRevision = submittingRevision;
        status.textContent = feedback.textContent = `已提交到 ${branch}`;
        description.value = '';
      } catch (error) {
        if (!signal.aborted) feedback.textContent = message(error, '提交失败，草稿已保留');
      } finally {
        busy = false;
        render();
      }
    });

    render();
    return {
      save, form,
      isBusy: () => busy,
      hasUncommittedChanges: () => busy || Boolean(snapshot) || revision !== committedRevision,
      reset() {
        access = snapshot = saveAttempt = undefined;
        revision = savedRevision = committedRevision = 0;
        syncing = ready = false;
        form.reset();
        feedback.textContent = '';
        render();
      },
      receive(data) {
        if (data.status === 'ready' && typeof data.csrf === 'string' &&
            typeof data.editId === 'string' && /^[A-Za-z0-9_-]{32,128}$/.test(data.editId)) {
          access = {editId: data.editId, csrf: data.csrf};
          ready = true;
        } else if (data.status === 'error' || data.status === 'readonly') {
          ready = false;
        } else if (data.status === 'editing' || data.status === 'synced') {
          syncing = data.status === 'editing';
          if (syncing) {
            revision += 1;
            status.textContent = '修改尚在同步；PDF 请先点击编辑器内的保存';
            if (snapshot) feedback.textContent = '有新的修改，请重新保存后提交';
          }
        }
        render();
      },
    };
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
    description.textContent = DOCUMENT_LABELS[kind][1];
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
    const lifetime = new AbortController();
    const controls = draftControls(doc, context, branch, status, lifetime.signal);
    const confirmLeave = () => !controls.hasUncommittedChanges() ||
      win.confirm('此文档还有尚未提交的更改。离开后将结束本次编辑，确定继续吗？');
    const pencil = () => doc.querySelector('.file-header .lj-office-pencil');
    officeCleanup.set(view, () => {
      lifetime.abort();
      win.clearTimeout(statusTimer);
    });

    // The Gitea file tree swaps HTML without a page unload.
    doc.addEventListener?.('click', (event) => {
      if (event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      const treeLink = event.target.closest?.('.repo-view-file-tree-container a.tree-item');
      if (treeLink && !event.target.closest('.item-toggle') && !confirmLeave()) {
        event.preventDefault();
        event.stopPropagation();
      }
    }, {capture: true, signal: lifetime.signal});
    win.addEventListener('beforeunload', (event) => {
      if (controls.hasUncommittedChanges()) event.preventDefault();
    }, {signal: lifetime.signal});
    const currentUrl = win.location.href;
    const currentHistoryState = win.history?.state;
    win.addEventListener('popstate', (event) => {
      if (!confirmLeave()) {
        // Gitea's popstate handler replaces the iframe without a page unload.
        // Restore the current URL before its listener can replace the content.
        event.stopImmediatePropagation();
        win.history.pushState(currentHistoryState, '', currentUrl);
      }
    }, {capture: true, signal: lifetime.signal});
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
      controls.receive(data);
      const label = OFFICE_STATUS_LABELS.get(data.status);
      if (!label) return;
      win.clearTimeout(statusTimer);
      status.textContent = label;
      const editButton = pencil();
      if (editButton) editButton.disabled = data.status !== 'ready';
    }, {signal: lifetime.signal});
    const reload = viewerButton(doc, '重新加载', '重新加载在线编辑器', () => {
      if (controls.isBusy() || !confirmLeave()) return;
      controls.reset();
      const editButton = pencil();
      if (editButton) editButton.disabled = true;
      const previousFrame = frame;
      frame = createFrame();
      waitForDocument('正在重新连接…');
      previousFrame.replaceWith(frame);
    });
    toolbar.append(back, mark, copy, status, reload, controls.save);
    waitForDocument('正在连接在线编辑器…');
    shell.append(toolbar, frame, controls.form);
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

    const historySource = actions.querySelector('a[href*="/commits/"]');
    const nativePencil = actions.querySelector('svg.octicon-pencil')?.parentElement ||
      actions.querySelector('a[href*="/_edit/"]');
    const button = viewerButton(doc, '查看与编辑', '定位到当前页面中的查看与编辑区域', () => {
      const editor = doc.querySelector('.lj-office-inline');
      if (editor) editor.scrollIntoView({behavior: 'smooth', block: 'start'});
    });
    button.className += ' primary lj-file-action lj-office-action';

    const download = actionLink(doc, context.mediaUrl, '下载');
    download.setAttribute('download', context.path.split('/').pop() || 'document');
    download.setAttribute('data-tooltip-content', '下载当前版本的真实文件');
    const compact = [button, download];
    if (historySource) {
      compact.push(actionLink(doc, historySource.href, '历史'));
      historySource.remove();
    }

    if (nativePencil) {
      const pencil = viewerButton(doc, '', '在线编辑文档', () => {
        const editor = doc.querySelector('.lj-office-inline');
        editor?.scrollIntoView({behavior: 'smooth', block: 'start'});
        editor?.querySelector('iframe')?.focus({preventScroll: true});
      });
      pencil.className += ' icon lj-office-pencil';
      pencil.setAttribute('data-tooltip-content', '在线编辑文档');
      pencil.disabled = true;
      const icon = nativePencil.querySelector('svg');
      if (icon) pencil.append(icon);
      compact.push(pencil);
    }
    const originalItems = Array.from(actions.children).filter((item) =>
      item !== nativePencil && !item.matches('a[download], .disabled, .tw-hidden'));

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

  function watchFileView(doc) {
    const container = doc.querySelector('.repo-view-content');
    if (!container) {
      enhance(doc);
      return;
    }
    let previousView;
    const refresh = () => {
      const view = container.querySelector('.file-view-container .file-view');
      if (view === previousView) return;
      officeCleanup.get(previousView)?.();
      previousView = view;
      enhance(doc);
    };
    refresh();
    const observer = new doc.defaultView.MutationObserver(refresh);
    observer.observe(container, {childList: true, subtree: true});
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', () => watchFileView(document), {once: true});
    } else watchFileView(document);
  }
  if (typeof module !== 'undefined') module.exports = {
    DOCUMENT_EXTENSIONS, DOCUMENT_LABELS, IMAGE_EXTENSIONS, extension, encodePath, supportsNativeEdit,
    supportsImagePreview, clampImageZoom, normalizeRotation,
    parseFileContext, parseBranch, officeEditorUrl, repositoryFilesUrl, showOffice, addDocumentActions, enhance, watchFileView,
  };
})();
