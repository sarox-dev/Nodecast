document.querySelectorAll('button[data-copy]').forEach((button) => {
  button.addEventListener('click', async () => {
    const field = document.getElementById(button.dataset.copy);
    const status = document.getElementById('copy-status');
    field.select();
    try {
      await navigator.clipboard.writeText(field.value);
      status.textContent = 'Copied to clipboard.';
    } catch {
      status.textContent = 'Text selected. Use your keyboard to copy it.';
    }
  });
});

document.getElementById('client-settings')?.addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const error = document.getElementById('client-error');
  const submit = form.querySelector('button[type="submit"]');
  error.hidden = true;
  submit.disabled = true;
  try {
    const response = await fetch(form.action, {method: 'POST', body: new URLSearchParams(new FormData(form))});
    if (response.redirected && response.ok) {
      window.location.assign(response.url);
      return;
    }
    const result = await response.json();
    error.textContent = typeof result.detail === 'string' ? result.detail : 'Could not save allowed clients.';
  } catch {
    error.textContent = 'Could not reach Nodecast. Try again.';
  } finally {
    submit.disabled = false;
  }
  error.hidden = false;
});

const publicOrigin = document.getElementById('public-origin');
publicOrigin?.addEventListener('input', () => {
  const hint = document.getElementById('public-origin-help');
  const copy = document.querySelector('[data-copy="mcp-env"]');
  const config = document.getElementById('mcp-env');
  const entered = publicOrigin.value.trim();
  let origin = '';
  try {
    const url = new URL(entered);
    if (url.protocol === 'https:' && !url.username && !url.password &&
        url.pathname === '/' && !url.search && !url.hash) origin = url.origin;
  } catch {
    // An incomplete address is expected while typing.
  }
  copy.disabled = Boolean(entered && !origin);
  hint.textContent = copy.disabled ? 'Enter an HTTPS origin without a path, query or fragment.'
    : 'Enter the address supplied by your tunnel or reverse proxy.';
  config.value = 'NODECAST_PUBLIC_ORIGIN=' + (origin || 'https://your-nodecast-host') +
    '\nNODECAST_MCP_OAUTH_ENABLED=true\nCOOKIE_SECURE=true';
});

const guideButtons = document.querySelectorAll('.mcp-guide-button');
guideButtons.forEach((button) => {
  button.addEventListener('click', () => {
    const expand = button.getAttribute('aria-expanded') === 'false';
    guideButtons.forEach((guideButton) => {
      const active = guideButton === button && expand;
      guideButton.setAttribute('aria-expanded', String(active));
      document.getElementById(guideButton.getAttribute('aria-controls')).hidden = !active;
    });
  });
});
