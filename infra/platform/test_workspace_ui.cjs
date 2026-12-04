const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const script = fs.readFileSync(`${__dirname}/gitea-custom/public/assets/js/luojia-workspace.js`, 'utf8');

function loadWorkspace({landingSearch = false, searchVisible = true, services = false, account = '7'} = {}) {
  const listeners = new Map();
  const windowListeners = new Map();
  const forwarded = [];
  const posted = [];
  const observers = [];
  const nav = {hidden: true};
  const outer = {href: 'https://platform.test/chat/', dataset: {}};
  const classes = new Set();
  const chat = {
    hidden: true,
    frames: [],
    append(slot) { this.frames.push(...slot.children); },
    classList: {
      toggle: (name, force) => force ? classes.add(name) : classes.delete(name),
      contains: (name) => classes.has(name),
      remove: (name) => classes.delete(name),
    },
    querySelector: () => outer,
  };
  const awards = {hidden: true};
  const trigger = {hidden: true};
  const search = {
    getClientRects: () => searchVisible ? [{}] : [],
    focus: () => { document.activeElement = search; },
  };
  const selectors = {
    '[data-lj-nav-search]': search,
    '.lj-home .lj-search input': landingSearch,
    '[data-lj-nav-assistant]': nav,
    '[data-lj-dashboard-assistant]': chat,
    '[data-lj-workspace-awards]': awards,
    '[data-luojia-assistant] .lj-assistant-trigger': services ? trigger : null,
    'meta[name="luojia-assistant-account"]': {content: account},
  };
  const document = {
    activeElement: null,
    querySelector: selector => selectors[selector],
    getElementById: id => id === 'navbar' ? {querySelector: () => services} : null,
    addEventListener: (event, listener) => listeners.set(event, listener),
    createElement: () => ({
      contentWindow: {postMessage: (message, origin) => posted.push({message, origin})},
      addEventListener() {},
      children: [],
      append(child) { this.children.push(child); },
    }),
  };
  class HTMLElement {
    constructor({editing = false} = {}) {
      this.isContentEditable = editing;
    }
    closest() {
      return null;
    }
  }
  class MutationObserver {
    constructor(callback) {
      this.callback = callback;
    }
    observe() {
      observers.push(this);
    }
    disconnect() {
      assert.equal(observers.pop(), this);
    }
  }
  const window = {
    location: {origin: 'https://platform.test'},
    addEventListener: (event, listener) => windowListeners.set(event, listener),
    dispatchEvent: event => forwarded.push(event),
  };
  class CustomEvent {
    constructor(type, {detail}) {
      this.type = type;
      this.detail = detail;
    }
  }
  vm.runInNewContext(script, {document, window, URL, URLSearchParams, HTMLElement, MutationObserver, CustomEvent, clearTimeout, setTimeout});
  function press(overrides = {}) {
    const event = {
      key: '/',
      target: new HTMLElement(),
      preventDefault() { this.defaultPrevented = true; },
      ...overrides,
    };
    listeners.get('keydown')?.(event);
    return event.defaultPrevented === true;
  }
  return {document, search, HTMLElement, press, listeners, observers, chat, awards, trigger,
    nav, windowListeners, outer, classes, forwarded, posted};
}

test('slash focuses the visible repository search', () => {
  const browser = loadWorkspace();
  assert.equal(browser.press(), true);
  assert.equal(browser.document.activeElement, browser.search);
});

test('slash preserves typing, modified shortcuts and the landing page shortcut', () => {
  const browser = loadWorkspace();
  const editing = new browser.HTMLElement({editing: true});
  const field = new browser.HTMLElement();
  field.closest = () => field;
  assert.equal(browser.press({target: editing}), false);
  assert.equal(browser.press({target: field}), false);
  assert.equal(browser.press({isComposing: true}), false);
  assert.equal(browser.press({ctrlKey: true}), false);
  assert.equal(loadWorkspace({searchVisible: false}).press(), false);
  assert.equal(loadWorkspace({landingSearch: true}).press(), false);
});

test('dashboard follows service entries already enabled on the page', () => {
  const disabled = loadWorkspace();
  disabled.listeners.get('DOMContentLoaded')();
  assert.equal(disabled.chat.hidden, true);
  assert.equal(disabled.nav.hidden, true);
  assert.equal(disabled.awards.hidden, true);

  const enabled = loadWorkspace({services: true});
  enabled.listeners.get('DOMContentLoaded')();
  assert.equal(enabled.awards.hidden, false);
  assert.equal(enabled.chat.hidden, true);
  enabled.trigger.hidden = false;
  enabled.observers[0].callback();
  assert.equal(enabled.chat.hidden, false);
  assert.equal(enabled.nav.hidden, false);
  assert.equal(enabled.chat.frames.length, 1);
  assert.equal(enabled.chat.frames[0].src, 'https://platform.test/chat/panel/?surface=dashboard&account=7');
  assert.equal(enabled.observers.length, 0);
});

test('dashboard rejects an invalid account and messages outside the linked frame', () => {
  const invalid = loadWorkspace({services: true, account: '9007199254740993'});
  invalid.trigger.hidden = false;
  invalid.listeners.get('DOMContentLoaded')();
  assert.equal(invalid.chat.hidden, true);

  const ready = loadWorkspace({services: true});
  ready.trigger.hidden = false;
  ready.listeners.get('DOMContentLoaded')();
  const handle = ready.windowListeners.get('message');
  const source = ready.chat.frames[0].contentWindow;
  const data = {type: 'luojia-assistant:dashboard-size', expanded: true};
  const expanded = 'lj-dashboard-assistant-expanded';
  handle({origin: 'https://another.test', source, data});
  handle({origin: 'https://platform.test', source: {}, data});
  assert.equal(ready.classes.has(expanded), false);
  handle({origin: 'https://platform.test', source, data});
  assert.equal(ready.classes.has(expanded), true);

  const overlay = {type: 'luojia-assistant:dashboard-overlay', open: true};
  const overlayClass = 'lj-dashboard-assistant-overlay';
  handle({origin: 'https://platform.test', source: {}, data: overlay});
  assert.equal(ready.classes.has(overlayClass), false);
  handle({origin: 'https://platform.test', source, data: overlay});
  assert.equal(ready.classes.has(overlayClass), true);
  ready.listeners.get('pointerdown')();
  assert.equal(ready.posted[0].message.type, 'luojia-assistant:dashboard-dismiss');
  assert.equal(ready.posted[0].origin, 'https://platform.test');

  const expression = {type: 'luojia-assistant:mascot', state: 'thinking'};
  handle({origin: 'https://another.test', source, data: expression});
  handle({origin: 'https://platform.test', source: {}, data: expression});
  assert.equal(ready.forwarded.length, 0);
  handle({origin: 'https://platform.test', source, data: expression});
  assert.equal(ready.outer.dataset.aiExpression, 'thinking');
  assert.equal(ready.forwarded[0].type, 'luojia:assistant-expression');
  assert.equal(ready.forwarded[0].detail, 'thinking');

  const id = '00000000-aaaa-4000-8000-000000000001';
  handle({origin: 'https://platform.test', source, data: {type: 'luojia-assistant:conversation', id}});
  assert.equal(new URL(ready.outer.href).searchParams.get('conversation'), id);
  handle({origin: 'https://platform.test', source, data: {type: 'luojia-assistant:conversation', id: '//another.test'}});
  assert.equal(ready.outer.href, 'https://platform.test/chat/');
});
