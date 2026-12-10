// Admin area helpers. Everything also works without JavaScript.
document.documentElement.classList.add('js');

// Show / hide password
document.querySelectorAll('[data-show]').forEach(b => b.addEventListener('click', () => {
  const i = b.previousElementSibling;
  const show = i.type === 'password';
  i.type = show ? 'text' : 'password';
  b.textContent = show ? 'Hide' : 'Show';
  b.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
}));

// Opening hours: hide the times for closed days
document.querySelectorAll('[data-open]').forEach(c => c.addEventListener('change', () =>
  c.closest('.hours-row').classList.toggle('closed', !c.checked)));

// Confirm before deleting
document.querySelectorAll('form[data-confirm]').forEach(f => f.addEventListener('submit', e => {
  if (!confirm(f.dataset.confirm)) e.preventDefault();
}));
