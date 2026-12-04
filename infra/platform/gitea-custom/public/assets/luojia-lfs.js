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

  function lfsUploadUrl(context, base = '') {
    const query = new URLSearchParams({
      owner: context.owner, repo: context.repo, branch: context.branch,
      directory: context.treePath || '',
    });
    return `${base}/platform/lfs/upload?${query}`;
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

  function enhance(doc) {
    const form = doc.querySelector('.repository.file.editor.upload form.repo-file-upload');
    const dropzone = form?.querySelector('.dropzone');
    const context = form && parseUploadContext(doc);
    if (!form || !dropzone || !context || form.dataset.luojiaLfs) return;
    form.dataset.luojiaLfs = 'true';
    form.dataset.ljOnboardingTarget = 'upload-form';
    dropzone.dataset.ljOnboardingTarget = 'upload-dropzone';
    const files = new Map();

    const help = doc.createElement('div');
    help.className = 'ui info message lj-lfs-help';
    help.innerHTML = '<strong>上传一个文件（最大 100 MB）</strong><p>普通小文件可继续使用下方原生上传；Word、PPT、Excel 和其他大文件请使用专用 LFS 上传，保存后仍可下载和查看历史。</p>';
    const base = (doc.defaultView.config && doc.defaultView.config.appSubUrl) || '';
    const lfsLink = doc.createElement('a');
    lfsLink.className = 'ui primary button lj-lfs-upload-link';
    lfsLink.dataset.ljOnboardingTarget = 'upload-lfs';
    lfsLink.href = lfsUploadUrl(context, base);
    lfsLink.textContent = '使用 LFS 上传 Office 文档';
    help.append(lfsLink);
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
      const lfsFile = incoming.find(shouldUseLfs);
      if (lfsFile) {
        event.preventDefault(); event.stopImmediatePropagation();
        status.textContent = `${lfsFile.name} 应使用上方“LFS 上传 Office 文档”入口，未放入普通 Git 历史。`;
        lfsLink.focus();
        return false;
      }
      incoming.forEach((file) => files.set(file.name, {name: file.name, size: file.size}));
      if (incoming[0]) {
        status.textContent = '文件大小符合要求；点击保存后生成一个新版本。';
      }
      return true;
    }

    form.addEventListener('change', (event) => {
      if (event.target?.files && !accept(event.target.files, event)) event.target.value = '';
    }, true);
    dropzone.addEventListener('drop', (event) => accept(event.dataTransfer?.files, event), true);

  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => enhance(document));
    else enhance(document);
  }
  if (typeof module !== 'undefined') module.exports = {
    MAX_FILE_BYTES, LARGE_FILE_BYTES, extension, shouldUseLfs, quoteAttributePattern,
    rulesForFiles, mergeAttributes, lfsUploadUrl, parseUploadContext, enhance,
  };
})();
