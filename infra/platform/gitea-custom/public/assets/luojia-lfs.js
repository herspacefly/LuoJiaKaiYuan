/* Simple repository upload guard and automatic Gitea LFS rules. */
(() => {
  'use strict';

  const MAX_FILE_BYTES = 100000000;
  const LARGE_FILE_BYTES = 10000000;
  const LFS_EXTENSIONS = new Set([
    '7z', 'avi', 'bmp', 'doc', 'docx', 'fig', 'flac', 'gif', 'gz', 'heic', 'jpeg', 'jpg',
    'm4a', 'mkv', 'mov', 'mp3', 'mp4', 'odp', 'ods', 'odt', 'pdf', 'png', 'ppt', 'pptx',
    'psd', 'rar', 'tar', 'tif', 'tiff', 'wav', 'webm', 'webp', 'xls', 'xlsx', 'zip',
  ]);

  function extension(name) {
    const base = String(name || '').split('/').pop();
    const dot = base.lastIndexOf('.');
    return dot > 0 ? base.slice(dot + 1).toLowerCase() : '';
  }

  function shouldUseLfs(file) {
    return Number(file?.size) > LARGE_FILE_BYTES || LFS_EXTENSIONS.has(extension(file?.name));
  }

  function quoteAttributePattern(path) {
    return JSON.stringify(String(path).replace(/^\/+/, ''));
  }

  function rulesForFiles(files, treePath = '') {
    const rules = new Set();
    const directory = String(treePath || '').replace(/^\/+|\/+$/g, '');
    for (const file of files || []) {
      if (!shouldUseLfs(file)) continue;
      // An exact repository path also handles uppercase extensions, spaces and
      // Unicode names without changing how unrelated files are stored.
      const pattern = quoteAttributePattern([directory, file.name].filter(Boolean).join('/'));
      rules.add(`${pattern} filter=lfs diff=lfs merge=lfs -text`);
    }
    return [...rules].sort();
  }

  function mergeAttributes(existing, rules) {
    const source = String(existing || '');
    const known = new Set(source.split(/\r?\n/).map((line) => line.trim()).filter(Boolean));
    const missing = (rules || []).filter((line) => !known.has(line));
    if (!missing.length) return source;
    const prefix = source && !source.endsWith('\n') ? `${source}\n` : source;
    const marker = known.has('# 珞珈开源：网页大文件规则') ? '' : '# 珞珈开源：网页大文件规则\n';
    return `${prefix}${marker}${missing.join('\n')}\n`;
  }

  function parseUploadContext(doc) {
    const branchLink = doc.querySelector('.repository.file.editor.upload .breadcrumb a.section[href*="/src/branch/"]');
    const treePath = doc.querySelector('.repository.file.editor.upload #tree_path');
    if (!branchLink || !treePath) return null;
    const url = new URL(branchLink.href, doc.defaultView.location.href);
    const segments = url.pathname.split('/').filter(Boolean);
    const marker = segments.lastIndexOf('src');
    if (marker < 2 || segments[marker + 1] !== 'branch' || marker + 2 >= segments.length) return null;
    return {
      owner: decodeURIComponent(segments[marker - 2]),
      repo: decodeURIComponent(segments[marker - 1]),
      branch: segments.slice(marker + 2).map(decodeURIComponent).join('/'),
      treePath: treePath.value,
    };
  }

  function encodeBase64(value, win) {
    const bytes = new win.TextEncoder().encode(value);
    let binary = '';
    for (let i = 0; i < bytes.length; i += 0x8000) {
      binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    }
    return win.btoa(binary);
  }

  function decodeBase64(value, win) {
    const binary = win.atob(String(value || '').replace(/\s/g, ''));
    return new win.TextDecoder().decode(Uint8Array.from(binary, (char) => char.charCodeAt(0)));
  }

  async function ensureAttributes(doc, context, rules) {
    if (!rules.length) return {changed: false};
    const win = doc.defaultView;
    const base = (win.config && win.config.appSubUrl) || '';
    const resource = `${base}/api/v1/repos/${encodeURIComponent(context.owner)}/${encodeURIComponent(context.repo)}/contents/.gitattributes`;
    const headers = {Accept: 'application/json', 'Content-Type': 'application/json'};
    const csrf = win.config && win.config.csrfToken;
    if (csrf) headers['X-Csrf-Token'] = csrf;
    const current = await win.fetch(`${resource}?ref=${encodeURIComponent(context.branch)}`, {
      credentials: 'same-origin', headers,
    });
    let sha = null; let existing = '';
    if (current.status === 200) {
      const body = await current.json();
      sha = body.sha;
      existing = decodeBase64(body.content, win);
    } else if (current.status !== 404) {
      throw new Error(`读取 .gitattributes 失败（HTTP ${current.status}）`);
    }
    const merged = mergeAttributes(existing, rules);
    if (merged === existing) return {changed: false};
    const payload = {
      branch: context.branch,
      message: 'chore: 启用大文件存储',
      content: encodeBase64(merged, win),
    };
    if (sha) payload.sha = sha;
    const saved = await win.fetch(resource, {
      method: sha ? 'PUT' : 'POST', credentials: 'same-origin', headers,
      body: JSON.stringify(payload),
    });
    if (!saved.ok) {
      let detail = '';
      try { detail = (await saved.json()).message || ''; } catch { /* response is not JSON */ }
      throw new Error(detail || `保存大文件规则失败（HTTP ${saved.status}）`);
    }
    const result = await saved.json();
    return {changed: true, commitSha: result.commit && result.commit.sha};
  }

  function enhance(doc) {
    const form = doc.querySelector('.repository.file.editor.upload form.repo-file-upload');
    const dropzone = form?.querySelector('.dropzone');
    const context = form && parseUploadContext(doc);
    if (!form || !dropzone || !context || form.dataset.luojiaLfs) return;
    form.dataset.luojiaLfs = 'true';
    const files = new Map();

    const help = doc.createElement('div');
    help.className = 'ui info message lj-lfs-help';
    help.innerHTML = '<strong>上传一个文件（最大 100 MB）</strong><p>Word、PPT、PDF、图片、压缩包和超过 10 MB 的文件会自动使用大文件存储。保存后仍然可以下载和查看以前的版本。</p>';
    dropzone.before(help);
    const status = doc.createElement('p');
    status.className = 'lj-lfs-status';
    status.setAttribute('role', 'status');
    status.setAttribute('aria-live', 'polite');
    dropzone.after(status);

    function accept(list, event) {
      const incoming = [...(list || [])];
      if (incoming.length > 1 || (incoming[0] && files.size && !files.has(incoming[0].name))) {
        event.preventDefault(); event.stopImmediatePropagation();
        status.textContent = '一次只能上传一个文件；如需更换，请刷新页面后重新选择。';
        return false;
      }
      const tooLarge = incoming.find((file) => file.size > MAX_FILE_BYTES);
      if (tooLarge) {
        event.preventDefault(); event.stopImmediatePropagation();
        status.textContent = `${tooLarge.name} 超过 100 MB，未开始上传。`;
        return false;
      }
      incoming.forEach((file) => files.set(file.name, {name: file.name, size: file.size}));
      if (incoming[0]) {
        status.textContent = shouldUseLfs(incoming[0])
          ? '这个文件会使用大文件存储；点击保存后生成一个新版本。'
          : '文件大小符合要求；点击保存后生成一个新版本。';
      }
      return true;
    }

    form.addEventListener('change', (event) => {
      if (event.target?.files && !accept(event.target.files, event)) event.target.value = '';
    }, true);
    dropzone.addEventListener('drop', (event) => accept(event.dataTransfer?.files, event), true);

    let prepared = false;
    form.addEventListener('submit', async (event) => {
      if (prepared || event.defaultPrevented) return;
      const rules = rulesForFiles([...files.values()], context.treePath);
      if (!rules.length) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      const choice = form.querySelector('[name="commit_choice"]:checked');
      if (choice?.value === 'commit-to-new-branch') {
        status.textContent = '首次启用大文件存储时，请选择“直接保存到当前分支”；启用后可以再使用新分支。';
        return;
      }
      const button = form.querySelector('#commit-button');
      if (button) button.disabled = true;
      form.setAttribute('aria-busy', 'true');
      status.textContent = '正在准备大文件存储规则…';
      try {
        const result = await ensureAttributes(doc, context, rules);
        if (result.commitSha) {
          const lastCommit = form.querySelector('[name="last_commit"]');
          if (lastCommit) lastCommit.value = result.commitSha;
        }
        prepared = true;
        status.textContent = result.changed ? '规则已准备好，正在保存文件…' : '正在保存文件…';
        if (button) button.disabled = false;
        form.requestSubmit(button || undefined);
      } catch (error) {
        status.textContent = error.message || '大文件规则准备失败，请稍后重试。';
      } finally {
        if (!prepared) {
          if (button) button.disabled = false;
          form.removeAttribute('aria-busy');
        }
      }
    }, true);
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => enhance(document));
    else enhance(document);
  }
  if (typeof module !== 'undefined') module.exports = {
    MAX_FILE_BYTES, LARGE_FILE_BYTES, extension, shouldUseLfs, quoteAttributePattern,
    rulesForFiles, mergeAttributes, parseUploadContext, enhance,
  };
})();
