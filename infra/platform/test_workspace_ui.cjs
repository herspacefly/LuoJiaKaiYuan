const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const script = fs.readFileSync(`${__dirname}/gitea-custom/public/assets/js/luojia-workspace.js`, 'utf8');

function loadWorkspace({landingSearch = false, searchVisible = true, services = false} = {}) {
  const listeners = new Map();
  const observers = [];
  const chat = {hidden: true};
  const awards = {hidden: true};
  const trigger = {hidden: true};
  const search = {
    getClientRects: () => searchVisible ? [{}] : [],
    focus: () => { document.activeElement = search; },
  };
  const selectors = {
    '[data-lj-nav-search]': search,
    '.lj-home .lj-search input': landingSearch,
    '[data-lj-workspace-chat]': chat,
    '[data-lj-workspace-awards]': awards,
    '[data-luojia-assistant] .lj-assistant-trigger': services ? trigger : null,
  };
  const document = {
    activeElement: null,
    querySelector: selector => selectors[selector],
    getElementById: id => id === 'navbar' ? {querySelector: () => services} : null,
    addEventListener: (event, listener) => listeners.set(event, listener),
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
  vm.runInNewContext(script, {document, HTMLElement, MutationObserver});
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
  return {document, search, HTMLElement, press, listeners, observers, chat, awards, trigger};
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
  assert.equal(disabled.awards.hidden, true);

  const enabled = loadWorkspace({services: true});
  enabled.listeners.get('DOMContentLoaded')();
  assert.equal(enabled.awards.hidden, false);
  assert.equal(enabled.chat.hidden, true);
  enabled.trigger.hidden = false;
  enabled.observers[0].callback();
  assert.equal(enabled.chat.hidden, false);
  assert.equal(enabled.observers.length, 0);
});
