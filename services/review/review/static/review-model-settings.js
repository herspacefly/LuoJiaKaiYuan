'use strict';

(() => {
  const settings = document.getElementById('review-model-settings');
  if (!settings) return;

  const form = document.getElementById('review-model-form');
  const status = document.getElementById('review-model-status');
  const endpoint = '/platform/api/v1/review/ai-review/settings';
  const submit = form.querySelector('button[type="submit"]');
  let csrf = '';
  let loaded = false;
  let savedEndpoint = '';
  let savedProtocol = 'chat_completions';

  function showConfig(config) {
    savedEndpoint = config?.endpoint || '';
    savedProtocol = config?.protocol || 'chat_completions';
    form.elements.endpoint.value = savedEndpoint;
    form.elements.protocol.value = savedProtocol;
    form.elements.model.value = config?.model || '';
    form.elements.api_key.value = '';
    form.elements.api_key.placeholder = config?.has_key ? '已保存，留空沿用' : '';
    form.elements.enabled.checked = Boolean(config?.enabled);
  }

  document.addEventListener('luojia:review-session', (event) => {
    settings.hidden = event.detail?.user?.is_admin !== true;
    csrf = settings.hidden ? '' : event.detail.csrf_token;
  });

  settings.addEventListener('toggle', async () => {
    if (!settings.open || !csrf || loaded) return;
    status.textContent = '正在加载…';
    try {
      const response = await fetch(endpoint, {credentials: 'same-origin', cache: 'no-store'});
      if (!response.ok) throw new Error('SETTINGS_UNAVAILABLE');
      showConfig((await response.json()).settings);
      loaded = true;
      submit.disabled = false;
      status.textContent = '';
    } catch {
      status.textContent = '加载失败，请关闭设置后重新打开。';
    }
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!loaded || !csrf) return;
    const config = {
      endpoint: form.elements.endpoint.value.trim(),
      protocol: form.elements.protocol.value,
      model: form.elements.model.value.trim(),
      enabled: form.elements.enabled.checked,
    };
    const key = form.elements.api_key.value.trim();
    if (key) config.api_key = key;
    if (!key && (config.endpoint !== savedEndpoint || config.protocol !== savedProtocol || !form.elements.api_key.placeholder)) {
      status.textContent = '请填写该 API 地址的 Key。';
      form.elements.api_key.focus();
      return;
    }
    submit.disabled = true;
    try {
      const response = await fetch(endpoint, {
        method: 'PUT',
        credentials: 'same-origin',
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
        body: JSON.stringify(config),
      });
      if (!response.ok) throw new Error('SETTINGS_REJECTED');
      showConfig((await response.json()).settings);
      status.textContent = '已保存。';
      document.dispatchEvent(new CustomEvent('luojia:review-model-saved'));
    } catch {
      status.textContent = '保存失败，请检查模型地址、模型 ID 和 API Key。';
    } finally {
      submit.disabled = false;
    }
  });
})();
