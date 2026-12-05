/* Cross-page guidance. Native forms and account checks own all platform actions. */
(() => {
  'use strict';

  const VERSION = 'v2';
  const PROFILE_STEPS = {
    novice: ['workspace', 'repositories', 'review-tool', 'awards-tool', 'create-entry', 'create',
      'repository-tabs', 'upload-entry', 'upload', 'open-file', 'file-view', 'history', 'issue',
      'discover', 'chat-sidebar', 'chat-composer', 'model'],
    basic: ['create-entry', 'create', 'upload-entry', 'upload', 'history', 'discover', 'chat-composer', 'model'],
  };
  const STEPS = {
    workspace: {
      title: '从工作台开始',
      body: '这里是项目操作区。「新建仓库」适合开始一个项目，「导入仓库」用来迁入已有项目。',
      selector: '.lj-workspace [data-lj-onboarding-target="workspace"]', page: '/',
    },
    repositories: {
      title: '在左侧找自己的仓库',
      body: '你可以在这里搜索和打开有权访问的仓库，也可以切换个人或组织工作台。',
      selector: '.lj-workspace-repositories #dashboard-repo-list, .lj-workspace-repositories .lj-workspace-context',
      page: '/',
    },
    'review-tool': {
      title: '申请公开发布代码',
      body: '「发布审核」是提交公开申请和查看处理结果的入口。你可以在里面选私有仓库、填发布说明，也能查看历史申请。',
      selector: '.lj-workspace-tools a[href$="/review/"]', page: '/',
    },
    'awards-tool': {
      title: '查看赛事获奖和审核待办',
      body: '「获奖看板」里可以浏览赛事和获奖作品、查看自己的获奖记录及待办。提交获奖证明时，从对应仓库的「获奖」页签进入。',
      selector: '.lj-workspace-tools [data-lj-workspace-awards]', page: '/',
    },
    'create-entry': {
      title: '点击「新建仓库」',
      body: '仓库是一个带版本记录的项目文件夹。点亮的按钮会打开创建表单。',
      selector: '.lj-workspace [data-lj-onboarding-target="create-repository"]', page: '/', action: true,
    },
    create: {
      title: '给项目起一个清楚的名字',
      body: '填写仓库名称和描述，保留默认的 README，再点击「一键创建仓库」。README 会显示在项目主页，介绍这个项目是做什么的。',
      selector: '.repository.new-repo form:has([name="repo_name"])', page: '/repo/create', action: true,
    },
    'repository-tabs': {
      title: '仓库的页签各管什么',
      body: '「代码」是文件和版本入口，「问题」用来讨论和跟踪待办，「合并请求」用来审阅分支改动。维护者也可以在仓库页找到相关设置。',
      selector: '.repository .secondary-nav .menu, .repository .secondary-nav', repoPage: '',
    },
    'upload-entry': {
      title: '从「添加文件」进入上传页面',
      body: '打开高亮的「添加文件」菜单，然后选「上传文件」。还没有文件的仓库可以直接点「上传文件」。',
      selector: '.repository .repo-add-file, .repository.quickstart a[href*="/_upload/"]',
      repoPage: '', action: true,
    },
    upload: {
      title: '选择文件并保存一个版本',
      body: '把一个小文本文件加到上传区域，填写提交说明，再点提交。提交说明让同学知道这次改了什么。',
      selector: '.repository.file.editor.upload form.repo-file-upload', action: true,
    },
    'open-file': {
      title: '点击文件名打开详情',
      body: '文件列表显示当前版本里的内容。请选择一个文件，打开后可以查看它的内容和可用操作。',
      selector: '#repo-files-table', repoPage: '', action: true,
    },
    'file-view': {
      title: '文件页可以查看、编辑或下载',
      body: '文本文件可以在线编辑；DOCX、XLSX、PPTX 和 PDF 会在当前文件页里直接打开查看与编辑区域。上方的操作栏会根据文件类型和你的权限显示入口。',
      selector: '.file-header', repoPage: '',
    },
    history: {
      title: '打开一次提交，查看版本差异',
      body: '列表里的每一项都是一次保存记录，包含作者、时间和说明。点一条记录就能看到改了哪些内容。',
      selector: '.repository.commits .commit-summary a[href*="/commit/"]', action: true,
    },
    issue: {
      title: '用问题记录待办',
      body: '「问题」可以记任务、报错或发起讨论。给练习问题填标题和说明，再点提交。',
      selector: 'form#new-issue', action: true,
    },
    discover: {
      title: '在「探索」中搜索仓库',
      body: '在高亮的搜索框输入关键词。你也可以用探索页的 Star 排行榜发现项目，或在项目页点 Star 收藏。',
      selector: '.explore.repositories form:has(input[name="q"])', page: '/explore/repos', action: true,
    },
    'chat-sidebar': {
      title: '从左侧管理对话',
      body: '「新对话」可以换一个任务。左侧列表可以打开以前的对话，下面的「账号与模型设置」管理你自己的模型。',
      selector: '#conversation-rail', page: '/chat/',
    },
    'chat-composer': {
      title: '在输入框里告诉 Agent 你想做什么',
      body: '可以描述任务、添加附件，也可以选择仓库和权限范围。例如输入「列出我有哪些仓库」。如果需要写入，先检查 Agent 列出的目标和操作，再确认。',
      selector: '#composer', page: '/chat/',
    },
    model: {
      title: '配置 AI 工作台的个人模型',
      body: '在这里选择提供方，填写模型名称和个人 API Key，再点击「保存设置」。',
      selector: '#settings #model-form', page: '/chat/', action: true,
    },
  };
  const RUN_KEY = 'luojia:onboarding:active-run';

  function storageKey(username, version = VERSION) {
    return `luojia:onboarding:${version}:${encodeURIComponent(username)}`;
  }

  function readState(storage, username) {
    try {
      const stored = JSON.parse(storage.getItem(storageKey(username)) || 'null');
      if (stored && ['active', 'paused', 'completed', 'skipped'].includes(stored.status)) return stored;
      const legacy = JSON.parse(storage.getItem(storageKey(username, 'v1')) || 'null');
      if (legacy?.status === 'completed' || legacy?.status === 'skipped') return {status: legacy.status};
      if (legacy?.status === 'active' || legacy?.status === 'paused') {
        return {status: 'paused', profile: legacy.profile, step: PROFILE_STEPS[legacy.profile]?.[0]};
      }
    } catch { /* Progress storage is optional. */ }
    return null;
  }

  function localPath(value, origin) {
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || value.includes('\\')) return null;
    const url = new URL(value, origin);
    return url.origin === origin ? url : null;
  }

  function segment(value) {
    if (typeof value !== 'string') return '';
    try {
      const decoded = decodeURIComponent(value);
      if (decoded && !/[\/\\?#\s]/u.test(decoded) && decoded !== '.' && decoded !== '..') return decoded;
    } catch { /* Invalid path segment. */ }
    return '';
  }

  function sameRepository(path, repo) {
    const [, owner, name] = path.split('/');
    return Boolean(repo && segment(owner) === repo.owner && segment(name) === repo.name);
  }

  function usableState(state) {
    return Object.hasOwn(PROFILE_STEPS, state?.profile) && PROFILE_STEPS[state.profile].includes(state.step);
  }

  function element(doc, tag, className, text) {
    const node = doc.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function button(doc, text, variation) {
    const node = element(doc, 'button', `lj-onboarding-button lj-onboarding-${variation}`, text);
    node.type = 'button';
    return node;
  }

  function trapFocus(container, event) {
    if (event.key !== 'Tab') return;
    const controls = [...container.querySelectorAll('a[href], button:not([disabled])')];
    const from = event.shiftKey ? controls[0] : controls.at(-1);
    const to = event.shiftKey ? controls.at(-1) : controls[0];
    if (from && container.ownerDocument.activeElement === from) {
      event.preventDefault();
      to.focus();
    }
  }

  function controller(doc, username, navigate = (url) => doc.defaultView.location.assign(url)) {
    const win = doc.defaultView;
    const base = win.config?.appSubUrl || '';
    let storage, tab;
    try { storage = win.localStorage; tab = win.sessionStorage; } catch { /* Leave native pages usable. */ }
    const path = win.location.pathname.slice(base.length);
    const key = storageKey(username);
    let state = readState(storage, username);
    let cleanup = () => {};
    let chatSettings = null;
    let chatConfigured = false;
    let restoreFocus;

    function persist(value) {
      state = value;
      try { storage.setItem(key, JSON.stringify(state)); return true; } catch { return false; }
    }

    function active() {
      try {
        return usableState(state) && state.status === 'active' && Boolean(state.run) &&
          tab.getItem(RUN_KEY) === state.run && readState(storage, username)?.run === state.run;
      } catch { return false; }
    }

    function clear() {
      cleanup();
      cleanup = () => {};
      doc.querySelectorAll('[data-lj-onboarding-layer]').forEach(node => node.remove());
    }

    function go(destination) {
      const url = localPath(destination, win.location.origin);
      if (url && url.href !== win.location.href) navigate(url.pathname + url.search);
    }

    function target(name) {
      return doc.querySelector(STEPS[name].selector);
    }

    function repoPath() {
      const repo = state?.repo;
      if (!repo || !segment(encodeURIComponent(repo.owner || '')) || !segment(encodeURIComponent(repo.name || ''))) return '';
      return `/${encodeURIComponent(repo.owner)}/${encodeURIComponent(repo.name)}`;
    }

    function destination(step) {
      const repo = repoPath();
      if (STEPS[step].page) return base + STEPS[step].page;
      if (!repo) return null;
      if (step === 'issue') return base + repo + '/issues/new';
      if (step === 'file-view' && state.filePath && sameRepository(state.filePath, state.repo)) {
        return base + state.filePath;
      }
      if (Object.hasOwn(STEPS[step], 'repoPage')) return base + repo;
      if (!sameRepository(path, state.repo)) return base + repo;
      const selector = step === 'upload' ? '.repository .repo-add-file a[href*="/_upload/"], .repository.quickstart a[href*="/_upload/"]'
        : '.repository-menu a[href*="/commits/"]';
      const link = doc.querySelector(selector)?.getAttribute('href');
      return link || (path.replace(/\/$/, '') !== repo ? base + repo : null);
    }

    function activate(profile, resume = false) {
      try {
        const run = win.crypto.randomUUID();
        tab.setItem(RUN_KEY, run);
        const previous = resume ? state : {};
        if (!persist({...previous, profile, run, status: 'active',
          step: previous.step || PROFILE_STEPS[profile][0]})) throw new Error();
      } catch {
        showHelp('浏览器无法保存跨页进度。你仍可以使用下面的操作说明。');
        return;
      }
      clear();
      const next = destination(state.step);
      if (onCurrentStep()) proceed();
      else if (next) go(next);
      else proceed();
    }

    function nextStep(offset = 1) {
      if (!active()) return;
      const steps = PROFILE_STEPS[state.profile];
      const index = steps.indexOf(state.step) + offset;
      if (index < 0) return;
      const step = steps[index];
      clear();
      if (!step) {
        doc.querySelector('#settings[open]')?.close();
        persist({status: 'completed'});
        showCompletion();
        return;
      }
      if (!persist({...state, step, expected: null})) {
        showHelp('引导进度暂时无法保存。');
        return;
      }
      const next = destination(step);
      if (onCurrentStep()) proceed();
      else if (next) go(next);
      else proceed();
    }

    function pause() {
      if (active()) persist({...state, status: 'paused'});
      clear();
      restoreFocus?.focus();
    }

    function onCurrentStep(step = state.step) {
      if (!step) return false;
      if (STEPS[step].page) return path === STEPS[step].page;
      if (!sameRepository(path, state.repo)) return false;
      const suffix = path.split('/').slice(3).join('/');
      if (step === 'file-view') return path === state.filePath;
      if (Object.hasOwn(STEPS[step], 'repoPage')) return !suffix || suffix.startsWith('src/');
      return (step === 'upload' && suffix.startsWith('_upload/')) ||
        (step === 'history' && suffix.startsWith('commits/')) ||
        (step === 'issue' && suffix === 'issues/new');
    }

    function confirmOperation() {
      const {step, expected} = state;
      if (!expected || !doc.querySelector('.page-content')) return false;
      if (step === 'create' && sameRepository(path, expected) && doc.querySelector('.page-content.repository') &&
          path.replace(/\/$/, '').split('/').length === 3) {
        return persist({...state, repo: expected});
      }
      if (step === 'upload' && sameRepository(path, state.repo)) {
        const files = [...doc.querySelectorAll('#repo-files-table .repo-file-cell.name .entry-name')]
          .map(node => node.textContent.trim());
        return Array.isArray(expected) && expected.length > 0 && expected.every(name => files.includes(name));
      }
      if (step === 'create-entry') return path === '/repo/create';
      if (step === 'upload-entry') return sameRepository(path, state.repo) && !!doc.querySelector('.repository.upload');
      if (step === 'open-file' && path === expected && doc.querySelector('.repository .file-header')) {
        return persist({...state, filePath: path});
      }
      if (step === 'history') return path === expected && !!doc.querySelector('.repository');
      if (step === 'issue') {
        return sameRepository(path, state.repo) && /\/issues\/\d+\/?$/.test(path) &&
          !!doc.querySelector('.repository.view.issue');
      }
      return step === 'discover' && path === '/explore/repos' && new URL(win.location.href).searchParams.get('q') === expected;
    }

    function watchOperation() {
      const {step} = state;
      const input = target(step);
      if (['create-entry', 'upload-entry', 'open-file', 'history'].includes(step)) {
        const container = step === 'upload-entry' ? input : doc.querySelector('.page-content');
        if (!container) return;
        const observeLink = (event) => {
          const link = event.target.closest('a[href]');
          if (!link || !active() || event.defaultPrevented || event.metaKey || event.ctrlKey ||
              event.shiftKey || event.altKey || link.target === '_blank') return;
          const url = localPath(link.getAttribute('href'), win.location.origin);
          if (!url) return;
          const relative = url.pathname.slice(base.length);
          if (step === 'create-entry' && link === input) persist({...state, expected: relative});
          if (!sameRepository(relative, state.repo)) return;
          const action = relative.split('/')[3];
          if ((step === 'history' && action === 'commit') ||
              (step === 'upload-entry' && action === '_upload') ||
              (step === 'open-file' && action === 'src' && input?.contains(link))) {
            persist({...state, expected: relative});
          }
        };
        container.addEventListener('click', observeLink, true);
        cleanup = () => container.removeEventListener('click', observeLink, true);
        return;
      }
      const form = input?.closest('form');
      if (!form) return;
      const markSubmission = (event) => {
        if (!active() || event.defaultPrevented) return;
        let expected;
        if (step === 'create') {
          const owner = form.querySelector('.owner .text[title]')?.title || username;
          const name = form.elements.repo_name?.value.trim();
          if (!name) return;
          expected = {owner, name};
        } else if (step === 'upload') {
          expected = [...form.querySelectorAll('.dz-success .dz-filename')]
            .map(node => node.textContent.trim()).filter(Boolean);
          if (!expected.length) return;
        } else if (step === 'issue') {
          if (!form.elements.title?.value.trim()) return;
          expected = true;
        } else {
          expected = form.elements.q?.value.trim();
          if (!expected) return;
        }
        persist({...state, expected});
      };
      form.addEventListener('submit', markSubmission, true);
      cleanup = () => form.removeEventListener('submit', markSubmission, true);
    }

    function positionGuide(layer, spotlight, card, focus) {
      const menu = focus?.matches('.repo-add-file[aria-expanded="true"]') ? focus.querySelector('.menu') : null;
      const rect = focus?.getBoundingClientRect();
      const menuRect = menu?.getBoundingClientRect();
      const left = Math.max(0, Math.min(rect?.left ?? 0, menuRect?.left ?? Infinity) - 6);
      const top = Math.max(0, Math.min(rect?.top ?? 0, menuRect?.top ?? Infinity) - 6);
      const right = Math.min(win.innerWidth, Math.max(rect?.right ?? 0, menuRect?.right ?? 0) + 6);
      const bottom = Math.min(win.innerHeight, Math.max(rect?.bottom ?? 0, menuRect?.bottom ?? 0) + 6);
      const visible = Boolean(rect?.width && rect.height && right > left && bottom > top);
      layer.classList.toggle('lj-onboarding-no-target', !visible);
      spotlight.hidden = !visible;
      if (!visible) return;

      layer.style.setProperty('--lj-tour-left', `${left}px`);
      layer.style.setProperty('--lj-tour-top', `${top}px`);
      layer.style.setProperty('--lj-tour-right', `${right}px`);
      layer.style.setProperty('--lj-tour-bottom', `${bottom}px`);
      const width = card.offsetWidth;
      const height = card.offsetHeight;
      const clamp = (value, limit) => Math.max(12, Math.min(value, limit - 12));
      const xLimit = win.innerWidth - width;
      const yLimit = win.innerHeight - height;
      const positions = [
        [right + 14, top], [left - width - 14, top],
        [left, bottom + 14], [left, top - height - 14],
      ].map(([x, y]) => [clamp(x, xLimit), clamp(y, yLimit)]);
      const overlap = ([x, y]) => Math.max(0, Math.min(x + width, right) - Math.max(x, left)) *
        Math.max(0, Math.min(y + height, bottom) - Math.max(y, top));
      const [x, y] = positions.sort((a, b) => overlap(a) - overlap(b))[0];
      card.style.left = `${x}px`;
      card.style.top = `${y}px`;
    }

    function renderStep() {
      clear();
      const {step, profile} = state;
      const copy = STEPS[step];
      const steps = PROFILE_STEPS[profile];
      const currentPage = onCurrentStep();
      const layer = element(doc, 'div', 'lj-onboarding-tour');
      layer.dataset.ljOnboardingLayer = 'step';
      const masks = ['top', 'bottom', 'left', 'right'].map(side =>
        element(doc, 'div', `lj-onboarding-mask lj-onboarding-mask-${side}`));
      const spotlight = element(doc, 'div', 'lj-onboarding-spotlight');
      spotlight.setAttribute('aria-hidden', 'true');
      const card = element(doc, 'section', 'lj-onboarding-popover');
      card.setAttribute('role', 'dialog');
      card.setAttribute('aria-labelledby', 'lj-onboarding-step-title');
      const heading = element(doc, 'h2', '', copy.title);
      heading.id = 'lj-onboarding-step-title';
      heading.tabIndex = -1;
      const header = element(doc, 'div', 'lj-onboarding-popover-header');
      const progress = element(doc, 'span', 'lj-onboarding-progress', `${steps.indexOf(step) + 1} / ${steps.length}`);
      const later = button(doc, '×', 'close');
      later.setAttribute('aria-label', '暂停引导');
      later.addEventListener('click', pause);
      header.append(progress, later);
      const controls = element(doc, 'div', 'lj-onboarding-controls');
      const previousStep = steps[steps.indexOf(step) - 1];
      if (currentPage && previousStep && !STEPS[previousStep].action && onCurrentStep(previousStep)) {
        const previous = button(doc, '上一步', 'secondary');
        previous.addEventListener('click', () => nextStep(-1));
        controls.append(previous);
      }
      const skip = button(doc, copy.action ? '跳过此步' : '下一步', copy.action ? 'link-button' : 'primary');
      skip.addEventListener('click', () => nextStep());
      controls.append(skip);
      const description = element(doc, 'p', '', copy.body);
      description.id = 'lj-onboarding-instruction';
      card.setAttribute('aria-describedby', description.id);
      card.append(header, heading, description, controls);
      layer.append(...masks, spotlight, card);
      card.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
          event.preventDefault();
          event.stopPropagation();
          pause();
        }
      });

      const dialog = step === 'model' ? doc.querySelector('#settings') : null;
      const focusTarget = () => currentPage ? target(step) : null;
      function update() {
        positionGuide(layer, spotlight, card, focusTarget());
      }
      function mount() {
        (dialog?.open ? dialog : doc.body).append(layer);
        const focus = focusTarget();
        const rect = focus?.getBoundingClientRect();
        if (rect && (rect.bottom < 0 || rect.top > win.innerHeight)) focus.scrollIntoView?.({block: 'center'});
        update();
        heading.focus({preventScroll: true});
      }
      if (dialog && chatSettings) {
        const edit = button(doc, '打开模型设置', 'primary');
        function open() {
          chatSettings();
          edit.remove();
          mount();
        }
        function closed() {
          controls.prepend(edit);
          mount();
        }
        edit.addEventListener('click', open);
        dialog.addEventListener('close', closed);
        cleanup = () => dialog.removeEventListener('close', closed);
        open();
      } else {
        if (!currentPage) {
          description.textContent = '请打开这一步对应的页面，再按提示操作。';
          const next = destination(step);
          if (next && next !== win.location.pathname) {
            const open = button(doc, '继续此步', 'primary');
            open.addEventListener('click', () => go(next));
            controls.prepend(open);
          }
        } else if (copy.action) {
          watchOperation();
        }
        mount();
      }
      const focus = focusTarget();
      const menu = focus?.matches('.repo-add-file') ? focus : null;
      const observer = menu && new win.MutationObserver(update);
      if (menu) observer.observe(menu, {attributes: true, attributeFilter: ['aria-expanded', 'class'], subtree: true});
      const sizeObserver = win.ResizeObserver ? new win.ResizeObserver(update) : null;
      if (focus) sizeObserver?.observe(focus);
      sizeObserver?.observe(card);
      win.addEventListener('resize', update);
      win.addEventListener('scroll', update, {capture: true, passive: true});
      const detach = cleanup;
      cleanup = () => {
        detach();
        observer?.disconnect();
        sizeObserver?.disconnect();
        win.removeEventListener('resize', update);
        win.removeEventListener('scroll', update, true);
      };
    }

    function proceed() {
      if (!active()) return;
      if (confirmOperation()) {
        nextStep();
        return;
      }
      if (state.expected) persist({...state, expected: null});
      const step = state.step;
      if (['upload', 'history'].includes(step) && !onCurrentStep() && sameRepository(path, state.repo)) {
        const next = destination(step);
        if (next && next !== win.location.pathname) {
          go(next);
          return;
        }
      }
      if (STEPS[step].page === '/chat/' && !chatSettings) return;
      if (step !== 'model') renderStep();
      else if (chatConfigured) nextStep();
      else if (chatSettings) renderStep();
    }

    function modal(title, kind) {
      clear();
      restoreFocus = doc.activeElement;
      const backdrop = element(doc, 'div', kind === 'welcome' ? 'lj-onboarding-backdrop' : 'lj-help-backdrop');
      backdrop.dataset.ljOnboardingLayer = kind;
      const dialog = element(doc, 'section', kind === 'welcome' ? 'lj-onboarding-welcome' : 'lj-help-panel');
      dialog.setAttribute('role', 'dialog');
      dialog.setAttribute('aria-modal', 'true');
      dialog.setAttribute('aria-labelledby', 'lj-onboarding-dialog-title');
      const heading = element(doc, 'h2', '', title);
      heading.id = 'lj-onboarding-dialog-title';
      dialog.append(heading);
      backdrop.append(dialog);
      doc.body.append(backdrop);
      return dialog;
    }

    function dismiss() {
      clear();
      restoreFocus?.focus();
      if (active()) proceed();
    }

    function modalKeyboard(dialog, close) {
      dialog.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') close();
        else trapFocus(dialog, event);
      });
      dialog.querySelector('button')?.focus();
    }

    function showWelcome() {
      const dialog = modal(`${username}，开始使用珞珈开源`, 'welcome');
      dialog.append(element(doc, 'p', 'lj-onboarding-lead', '引导会打开操作页面，在你完成每一步后自动继续。'));
      const choices = element(doc, 'div', 'lj-onboarding-choices');
      for (const [profile, title, copy] of [
        ['novice', '从来没有', '练习创建、上传、版本、协作、探索和 AI 工作台'],
        ['basic', '用过基础功能', '快速练习仓库操作并配置 AI 工作台'],
        ['experienced', '已经熟悉', '直接进入工作台，帮助入口仍可使用'],
      ]) {
        const choice = button(doc, '', 'choice');
        choice.dataset.ljOnboardingProfile = profile;
        choice.append(element(doc, 'strong', '', title), element(doc, 'span', '', copy));
        choice.addEventListener('click', () => {
          if (profile === 'experienced') {
            persist({status: 'skipped'});
            dismiss();
          } else {
            activate(profile);
          }
        });
        choices.append(choice);
      }
      const close = () => { persist({status: 'paused'}); dismiss(); };
      const later = button(doc, '稍后再说', 'link-button');
      later.addEventListener('click', close);
      dialog.append(choices, later);
      modalKeyboard(dialog, close);
    }

    function showCompletion() {
      const card = element(doc, 'aside', 'lj-onboarding-inline');
      card.dataset.ljOnboardingLayer = 'complete';
      card.setAttribute('aria-live', 'polite');
      const close = button(doc, '关闭提示', 'link-button');
      close.addEventListener('click', () => card.remove());
      const title = element(doc, 'h2', '', '接下来可以让 Agent 帮你操作');
      const copy = element(doc, 'p', '', '遇到不会的操作，直接在下面输入要求。例如「列出我有哪些仓库」，或「执行：在 我的账号/示例仓库 新建一个问题」。Agent 会按当前账号权限处理，写入前需要你确认。');
      card.append(title, copy, close);
      (doc.querySelector('#conversation-header') || doc.body).append(card);
    }

    function showHelp(notice = '') {
      const dialog = modal('帮助与新手引导', 'help');
      if (notice) dialog.append(element(doc, 'p', '', notice));
      const list = element(doc, 'div', 'lj-help-content');
      const topics = [
        ['AI 工作台', '配置个人模型后，遇到不会的操作，直接输入你想达成的目标。Agent 可以帮你查询仓库、查看改动或执行当前账号有权进行的操作。涉及写入时，先核对操作对象并确认。', '/chat/'],
        ['试着直接提要求', '例如「列出我有哪些仓库」，或「执行：在 我的账号/示例仓库 新建一个标题为‘补充项目说明’的问题」。'],
        ['创建或导入项目', '工作台顶部可新建私有仓库，也可导入现有 GitHub 仓库。已配置上游的仓库可从仓库页查看同步状态。', base + '/'],
        ['文件、版本和协作', '在代码页上传、编辑或预览文件，在提交记录中比较版本。用问题跟踪进度，用分支和合并请求提交团队改动。'],
        ['探索和收藏', '搜索你有权限访问的仓库，点 Star 可以收藏；探索页也提供 Star 排行榜。', base + '/explore/repos'],
        ['发布审核', '私有仓库可申请公开发布，提交申请后在审核页查看结果。', base + '/review/'],
        ['获奖看板', '仓库管理者可以在「获奖」标签填报奖项并提交证明，在看板查看展示和待办。', base + '/awards/'],
      ];
      for (const [title, copy, url] of topics) {
        const section = element(doc, 'section', 'lj-help-section');
        const heading = element(doc, 'h3');
        if (url) {
          const link = element(doc, 'a', '', title);
          link.href = url;
          heading.append(link);
        } else heading.textContent = title;
        section.append(heading, element(doc, 'p', '', copy));
        list.append(section);
      }
      const actions = element(doc, 'div', 'lj-help-actions');
      const restart = button(doc, '重新开始新手引导', 'primary');
      restart.addEventListener('click', showWelcome);
      const close = button(doc, '关闭', 'secondary');
      close.addEventListener('click', dismiss);
      if (usableState(state) && ['active', 'paused'].includes(state.status)) {
        const resume = button(doc, '继续新手引导', 'secondary');
        resume.addEventListener('click', () => activate(state.profile, true));
        actions.append(resume);
      }
      actions.append(restart, close);
      dialog.append(list, actions);
      modalKeyboard(dialog, dismiss);
    }

    function chatReady(configured, openSettings) {
      if (openSettings) chatSettings = openSettings;
      chatConfigured = configured;
      if (!active() || STEPS[state.step].page !== '/chat/') return;
      if (configured || !doc.querySelector('[data-lj-onboarding-layer="step"]')) proceed();
    }

    function initNative() {
      doc.querySelectorAll('[data-lj-help-open]').forEach(entry => {
        entry.addEventListener('click', event => { event.preventDefault(); showHelp(); });
      });
      if (active()) proceed();
      else if (!state && tab && storage && doc.querySelector('.lj-workspace') && path === '/') showWelcome();
      win.addEventListener('pageshow', event => {
        if (!event.persisted) return;
        state = readState(storage, username);
        clear();
        if (active()) proceed();
      });
    }

    return {initNative, chatReady, showHelp, clear, getState: () => state};
  }

  if (typeof document !== 'undefined') {
    const init = () => {
      const username = document.querySelector('[data-lj-onboarding-user]')?.dataset.ljOnboardingUser;
      if (username) controller(document, username).initNative();
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
    let chat;
    const chatHelp = document.querySelector('[data-chat-help-open]');
    chatHelp?.addEventListener('click', () => chat?.guide.showHelp());
    window.LuojiaOnboarding = Object.freeze({
      chatReady(username, configured, openSettings) {
        if (!username || !chatHelp) return;
        if (chat?.username !== username) {
          chat?.guide.clear();
          chat = {username, guide: controller(document, username)};
        }
        chat.guide.chatReady(configured, openSettings);
      },
      chatSignedOut() {
        chat?.guide.clear();
        chat = null;
      },
    });
  }
  if (typeof module !== 'undefined') module.exports = {controller, readState, storageKey};
})();
