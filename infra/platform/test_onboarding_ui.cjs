const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const {
  VERSION, PROFILE_STEPS, storageKey, routeKind, loadState, saveState,
  storageAvailable, trapFocus, normalizeStateForRoute, init,
} = require('./gitea-custom/public/assets/luojia-onboarding.js');

function page(path = '/') {
  return new JSDOM(`<!doctype html><html><body>
    <nav class="navbar-right">
      <div class="ui dropdown jump item" data-lj-onboarding-target="create-menu">
        <a href="/repo/create" data-lj-onboarding-target="create-repository">新建仓库</a>
      </div>
      <div data-signed-in-username="new-student" data-lj-onboarding-user="new-student">
        <a href="#lj-help" data-lj-help-open data-lj-onboarding-target="help-entry">帮助与新手引导</a>
      </div>
    </nav>
    <main><button id="native-action">原有操作</button></main>
  </body></html>`, {url: `https://platform.example${path}`, pretendToBeVisual: true});
}

test('uses a versioned per-user key and validates stored state', () => {
  const dom = page();
  assert.match(storageKey('new student'), /^luojia:onboarding:v1:new%20student$/);
  assert.equal(saveState(dom.window.localStorage, 'new-student', {status: 'paused'}), true);
  const state = loadState(dom.window.localStorage, 'new-student');
  assert.equal(state.version, VERSION);
  assert.equal(state.status, 'paused');
  dom.window.localStorage.setItem(storageKey('other'), '{bad json');
  assert.equal(loadState(dom.window.localStorage, 'other'), null);
  dom.window.localStorage.setItem(storageKey('other'), JSON.stringify({
    version: VERSION, status: 'active', profile: 'novice', step: '\"] * { display: none }',
  }));
  assert.equal(loadState(dom.window.localStorage, 'other'), null);
  dom.window.close();
});

test('classifies the pages used by the cross-page tour', () => {
  const location = (pathname) => ({pathname});
  assert.equal(routeKind(location('/repo/create')), 'repository-form');
  assert.equal(routeKind(location('/alice/demo/_upload/main')), 'upload-form');
  assert.equal(routeKind(location('/alice/demo/src/branch/main/README.md')), 'file-actions');
  assert.equal(routeKind(location('/alice/demo/commits/branch/main')), 'history');
  assert.equal(routeKind(location('/alice/demo')), 'repository');
  assert.equal(routeKind(location('/git/repo/create'), '/git'), 'repository-form');
});

test('a first-time user chooses a level and starts the novice tour', () => {
  const dom = page();
  const controller = init(dom.window.document);
  assert.ok(controller);
  assert.ok(dom.window.document.querySelector('[data-lj-onboarding-layer="welcome"]'));
  dom.window.document.querySelector('[data-lj-onboarding-profile="novice"]').click();
  assert.equal(controller.getState().profile, 'novice');
  assert.equal(controller.getState().step, PROFILE_STEPS.novice[0]);
  assert.ok(dom.window.document.querySelector('[data-lj-onboarding-layer="step"]'));
  assert.equal(dom.window.document.querySelector('#native-action').disabled, false);
  dom.window.close();
});

test('experienced users do not receive an automatic tour', () => {
  const dom = page();
  const controller = init(dom.window.document);
  dom.window.document.querySelector('[data-lj-onboarding-profile="experienced"]').click();
  assert.equal(controller.getState().status, 'completed');
  assert.equal(dom.window.document.querySelector('[data-lj-onboarding-layer="step"]'), null);
  assert.ok(dom.window.document.querySelector('[data-lj-help-open]'));
  dom.window.close();
});

test('the help drawer opens and can restart the welcome choice', () => {
  const dom = page();
  saveState(dom.window.localStorage, 'new-student', {status: 'completed', profile: 'experienced', step: null});
  const controller = init(dom.window.document);
  dom.window.document.querySelector('[data-lj-help-open]').click();
  assert.ok(dom.window.document.querySelector('[data-lj-onboarding-layer="help"]'));
  const restart = [...dom.window.document.querySelectorAll('button')]
    .find((node) => node.textContent === '重新开始新手引导');
  restart.click();
  assert.ok(dom.window.document.querySelector('[data-lj-onboarding-layer="welcome"]'));
  assert.equal(controller.getState(), null);
  dom.window.close();
});

test('missing targets fall back to a centered explanation without blocking the page', () => {
  const dom = page('/unrelated');
  dom.window.document.querySelector('[data-lj-onboarding-target="create-menu"]').remove();
  saveState(dom.window.localStorage, 'new-student', {status: 'active', profile: 'novice', step: 'create-menu'});
  init(dom.window.document);
  const popover = dom.window.document.querySelector('.lj-onboarding-popover');
  assert.ok(popover.classList.contains('lj-onboarding-popover-centered'));
  assert.match(popover.textContent, /前往仪表板/);
  assert.equal(dom.window.document.querySelector('#native-action').disabled, false);
  dom.window.close();
});

test('route normalization resumes after successful create, upload and file navigation', () => {
  const initial = {status: 'active', profile: 'novice', step: 'repository-form'};
  assert.equal(normalizeStateForRoute(initial, {pathname: '/alice/demo'}, '').step, 'upload-entry');
  assert.equal(normalizeStateForRoute({...initial, step: 'upload-entry'}, {pathname: '/alice/demo/_upload/main'}, '').step, 'upload-form');
  assert.equal(normalizeStateForRoute({...initial, step: 'upload-form'}, {pathname: '/alice/demo/src/branch/main/a.txt'}, '').step, 'file-actions');
  assert.equal(normalizeStateForRoute({...initial, step: 'upload-entry'}, {pathname: '/repo/create'}, '').step, 'repository-form');
  assert.ok(PROFILE_STEPS.basic.includes('repository-form'));
  assert.ok(PROFILE_STEPS.basic.includes('upload-form'));
});

test('route normalization is persisted before rendering the resumed step', () => {
  const dom = page('/alice/demo');
  saveState(dom.window.localStorage, 'new-student', {
    status: 'active', profile: 'novice', step: 'repository-form',
  });
  const controller = init(dom.window.document);
  assert.equal(controller.getState().step, 'upload-entry');
  assert.equal(loadState(dom.window.localStorage, 'new-student').step, 'upload-entry');
  dom.window.close();
});

test('storage failure does not stop sign-in pages from working', () => {
  const dom = page();
  Object.defineProperty(dom.window, 'localStorage', {configurable: true, get() { throw new Error('disabled'); }});
  assert.doesNotThrow(() => init(dom.window.document));
  assert.equal(storageAvailable(null), false);
  assert.equal(dom.window.document.querySelector('[data-lj-onboarding-layer="welcome"]'), null);
  assert.ok(dom.window.document.querySelector('[data-lj-help-open]'));
  assert.equal(dom.window.document.querySelector('#native-action').disabled, false);
  dom.window.close();
});

test('modal focus stays inside the welcome choices', () => {
  const dom = page();
  init(dom.window.document);
  const dialog = dom.window.document.querySelector('.lj-onboarding-welcome');
  const buttons = dialog.querySelectorAll('button');
  buttons[buttons.length - 1].focus();
  const event = new dom.window.KeyboardEvent('keydown', {key: 'Tab', bubbles: true, cancelable: true});
  trapFocus(dialog, event);
  assert.equal(event.defaultPrevented, true);
  assert.equal(dom.window.document.activeElement, buttons[0]);
  dom.window.close();
});

test('clicking a highlighted target advances without changing the native action', async () => {
  const dom = page();
  const controller = init(dom.window.document);
  dom.window.document.querySelector('[data-lj-onboarding-profile="novice"]').click();
  const target = dom.window.document.querySelector('[data-lj-onboarding-target="create-menu"]');
  target.click();
  await new Promise((resolve) => dom.window.setTimeout(resolve, 0));
  assert.equal(controller.getState().step, 'create-repository');
  assert.ok(dom.window.document.querySelector('[data-lj-onboarding-layer="step"]'));
  dom.window.close();
});

test('a cancelled form submission does not advance the teaching state', async () => {
  const dom = page('/repo/create');
  const form = dom.window.document.createElement('form');
  form.dataset.ljOnboardingTarget = 'repository-form';
  dom.window.document.body.append(form);
  saveState(dom.window.localStorage, 'new-student', {
    status: 'active', profile: 'novice', step: 'repository-form',
  });
  const controller = init(dom.window.document);
  form.addEventListener('submit', (event) => event.preventDefault());
  form.dispatchEvent(new dom.window.Event('submit', {bubbles: true, cancelable: true}));
  await Promise.resolve();
  assert.equal(controller.getState().step, 'repository-form');
  dom.window.close();
});
