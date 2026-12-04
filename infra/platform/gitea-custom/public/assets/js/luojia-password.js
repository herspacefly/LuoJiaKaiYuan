(() => {
  const accountPath = document.currentScript.dataset.accountPath;
  const form = Array.from(document.forms).find(form => (
    form.method === 'post' && new URL(form.action).pathname === accountPath
      && form.querySelector('#password[autocomplete="new-password"]')
      && form.querySelector('#retype[autocomplete="new-password"]')
  ));
  if (!form) return;

  const toggleTemplate = document.getElementById('luojia-password-toggle');
  for (const id of ['old_password', 'password', 'retype']) {
    const input = form.elements.namedItem(id);
    if (!(input instanceof HTMLInputElement) || input.type !== 'password') continue;

    const field = document.createElement('div');
    field.className = 'luojia-password-field';
    const button = toggleTemplate.content.firstElementChild.cloneNode(true);
    const label = input.labels[0].textContent.trim();
    button.setAttribute('aria-label', button.getAttribute('aria-label') + label);
    button.setAttribute('aria-controls', input.id);
    button.addEventListener('click', () => {
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(show));
    });

    input.before(field);
    field.append(input, button);

    if (id === 'password') {
      const hint = document.getElementById('luojia-password-hint').content.firstElementChild.cloneNode(true);
      field.after(hint);
      const descriptions = input.getAttribute('aria-describedby');
      input.setAttribute('aria-describedby', descriptions ? descriptions + ' ' + hint.id : hint.id);
    }
  }
})();
