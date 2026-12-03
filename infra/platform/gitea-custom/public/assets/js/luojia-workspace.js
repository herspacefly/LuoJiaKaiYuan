(() => {
  const search = document.querySelector('[data-lj-nav-search]');
  const menu = document.getElementById('navbar');
  const toggle = document.getElementById('navbar-expand-toggle');

  if (toggle && menu) {
    const syncExpanded = () => toggle.setAttribute('aria-expanded', String(menu.classList.contains('navbar-menu-open')));
    new MutationObserver(syncExpanded).observe(menu, {attributes: true, attributeFilter: ['class']});
    syncExpanded();
  }

  const awards = document.querySelector('[data-lj-workspace-awards]');
  if (awards && menu?.querySelector('[data-awards-nav]')) awards.hidden = false;

  const chat = document.querySelector('[data-lj-workspace-chat]');
  if (chat) {
    document.addEventListener('DOMContentLoaded', () => {
      const trigger = document.querySelector('[data-luojia-assistant] .lj-assistant-trigger');
      if (!trigger || !trigger.hidden) {
        chat.hidden = !trigger;
        return;
      }
      const observer = new MutationObserver(() => {
        if (trigger.hidden) return;
        chat.hidden = false;
        observer.disconnect();
      });
      observer.observe(trigger, {attributes: true, attributeFilter: ['hidden']});
    }, {once: true});
  }

  if (!search || document.querySelector('.lj-home .lj-search input')) return;

  document.addEventListener('keydown', (event) => {
    if (event.key !== '/' || event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey || event.metaKey) return;
    const target = event.target;
    if (target instanceof HTMLElement && (target.isContentEditable || target.closest('input, textarea, select, [role="textbox"], dialog[open], [aria-modal="true"]'))) return;
    if (!search.getClientRects().length) return;
    search.focus();
    if (document.activeElement === search) event.preventDefault();
  });
})();
