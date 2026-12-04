/* New-user guidance for the LuoJia Gitea UI. Progressive enhancement only. */
(() => {
  'use strict';

  const VERSION = 'v1';
  const PREFIX = `luojia:onboarding:${VERSION}:`;
  const PROFILE_STEPS = Object.freeze({
    novice: ['workspace', 'create-repository', 'repository-form', 'upload-entry', 'upload-form', 'file-actions', 'history-entry', 'help-entry'],
    basic: ['create-repository', 'repository-form', 'upload-entry', 'upload-form', 'history-entry', 'help-entry'],
    experienced: [],
  });
  const STEP_COPY = Object.freeze({
    workspace: {
      title: '从工作台开始',
      body: '工作台左侧是仓库和协作工具，还可以在首页查看动态和使用 AI 工作台。顶部可新建项目，也可导入已有仓库。',
      action: '先认识这两个入口，然后继续。', fallback: '打开工作台，找到顶部的仓库操作。', href: '/',
    },
    'create-repository': {
      title: '点击「新建仓库」',
      body: '新仓库默认是私有的，只有你和获准的协作者能看到。以后需要公开时再提交发布审核。',
      action: '点击高亮的「新建仓库」。', fallback: '从工作台顶部进入，或直接打开新建仓库页面。', href: '/repo/create',
    },
    'repository-form': {
      title: '填写名称和简介',
      body: '填写仓库名称和描述，保留默认的 README，再点击「一键创建仓库」。README 会显示在项目首页。',
      action: '创建成功后会在仓库页继续。', fallback: '进入新建仓库页面后继续。', href: '/repo/create',
    },
    'upload-entry': {
      title: '打开「上传文件」',
      body: '在仓库「代码」页切到可写分支，从文件列表上方的添加文件菜单选择「上传文件」。',
      action: '打开上传页面后继续。', fallback: '回到刚创建的仓库，在「代码」页找添加文件入口。',
    },
    'upload-form': {
      title: '选择文件并保存一个版本',
      body: '选好文件后填写简短的版本说明，例如“上传第一次汇报稿”，再保存。一次改动就是一个可追踪的版本。',
      action: '选择文件并提交', fallback: '进入仓库的上传页面后继续。',
    },
    'file-actions': {
      title: '在网页里查看或修改文件',
      body: '文本文件可以在线编辑；DOCX、XLSX、PPTX 可以进入 Office 预览/编辑；PDF 可以直接预览。',
      action: '打开文件后，试试预览或编辑操作。', fallback: '从仓库的文件列表打开一个文件。',
    },
    'history-entry': {
      title: '提交记录就是版本历史',
      body: '每次保存都会留下时间、作者和说明。以后改错了，可以从这里找到以前的内容。',
      action: '点击「提交」或文件的历史入口。', fallback: '回到仓库「代码」页，打开文件列表上方的提交记录。',
    },
    'help-entry': {
      title: '随时打开帮助',
      body: '工作台的「协作工具」和右上角「账户」菜单都有「帮助与新手引导」。',
      action: '打开帮助以完成引导。', fallback: '点击下面的「完成」打开帮助。',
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
    if (/^\/[^/]+\/[^/]+\/_upload\//.test(path)) return 'upload-form';
    if (/^\/[^/]+\/[^/]+\/src\/(branch|commit|tag)\//.test(path)) return 'file-actions';
    if (/^\/[^/]+\/[^/]+\/commits(?:\/|$)/.test(path)) return 'history';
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
      if (state.step === 'create-menu') state.step = state.profile === 'basic' ? 'create-repository' : 'workspace';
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

  function visibleTarget(node) {
    const win = node.ownerDocument.defaultView;
    for (let ancestor = node; ancestor; ancestor = ancestor.parentElement) {
      if (ancestor.hidden || ancestor.getAttribute('aria-hidden') === 'true') return false;
      const style = win.getComputedStyle(ancestor);
      if (style.display === 'none' || style.visibility === 'hidden') return false;
    }
    return true;
  }

  function targetFor(doc, stepId) {
    const selectors = {
      'repository-form': '.repository.new-repo [name="repo_name"]',
      'upload-entry': '.repository .repo-add-file:has(a[href*="/_upload/"])',
      'upload-form': '.repository.file.editor.upload form.repo-file-upload',
      'file-actions': '#repo-files-table .repo-file-cell.name a[href*="/src/"], .file-header .file-actions',
      'history-entry': '.repository-menu a[href*="/commits/"], .file-header a[href*="/commits/"]',
    };
    if (!Object.hasOwn(STEP_COPY, stepId)) return null;
    const key = {'repository-form': 'repository-name', 'upload-form': 'upload-dropzone'}[stepId] || stepId;
    const explicit = `[data-lj-onboarding-target="${key}"]`;
    const candidates = [
      ...doc.querySelectorAll(`.lj-workspace ${explicit}`),
      ...doc.querySelectorAll(explicit),
      ...(selectors[stepId] ? doc.querySelectorAll(selectors[stepId]) : []),
    ];
    return candidates.find(visibleTarget) || null;
  }

  function normalizeStateForRoute(state, location, base, doc) {
    if (!state || state.status !== 'active') return state;
    let kind = routeKind(location, base);
    if (kind === 'file-actions' && doc?.querySelector('#repo-files-table')) kind = 'repository';
    if (doc && kind === 'repository' && !doc.querySelector('.repository, #repo-files-table')) kind = 'other';
    const {step} = state;
    if (kind === 'repository-form' && ['workspace', 'create-repository', 'upload-entry', 'upload-form'].includes(step)) {
      return {...state, step: 'repository-form'};
    }
    if (kind === 'repository' && step === 'repository-form') return {...state, step: 'upload-entry'};
    if (kind === 'upload-form' && step === 'upload-entry') return {...state, step: 'upload-form'};
    if (['file-actions', 'repository'].includes(kind) &&
        (step === 'upload-form' || (kind === 'file-actions' && step === 'upload-entry'))) {
      return {...state, step: state.profile === 'basic' ? 'history-entry' : 'file-actions'};
    }
    if (kind === 'history' && step === 'history-entry') return {...state, step: 'help-entry'};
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
    let state = normalizeStateForRoute(storedState, win.location, base, doc);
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
      persist(normalizeStateForRoute({status: 'active', profile: choice, step: steps[0]}, win.location, base, doc));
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
        ['novice', '从来没有', '认识工作台，学会创建、上传和查看文件'],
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

    function position(target, spotlight, popover) {
      popover.classList.remove('lj-onboarding-popover-centered');
      if (!target) {
        spotlight.hidden = true;
        popover.classList.add('lj-onboarding-popover-centered');
        return;
      }
      const rect = target.getBoundingClientRect();
      if (!rect.width || !rect.height || rect.bottom < 0 || rect.top > win.innerHeight) {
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
      const above = rect.top - popHeight - 18;
      const menu = target.matches('.repo-add-file') ? target.querySelector('.menu') : null;
      const menuBottom = menu?.getBoundingClientRect().bottom || rect.bottom;
      const below = Math.max(rect.bottom, menuBottom) + 18;
      const top = menu && above >= 12
        ? above
        : below + popHeight + 12 <= win.innerHeight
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
      header.append(element(doc, 'span', 'lj-onboarding-progress', `${index + 1} / ${steps.length}`));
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
      if (target) {
        const rect = target.getBoundingClientRect();
        if (rect.bottom < 0 || rect.top > win.innerHeight) target.scrollIntoView?.({block: 'center'});
      }
      position(target, spotlight, popover);
      const update = () => position(target, spotlight, popover);
      const menuToggle = target?.matches('.repo-add-file') ? new win.MutationObserver(update) : null;
      menuToggle?.observe(target, {attributes: true, attributeFilter: ['aria-expanded']});
      win.addEventListener('resize', update, {passive: true});
      win.addEventListener('scroll', update, {capture: true, passive: true});
      cleanupStep = () => {
        menuToggle?.disconnect();
        win.removeEventListener('resize', update);
        win.removeEventListener('scroll', update, true);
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
      const previousFocus = doc.activeElement;
      cleanupStep();
      clearLayer('step');
      const backdrop = element(doc, 'div', 'lj-help-backdrop');
      backdrop.dataset.ljOnboardingLayer = 'help';
      const panel = element(doc, 'aside', 'lj-help-panel');
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-modal', 'true');
      panel.setAttribute('aria-labelledby', 'lj-help-title');
      const top = element(doc, 'div', 'lj-help-top');
      const heading = element(doc, 'div');
      heading.append(element(doc, 'span', 'lj-onboarding-kicker', tourFinished ? '教学完成' : '随时回来看看'));
      const title = element(doc, 'h2', '', tourFinished ? '新手引导已结束' : '帮助与新手引导');
      title.id = 'lj-help-title';
      heading.append(title);
      const close = button(doc, '×', 'lj-onboarding-close');
      close.setAttribute('aria-label', '关闭帮助');
      const closeHelp = () => {
        backdrop.remove();
        if (state?.status === 'active') renderStep();
        else if (previousFocus?.isConnected) previousFocus.focus();
        else restoreFocus?.focus?.();
      };
      close.addEventListener('click', closeHelp);
      top.append(heading, close);
      const content = element(doc, 'div', 'lj-help-content');
      content.append(
        helpSection('开始一个项目', '工作台顶部可以新建私有仓库或导入已有仓库。左侧可切换仓库和查看协作工具。'),
        helpSection('上传、修改和找回文件', '在仓库「代码」页通过添加文件菜单上传。打开文件可查看可用的预览和编辑操作，打开「提交」可查看以前的版本。'),
        helpSection('发布审核和获奖', '从私有仓库申请发布审核。仓库管理员可用「获奖」标签选择赛事和奖项，提交后到获奖看板查看进度。'),
        helpSection('AI 工作台', '可从工作台发起对话，或点击 AI 助手打开侧栏。首次使用需要配置个人模型。'),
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
      if (state?.status === 'paused' && stepsForState().includes(state.step)) {
        const resume = button(doc, '继续新手引导', 'lj-onboarding-secondary');
        resume.addEventListener('click', () => {
          persist(normalizeStateForRoute({...state, status: 'active'}, win.location, base, doc));
          closeHelp();
        });
        actions.append(resume);
      }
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
      entry.addEventListener('click', (event) => {
        event.preventDefault();
        if (state?.status === 'active' && state.step === 'help-entry') completeTour();
        else showHelp();
      });
    });

    if (state?.status === 'active') {
      renderStep();
    } else if (!state && canPersist && doc.querySelector('.lj-workspace')) {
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
