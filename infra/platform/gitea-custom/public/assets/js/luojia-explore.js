/**
 * Language and topic filters for the repository explorer.
 *
 * The anonymous explorer cannot call the Gitea API, so the option lists come
 * from the public landing snapshot that the landing timer refreshes.
 */
(() => {
  'use strict';
  const form = document.getElementById('lj-explore-filters');
  if (!form) return;
  const status = document.getElementById('lj-filter-status');
  const language = document.getElementById('lj-filter-language');
  const topics = document.getElementById('lj-topic-options');
  const topicInput = form.querySelector('input[name="q"]');
  const topicFlag = form.querySelector('input[name="topic"]');

  const setStatus = (text, kind) => {
    if (!status) return;
    status.textContent = text || '';
    status.className = 'lj-filter-status' + (kind ? ' ' + kind : '');
  };

  const option = (value, label) => {
    const node = document.createElement('option');
    node.value = value;
    node.textContent = label;
    return node;
  };

  setStatus('正在载入语言与主题标签…');
  fetch('/assets/app/landing.json', { credentials: 'same-origin' })
    .then((response) => {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json();
    })
    .then((data) => {
      const languages = Array.isArray(data.languages) ? data.languages : [];
      const topicRows = Array.isArray(data.topics) ? data.topics : [];
      for (const item of languages) {
        if (!item || typeof item.name !== 'string' || !item.name) continue;
        const node = option(item.name, item.name + '（' + item.count + '）');
        if (language && language.dataset.current === item.name) node.selected = true;
        language?.append(node);
      }
      for (const item of topicRows) {
        if (!item || typeof item.name !== 'string' || !item.name) continue;
        topics?.append(option(item.name, item.name + '（' + item.count + '）'));
      }
      if (!topicRows.length) {
        setStatus('暂无公开主题标签，可直接输入主题名后筛选。');
      } else {
        setStatus('共 ' + topicRows.length + ' 个主题标签、' + languages.length + ' 种语言。');
      }
    })
    .catch(() => {
      setStatus('标签载入失败，可直接输入语言代码或主题名后筛选。', 'error');
    });

  form.addEventListener('submit', () => {
    if (topicFlag && topicInput && !topicInput.value.trim()) topicFlag.disabled = true;
    setStatus('正在筛选…');
  });
})();