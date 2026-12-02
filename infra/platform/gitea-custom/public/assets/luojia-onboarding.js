/* New-user guidance for the LuoJia Gitea UI. Progressive enhancement only. */
(() => {
  'use strict';

  const VERSION = 'v1';
  const PREFIX = `luojia:onboarding:${VERSION}:`;
  const PROFILE_STEPS = Object.freeze({
    novice: ['create-menu', 'create-repository', 'repository-form', 'upload-entry', 'upload-form', 'file-actions', 'history-entry', 'help-entry'],
    basic: ['create-menu', 'create-repository', 'repository-form', 'upload-entry', 'upload-form', 'history-entry', 'help-entry'],
    experienced: [],
  });
  const STEP_COPY = Object.freeze({
    'create-menu': {
      eyebrow: '第 1 步', title: '从“＋”开始一个项目',
      body: '仓库可以理解成一个带历史记录的项目文件夹。点击右上角“＋”，我们先创建一个仓库。',
      action: '请点击高亮的“＋”', fallback: '前往仪表板后，打开右上角“＋”菜单。',
    },
    'create-repository': {
      eyebrow: '第 2 步', title: '选择“新建仓库”',
      body: '新仓库默认是私有的，只有你和获准的协作者能看到。以后需要公开时再提交发布审核。',
      action: '请点击“新建仓库”', fallback: '也可以直接打开新建仓库页面。', href: '/repo/create',
    },
    'repository-form': {
      eyebrow: '第 3 步', title: '给项目起一个清楚的名字',
      body: '填写仓库名称和一句简介。系统会默认创建 README，它就像项目首页上的说明卡。',
      action: '填写后点击“一键创建仓库”', fallback: '先进入新建仓库页面，填写名称和简介。', href: '/repo/create',
    },
    'upload-entry': {
      eyebrow: '第 4 步', title: '不会命令行也能上传',
      body: '在仓库页面找到“上传文件”。普通文件和 Office 文档都可以从网页开始上传，单个文件最大 100 MB。',
      action: '请点击“上传文件”', fallback: '请先打开你刚创建的仓库，再找到“上传文件”。',
    },
    'upload-form': {
      eyebrow: '第 5 步', title: '选择文件并保存一个版本',
      body: '选好文件后填写简短的版本说明，例如“上传第一次汇报稿”，再保存。一次改动就是一个可追踪的版本。',
      action: '选择文件并提交', fallback: '进入仓库的上传页面后继续。',
    },
    'file-actions': {
      eyebrow: '第 6 步', title: '在网页里查看或修改文件',
      body: '文本文件可以在线编辑；DOCX、XLSX、PPTX 可以进入 Office 预览/编辑；PDF 可以直接预览。',
      action: '试试高亮的预览或编辑区域', fallback: '上传完成后，请点击仓库中的文件名打开文件页面。',
    },
    'history-entry': {
      eyebrow: '第 7 步', title: '提交记录就是版本历史',
      body: '每次保存都会留下时间、作者和说明。以后改错了，可以从这里找到以前的内容。',
      action: '打开“提交”或历史入口', fallback: '回到仓库页面，找到“提交”或时钟形状的历史入口。',
    },
    'help-entry': {
      eyebrow: '最后一步', title: '忘记了也没有关系',
      body: '用户菜单里的“帮助与新手引导”会一直保留。你可以随时查看说明或重新播放教学。',
      action: '打开帮助，完成教学', fallback: '从右上角头像菜单打开“帮助与新手引导”。',
    },
  });

  function storageKey(username) {
    return `${PREFIX}${encodeURIComponent(String(username || '').trim())}`;
  }

  function appBase(win) {
    return (win.config && win.config.appSubUrl) || '';
  }

  function stripBase(pathname, base) {
    if (base && pathname.startsWith(`${base}/`)) return pathname.slice(base.length);
    return pathname || '/';
  }

  function routeKind(location, base = '') {
    const path = stripBase(location?.pathname || '/', base).replace(/\/+$/, '') || '/';
    if (path === '/repo/create') return 'repository-form';
    if (path.includes('/_upload/')) return 'upload-form';
    if (path.includes('/src/branch/') || path.includes('/src/commit/')) return 'file-actions';
    if (path.includes('/commits/')) return 'history';
    if (/^\/[^/]+\/[^/]+$/.test(path)) return 'repository';
    return path === '/' ? 'dashboard' : 'other';
  }

  function safeParse(value) {
    try {
      const parsed = JSON.parse(value);
      return parsed && typeof parsed === 'object' ? parsed : null;
    } catch {
      return null;
    }
  }

  function loadState(storage, username) {
    try {
      const state = safeParse(storage?.getItem(storageKey(username)));
      if (state?.version !== VERSION || !['active', 'paused', 'skipped', 'completed'].includes(state.status)) return null;
      if (state.profile !== null && state.profile !== undefined && !Object.hasOwn(PROFILE_STEPS, state.profile)) return null;
      if (state.status === 'active') {
        const steps = PROFILE_STEPS[state.profile];
        if (!steps || !steps.includes(state.step)) return null;
      }
      return state;
    } catch {
      return null;
    }
  }

  function saveState(storage, username, state) {
    try {
      storage?.setItem(storageKey(username), JSON.stringify({...state, version: VERSION, updatedAt: new Date().toISOString()}));
      return true;
    } catch {
      return false;
    }
  }

  function removeState(storage, username) {
    try { storage?.removeItem(storageKey(username)); } catch { /* storage is optional */ }
  }

  function storageAvailable(storage) {
    if (!storage) return false;
    const probe = `${PREFIX}__probe__`;
    let previous = null;
    try {
      previous = storage.getItem(probe);
      storage.setItem(probe, '1');
      if (previous === null) storage.removeItem(probe);
      else storage.setItem(probe, previous);
      return true;
    } catch {
      try {
        if (previous === null) storage.removeItem(probe);
        else storage.setItem(probe, previous);
      } catch { /* storage is unavailable */ }
      return false;
    }
  }

  function element(doc, tag, className, text) {
    const node = doc.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(doc, text, className = '') {
    const node = element(doc, 'button', `lj-onboarding-button ${className}`.trim(), text);
    node.type = 'button';
    return node;
  }

  function trapFocus(container, event) {
    if (event.key !== 'Tab') return;
    const focusable = [...container.querySelectorAll('a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])')]
      .filter((node) => !node.hidden && node.getAttribute('aria-hidden') !== 'true');
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && container.ownerDocument.activeElement === first) {
      event.preventDefault(); last.focus();
    } else if (!event.shiftKey && container.ownerDocument.activeElement === last) {
      event.preventDefault(); first.focus();
    }
  }

  function userFromPage(doc) {
    return doc.querySelector('[data-lj-onboarding-user]')?.dataset.ljOnboardingUser ||
      doc.querySelector('[data-signed-in-username]')?.dataset.signedInUsername || '';
  }

  function targetFor(doc, stepId) {
    if (!Object.hasOwn(STEP_COPY, stepId)) return null;
    const explicit = doc.querySelector(`[data-lj-onboarding-target="${stepId}"]`);
    if (explicit) return explicit;
    const selectors = {
      'create-menu': '.navbar-right .ui.dropdown.jump.item:has(a[href$="/repo/create"])',
      'create-repository': '.navbar-right a[href$="/repo/create"]',
      'repository-form': '.repository.new-repo form',
      'upload-entry': 'a[href*="/_upload/"], a[href*="/upload/"]',
      'upload-form': '.repository.file.editor.upload form.repo-file-upload',
      'file-actions': '.file-header .file-actions',
      'history-entry': 'a[href*="/commits/branch/"], a[href*="/commits/commit/"], a[href$="/commits"]',
      'help-entry': '[data-lj-help-open]',
    };
    try { return doc.querySelector(selectors[stepId] || 'html[data-never-match]'); } catch { return null; }
  }

  function normalizeStateForRoute(state, location, base) {
    if (!state || state.status !== 'active') return state;
    const kind = routeKind(location, base);
    if (kind === 'repository-form' && ['upload-entry', 'upload-form'].includes(state.step)) {
      return {...state, step: 'repository-form'};
    }
    if (kind === 'repository' && state.step === 'repository-form') return {...state, step: 'upload-entry'};
    if (kind === 'upload-form' && state.step === 'upload-entry') return {...state, step: 'upload-form'};
    if (kind === 'file-actions' && ['upload-form', 'upload-entry'].includes(state.step)) return {...state, step: 'file-actions'};
    return state;
  }

  function init(doc = document) {
    const win = doc.defaultView;
    const username = userFromPage(doc);
    if (!win || !username || doc.documentElement.dataset.ljOnboardingReady) return null;
    doc.documentElement.dataset.ljOnboardingReady = 'true';
    let storage = null;
    try { storage = win.localStorage; } catch { /* private mode or policy may disable storage */ }
    const canPersist = storageAvailable(storage);
    const base = appBase(win);
    const storedState = canPersist ? loadState(storage, username) : null;
    let state = normalizeStateForRoute(storedState, win.location, base);
    if (storedState && state.step !== storedState.step) saveState(storage, username, state);
    let cleanupStep = () => {};
    let restoreFocus = null;

    function persist(next) {
      state = next;
      saveState(storage, username, state);
    }

    function clearLayer(name) {
      doc.querySelectorAll(`[data-lj-onboarding-layer="${name}"]`).forEach((node) => node.remove());
    }

    function closeWelcome(choice = 'later') {
      clearLayer('welcome');
      if (choice === 'experienced') {
        persist({status: 'completed', profile: choice, step: null});
        restoreFocus?.focus?.();
        return;
      }
      if (choice === 'later') {
        persist({status: 'paused', profile: null, step: null});
        restoreFocus?.focus?.();
        return;
      }
      const steps = PROFILE_STEPS[choice] || PROFILE_STEPS.novice;
      persist({status: 'active', profile: choice, step: steps[0]});
      renderStep();
    }

    function showWelcome() {
      if (doc.querySelector('[data-lj-onboarding-layer="welcome"]')) return;
      restoreFocus = doc.activeElement;
      const backdrop = element(doc, 'div', 'lj-onboarding-backdrop');
      backdrop.dataset.ljOnboardingLayer = 'welcome';
      const dialog = element(doc, 'section', 'lj-onboarding-welcome');
      dialog.setAttribute('role', 'dialog');
      dialog.setAttribute('aria-modal', 'true');
      dialog.setAttribute('aria-labelledby', 'lj-onboarding-welcome-title');
      dialog.append(element(doc, 'span', 'lj-onboarding-kicker', '欢迎来到珞珈开源'));
      const title = element(doc, 'h2', '', `${username}，我们从你熟悉的地方开始`);
      title.id = 'lj-onboarding-welcome-title';
      dialog.append(title, element(doc, 'p', 'lj-onboarding-lead', '你以前使用过 GitHub 或 Git 吗？选择只会改变教学内容，不会限制任何功能。'));
      const choices = element(doc, 'div', 'lj-onboarding-choices');
      const definitions = [
        ['novice', '从来没有', '从创建仓库开始，一步一步带我操作'],
        ['basic', '用过基础功能', '只提示创建、上传和版本历史'],
        ['experienced', '已经熟悉', '不用自动教学，只保留帮助入口'],
      ];
      for (const [value, heading, description] of definitions) {
        const choice = button(doc, '', 'lj-onboarding-choice');
        choice.dataset.ljOnboardingProfile = value;
        choice.append(element(doc, 'strong', '', heading), element(doc, 'span', '', description));
        choice.addEventListener('click', () => closeWelcome(value));
        choices.append(choice);
      }
      const later = button(doc, '稍后再说', 'lj-onboarding-link-button');
      later.addEventListener('click', () => closeWelcome('later'));
      dialog.append(choices, later);
      backdrop.append(dialog);
      doc.body.append(backdrop);
      dialog.querySelector('button')?.focus();
      backdrop.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') closeWelcome('later');
        trapFocus(dialog, event);
      });
    }

    function stepsForState() {
      return PROFILE_STEPS[state?.profile] || PROFILE_STEPS.novice;
    }

    function completeTour() {
      cleanupStep();
      persist({...state, status: 'completed', step: null});
      clearLayer('step');
      showHelp(true);
    }

    function move(delta) {
      const steps = stepsForState();
      const current = Math.max(0, steps.indexOf(state.step));
      const next = current + delta;
      if (next >= steps.length) { completeTour(); return; }
      if (next < 0) return;
      persist({...state, status: 'active', step: steps[next]});
      renderStep();
    }

    function pauseTour() {
      cleanupStep();
      persist({...state, status: 'paused'});
      clearLayer('step');
      restoreFocus?.focus?.();
    }

    function attachAdvance(target, stepId) {
      const eventName = ['repository-form', 'upload-form'].includes(stepId) ? 'submit' : 'click';
      const handler = (event) => {
        if (eventName === 'click') {
          win.setTimeout(() => move(1), 0);
          return;
        }
        // Wait until every native/custom submit listener has run. A validation or
        // server-side helper may cancel the event; cancelled submissions must not
        // make the teaching state pretend that the operation succeeded.
        win.queueMicrotask(() => {
          if (!event.defaultPrevented) move(1);
        });
      };
      target.addEventListener(eventName, handler, {once: true});
      return () => target.removeEventListener(eventName, handler);
    }

    function position(target, spotlight, popover) {
      popover.classList.remove('lj-onboarding-popover-centered');
      if (!target) {
        spotlight.hidden = true;
        popover.classList.add('lj-onboarding-popover-centered');
        return;
      }
      const rect = target.getBoundingClientRect();
      if (!rect.width || !rect.height) {
        spotlight.hidden = true;
        popover.classList.add('lj-onboarding-popover-centered');
        return;
      }
      spotlight.hidden = false;
      spotlight.style.setProperty('--lj-tour-left', `${Math.max(8, rect.left - 6)}px`);
      spotlight.style.setProperty('--lj-tour-top', `${Math.max(8, rect.top - 6)}px`);
      spotlight.style.setProperty('--lj-tour-width', `${Math.min(win.innerWidth - 16, rect.width + 12)}px`);
      spotlight.style.setProperty('--lj-tour-height', `${rect.height + 12}px`);
      const popWidth = Math.min(360, win.innerWidth - 24);
      const popHeight = popover.getBoundingClientRect().height || 280;
      const below = rect.bottom + 18;
      const above = rect.top - popHeight - 18;
      const top = below + popHeight + 12 <= win.innerHeight
        ? below
        : Math.max(12, Math.min(above, win.innerHeight - popHeight - 12));
      const left = Math.min(Math.max(12, rect.left), win.innerWidth - popWidth - 12);
      popover.style.left = `${left}px`;
      popover.style.top = `${top}px`;
    }

    function renderStep() {
      cleanupStep();
      clearLayer('step');
      if (!state || state.status !== 'active' || !state.step) return;
      const copy = STEP_COPY[state.step];
      if (!copy) { completeTour(); return; }
      const target = targetFor(doc, state.step);
      const layer = element(doc, 'div', 'lj-onboarding-tour');
      layer.dataset.ljOnboardingLayer = 'step';
      const spotlight = element(doc, 'div', 'lj-onboarding-spotlight');
      spotlight.setAttribute('aria-hidden', 'true');
      const popover = element(doc, 'section', 'lj-onboarding-popover');
      popover.setAttribute('role', 'dialog');
      popover.setAttribute('aria-live', 'polite');
      popover.setAttribute('aria-labelledby', 'lj-onboarding-step-title');
      const steps = stepsForState();
      const index = Math.max(0, steps.indexOf(state.step));
      const header = element(doc, 'div', 'lj-onboarding-popover-header');
      header.append(element(doc, 'span', 'lj-onboarding-kicker', copy.eyebrow), element(doc, 'span', 'lj-onboarding-progress', `${index + 1} / ${steps.length}`));
      const close = button(doc, '×', 'lj-onboarding-close');
      close.setAttribute('aria-label', '退出新手引导');
      close.addEventListener('click', pauseTour);
      header.append(close);
      const title = element(doc, 'h2', '', copy.title);
      title.id = 'lj-onboarding-step-title';
      const body = element(doc, 'p', '', copy.body);
      body.id = 'lj-onboarding-step-body';
      const instruction = element(doc, 'p', 'lj-onboarding-action', target ? copy.action : copy.fallback);
      instruction.id = 'lj-onboarding-step-action';
      popover.setAttribute('aria-describedby', `${body.id} ${instruction.id}`);
      const controls = element(doc, 'div', 'lj-onboarding-controls');
      const previous = button(doc, '上一步', 'lj-onboarding-secondary');
      previous.disabled = index === 0;
      previous.addEventListener('click', () => move(-1));
      const skip = button(doc, '跳过教学', 'lj-onboarding-link-button');
      skip.addEventListener('click', () => {
        persist({...state, status: 'skipped', step: null});
        cleanupStep();
        clearLayer('step');
        restoreFocus?.focus?.();
      });
      const next = button(doc, index === steps.length - 1 ? '完成' : '下一步', 'lj-onboarding-primary');
      next.addEventListener('click', () => move(1));
      controls.append(previous, skip, next);
      if (!target && copy.href) {
        const go = element(doc, 'a', 'lj-onboarding-go', '打开对应页面');
        go.href = `${base}${copy.href}`;
        instruction.append(' ', go);
      }
      popover.append(header, title, body, instruction, controls);
      layer.append(spotlight, popover);
      doc.body.append(layer);
      position(target, spotlight, popover);
      const detachAdvance = target ? attachAdvance(target, state.step) : () => {};
      const update = () => position(target, spotlight, popover);
      win.addEventListener('resize', update, {passive: true});
      win.addEventListener('scroll', update, {passive: true});
      cleanupStep = () => {
        detachAdvance();
        win.removeEventListener('resize', update);
        win.removeEventListener('scroll', update);
      };
      popover.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') pauseTour();
        if (event.key === 'ArrowRight') move(1);
        if (event.key === 'ArrowLeft') move(-1);
      });
      title.tabIndex = -1;
      title.focus({preventScroll: true});
    }

    function helpSection(title, body) {
      const section = element(doc, 'section', 'lj-help-section');
      section.append(element(doc, 'h3', '', title), element(doc, 'p', '', body));
      return section;
    }

    function showHelp(tourFinished = false) {
      clearLayer('help');
      restoreFocus = doc.activeElement;
      const backdrop = element(doc, 'div', 'lj-help-backdrop');
      backdrop.dataset.ljOnboardingLayer = 'help';
      const panel = element(doc, 'aside', 'lj-help-panel');
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-modal', 'true');
      panel.setAttribute('aria-labelledby', 'lj-help-title');
      const top = element(doc, 'div', 'lj-help-top');
      const heading = element(doc, 'div');
      heading.append(element(doc, 'span', 'lj-onboarding-kicker', tourFinished ? '教学完成' : '随时回来看看'));
      const title = element(doc, 'h2', '', tourFinished ? '你已经会完成最基本的操作了' : '帮助与新手引导');
      title.id = 'lj-help-title';
      heading.append(title);
      const close = button(doc, '×', 'lj-onboarding-close');
      close.setAttribute('aria-label', '关闭帮助');
      const closeHelp = () => { backdrop.remove(); restoreFocus?.focus?.(); };
      close.addEventListener('click', closeHelp);
      top.append(heading, close);
      const content = element(doc, 'div', 'lj-help-content');
      content.append(
        helpSection('第一次使用', '先建一个私有仓库。仓库就是带有历史记录的项目文件夹，README 是项目首页说明。'),
        helpSection('上传与修改文件', '仓库页可以直接上传文件。文本、PDF 和 Office 文档会根据类型提供预览、下载或在线编辑入口。'),
        helpSection('版本历史', '一次“提交”就是一个存档点。提交记录会保存作者、时间和说明，方便比较或找回以前的版本。'),
        helpSection('遇到问题', '先看页面上的红色提示；刷新不会删除已经成功保存的版本。仍无法解决时，把错误文字和操作步骤发给维护同学。'),
      );
      const actions = element(doc, 'div', 'lj-help-actions');
      const restart = button(doc, '重新开始新手引导', 'lj-onboarding-primary');
      restart.addEventListener('click', () => {
        removeState(storage, username);
        state = null;
        closeHelp();
        showWelcome();
      });
      const dismiss = button(doc, '关闭', 'lj-onboarding-secondary');
      dismiss.addEventListener('click', closeHelp);
      actions.append(restart, dismiss);
      panel.append(top, content, actions);
      backdrop.append(panel);
      doc.body.append(backdrop);
      close.focus();
      backdrop.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') closeHelp();
        trapFocus(panel, event);
      });
    }

    doc.querySelectorAll('[data-lj-help-open]').forEach((entry) => {
      entry.addEventListener('click', (event) => { event.preventDefault(); showHelp(false); });
    });

    if (state && state.status === 'active') {
      const normalized = normalizeStateForRoute(state, win.location, base);
      if (normalized.step !== state.step) persist(normalized);
      renderStep();
    } else if (!state && canPersist) {
      showWelcome();
    }
    return {getState: () => state, showWelcome, showHelp, renderStep, pauseTour};
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => init(document));
    else init(document);
  }
  if (typeof module !== 'undefined') module.exports = {
    VERSION, PROFILE_STEPS, STEP_COPY, storageKey, routeKind, safeParse, loadState, saveState,
    removeState, storageAvailable, trapFocus, userFromPage, targetFor, normalizeStateForRoute, init,
  };
})();
