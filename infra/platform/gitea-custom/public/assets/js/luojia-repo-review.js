(() => {
  'use strict';

  const {ljReviewOwner: owner, ljReviewRepo: name, ljReviewAccount: account} = document.currentScript?.dataset || {};
  const validName = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
  const tools = document.querySelector('.repository .repo-header > .flex-text-block:nth-child(2)');
  if (!tools || !validName.test(owner || '') || !validName.test(name || '') ||
      !/^[1-9]\d{0,15}$/.test(account || '') || !Number.isSafeInteger(Number(account))) return;

  const api = '/platform/api/v1/review';
  const reviewReturn = 'luojia-review:repository-submission';
  const previewPath = api + '/repositories/' + encodeURIComponent(owner) + '/' +
    encodeURIComponent(name) + '/submission-preview';
  const explanations = {
    ALREADY_PUBLIC: '此仓库已公开，无需发布审核。',
    ALREADY_PENDING: '此仓库已有待审申请，可前往发布审核查看进度。',
    WRITE_PERMISSION_REQUIRED: '你需要此仓库的推送权限才能申请发布。',
    NOT_FOUND: '当前账号无法访问这个仓库。',
    REVIEW_REPOSITORY_CHANGED: '仓库提交已变化，请重新核对后再提交。',
    REVIEW_AI_CONSENT_CHANGED: '静态审查设置已变化，请重新核对授权范围。',
    ACCOUNT_CHANGED: '站点账号已切换，请刷新仓库页面。',
    UNAUTHENTICATED: '请授权当前账号使用发布审核。',
  };

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  const entry = element('button', '申请发布审核', 'ui small button');
  entry.type = 'button';
  entry.dataset.ljRepoReview = '';
  entry.setAttribute('aria-haspopup', 'dialog');
  tools.prepend(entry);

  const dialog = element('dialog', '', 'lj-repo-review');
  const heading = element('h2', '申请发布审核');
  heading.id = 'lj-repo-review-title';
  dialog.setAttribute('aria-labelledby', heading.id);
  const repo = element('p', owner + '/' + name, 'lj-repo-review-repository');
  const form = element('form', '', 'ui form');
  const field = element('label', '发布说明');
  const summary = element('textarea');
  summary.rows = 4;
  summary.maxLength = 2000;
  summary.required = true;
  summary.placeholder = '说明版本要点和自测情况，便于审核员判断。';
  field.append(summary);
  const consentField = element('label', '', 'lj-repo-review-consent');
  consentField.hidden = true;
  const consent = element('input');
  consent.type = 'checkbox';
  const disclosure = element('span');
  consentField.append(consent, disclosure);
  const status = element('p', '', 'lj-repo-review-status');
  status.setAttribute('role', 'status');
  const actions = element('div', '', 'lj-repo-review-actions');
  const submit = element('button', '提交审核', 'ui primary button');
  submit.type = 'submit';
  submit.disabled = true;
  const authorize = element('a', '授权发布审核', 'ui primary button');
  authorize.href = '/review/';
  authorize.hidden = true;
  const reload = element('button', '重新核对', 'ui button');
  reload.type = 'button';
  reload.hidden = true;
  const progress = element('a', '查看审核进度', 'ui button');
  progress.href = '/review/';
  progress.hidden = true;
  const close = element('button', '关闭', 'ui button');
  close.type = 'button';
  actions.append(submit, authorize, reload, progress, close);
  form.append(field, consentField, status, actions);
  dialog.append(heading, repo, form);
  document.body.append(dialog);

  let csrf;
  let preview;
  let generation = 0;
  let sending = false;

  async function request(path, options) {
    const response = await fetch(path, {credentials: 'same-origin', cache: 'no-store', redirect: 'error', ...options});
    const payload = await response.json().catch(() => null);
    if (!response.ok) throw new Error(response.status === 401 ? 'UNAUTHENTICATED' : payload?.error?.code);
    return payload;
  }

  async function verifyAccount() {
    const actual = await window.LuojiaAssistant?.readAccount();
    if (actual !== account) throw new Error('ACCOUNT_CHANGED');
  }

  function failure(error) {
    status.textContent = explanations[error.message] || '暂时无法完成申请，请重新核对后重试。';
    authorize.hidden = error.message !== 'UNAUTHENTICATED';
    progress.hidden = error.message !== 'ALREADY_PENDING';
    reload.hidden = ['UNAUTHENTICATED', 'ACCOUNT_CHANGED', 'ALREADY_PENDING', 'ALREADY_PUBLIC',
      'WRITE_PERMISSION_REQUIRED', 'NOT_FOUND'].includes(error.message);
  }

  function rememberReturn() {
    try {
      sessionStorage.setItem(reviewReturn, JSON.stringify({owner, name, account, until: Date.now() + 5 * 60_000}));
      return true;
    } catch {
      return false;
    }
  }

  async function prepare(resumed = false) {
    const current = ++generation;
    csrf = preview = null;
    field.hidden = false;
    submit.hidden = false;
    submit.disabled = true;
    authorize.hidden = reload.hidden = progress.hidden = consentField.hidden = true;
    consent.checked = false;
    status.textContent = '正在核对当前仓库…';
    let nativeVerified = false;
    try {
      await verifyAccount();
      nativeVerified = true;
      const session = await request(api + '/session');
      if (String(session?.user?.id) !== account || !session.csrf_token) {
        nativeVerified = false;
        throw new Error('UNAUTHENTICATED');
      }
      const candidate = await request(previewPath);
      if (current !== generation || !dialog.open) return;
      if (candidate?.repo?.owner !== owner || candidate.repo.name !== name || candidate.repo.private !== true ||
          !(candidate.commit_sha === null || /^[a-f0-9]{40,64}$/.test(candidate.commit_sha))) {
        throw new Error('INVALID_REPOSITORY');
      }
      csrf = session.csrf_token;
      preview = candidate;
      const profile = candidate.ai_review;
      if (profile?.consent_id && candidate.commit_sha) {
        disclosure.textContent = '允许将提交 ' + candidate.commit_sha.slice(0, 12) +
          ' 中通过本地预检的源码发送给 ' + profile.model + '（' + profile.destination +
          '）做静态审查。范围包括源码、代码相关配置和文档，总大小上限 192 KiB。审查建议仅审核员可见。';
        consentField.hidden = false;
      }
      status.textContent = candidate.commit_sha ? '本次申请基于提交 ' + candidate.commit_sha.slice(0, 12) + '。' : '仓库暂无提交。';
      submit.disabled = false;
      summary.focus();
    } catch (error) {
      if (current !== generation || !dialog.open) return;
      failure(error);
      if (!resumed && nativeVerified && error.message === 'UNAUTHENTICATED' && rememberReturn()) {
        status.textContent = '正在通过珞珈开源账号连接发布审核…';
        window.location.assign(authorize.href);
      }
    }
  }

  function open(resumed = false) {
    if (!dialog.open) dialog.showModal();
    void prepare(resumed);
  }

  entry.addEventListener('click', () => open());
  reload.addEventListener('click', () => prepare());
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('cancel', (event) => { if (sending) event.preventDefault(); });
  dialog.addEventListener('close', () => {
    generation++;
    csrf = preview = null;
    summary.value = '';
    entry.focus();
  });
  authorize.addEventListener('click', rememberReturn);

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const explanation = summary.value.trim();
    if (sending || !csrf || !preview || !explanation) return;
    sending = submit.disabled = close.disabled = true;
    status.textContent = '正在提交…';
    try {
      await verifyAccount();
      const payload = {owner, name, summary: explanation, expected_commit_sha: preview.commit_sha};
      if (consent.checked && preview.ai_review?.consent_id) payload.ai_review_consent = preview.ai_review.consent_id;
      await request(api + '/requests', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
        body: JSON.stringify(payload),
      });
      status.textContent = '申请已提交，等待审核。';
      field.hidden = consentField.hidden = submit.hidden = true;
      progress.hidden = false;
      progress.focus();
    } catch (error) {
      failure(error);
    } finally {
      csrf = preview = null;
      sending = close.disabled = false;
    }
  });

  const url = new URL(location.href);
  if (url.searchParams.get('review') === 'prepare-publication') {
    url.searchParams.delete('review');
    history.replaceState(history.state, '', url);
    open(true);
  }
})();
