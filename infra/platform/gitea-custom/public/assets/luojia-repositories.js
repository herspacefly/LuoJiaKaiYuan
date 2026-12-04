/* Native Gitea forms remain the authorization, CSRF and migration task boundary. */
(() => {
  'use strict';

  function sourceName(value) {
    try {
      const url = new URL(value.trim());
      if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password || url.search || url.hash) return '';
      const name = decodeURIComponent(url.pathname.replace(/\/+$/, '').split('/').pop()).replace(/\.git$/i, '');
      return /^[A-Za-z0-9_.-]{1,100}$/.test(name) && !name.includes('..') ? name : '';
    } catch {
      return '';
    }
  }

  function enhance(doc) {
    const page = doc.querySelector('.repository.new-repo, .repository.migrate');
    const form = page?.querySelector('form');
    if (!form || form.dataset.luojiaRepositories) return;
    const name = form.querySelector('[name="repo_name"]');
    const source = form.querySelector('[name="clone_addr"]');
    const submit = form.querySelector('button[type="submit"]');
    if (!name || !submit) return;
    form.dataset.luojiaRepositories = 'true';
    form.dataset.ljOnboardingTarget = 'repository-form';
    name.dataset.ljOnboardingTarget = 'repository-name';
    submit.dataset.ljOnboardingTarget = 'repository-submit';
    const failed = Boolean(page.querySelector('.negative.message:not(.tw-hidden), .field.error'));

    const hint = doc.createElement('p');
    hint.textContent = source
      ? '粘贴源仓库地址后点击迁移。系统自动获取代码、分支和标签，并显示迁移结果。私有仓库请在高级选项中填写凭据。新仓库一律以私有创建，公开需通过发布审核。'
      : '填写仓库名称和描述后创建。默认初始化 README。新仓库以私有创建，可从仓库页申请发布审核。';
    form.prepend(hint);
    const status = doc.createElement('p');
    status.setAttribute('role', 'status');
    status.setAttribute('aria-live', 'polite');
    form.append(status);

    if (source) {
      let edited = Boolean(name.value);
      let generated = '';
      name.addEventListener('input', (event) => { if (event.isTrusted) edited = Boolean(name.value); });
      source.addEventListener('input', () => {
        if (!edited || !name.value || name.value === generated) {
          generated = sourceName(source.value);
          if (generated) {
            name.value = generated;
            name.dispatchEvent(new Event('input', {bubbles: true}));
          }
        }
      });
      source.placeholder = 'https://github.com/用户名/仓库名.git';
    } else if (!failed) {
      const init = form.querySelector('[name="auto_init"]');
      if (init && !init.disabled && !init.checked) {
        init.checked = true;
        init.dispatchEvent(new Event('change', {bubbles: true}));
      }
      // 评分要求：仓库名称与简介均为必填项，简介用于检索与审核判断。
      const description = form.querySelector('[name="description"]');
      if (description && !description.disabled) {
        description.dataset.ljOnboardingTarget = 'repository-description';
        description.required = true;
        description.placeholder = '简要说明项目用途';
        description.setAttribute('aria-required', 'true');
        const label = description.closest('.field')?.querySelector('label');
        if (label && !label.dataset.luojiaRequired) {
          label.dataset.luojiaRequired = 'true';
          label.insertAdjacentText('beforeend', '（必填）');
        }
      }
    }

    const advanced = doc.createElement('details');
    const summary = doc.createElement('summary');
    summary.textContent = '高级选项（可选）';
    advanced.append(summary);
    // Keep owner and visibility visible. Move only optional fields, never CSRF
    // inputs or required controls; native validation errors remain visible.
    for (const field of [...form.children]) {
      if (!field.matches('.field') || field.contains(submit) || field.querySelector('[required]') ||
          field.querySelector('[name="uid"], [name="repo_name"], [name="clone_addr"], [name="private"]')) continue;
      if (field.querySelector('input, select, textarea')) advanced.append(field);
    }
    if (advanced.children.length > 1) {
      advanced.open = failed || Boolean(advanced.querySelector('.error'));
      submit.closest('.field').before(advanced);
    }
    submit.textContent = source ? '一键迁移仓库' : '一键创建仓库';
    let busy = false;
    form.addEventListener('submit', (event) => {
      if (event.defaultPrevented) return;
      if (busy) { event.preventDefault(); return; }
      busy = true;
      form.setAttribute('aria-busy', 'true');
      status.textContent = source ? '正在提交迁移任务，请勿重复点击…' : '正在创建仓库，请勿重复点击…';
      queueMicrotask(() => {
        if (event.defaultPrevented) reset();
      });
    });
    function reset() {
      busy = false;
      form.removeAttribute('aria-busy');
      status.textContent = '';
    }
    doc.defaultView.addEventListener('pageshow', reset);
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => enhance(document));
    else enhance(document);
  }
  if (typeof module !== 'undefined') module.exports = {sourceName, enhance};
})();
