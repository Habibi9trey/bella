// Admin design prototype behaviour.
document.querySelectorAll('[data-show]').forEach(b => b.addEventListener('click', () => {
  const i = b.previousElementSibling; const show = i.type === 'password';
  i.type = show ? 'text' : 'password'; b.textContent = show ? 'Hide' : 'Show';
  b.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
}));
document.querySelectorAll('[data-open]').forEach(c => c.addEventListener('change', () =>
  c.closest('.hours-row').classList.toggle('closed', !c.checked)));
document.querySelectorAll('.svc .switch input').forEach(c => c.addEventListener('change', () =>
  c.closest('.svc').classList.toggle('is-hidden', !c.checked)));
// Reorder with the arrow buttons (keyboard and touch friendly).
document.querySelectorAll('.svc .icon-btn').forEach(b => b.addEventListener('click', () => {
  const li = b.closest('li'); const up = b.getAttribute('aria-label').includes(' up');
  const sib = up ? li.previousElementSibling : li.nextElementSibling; if (!sib) return;
  up ? li.parentNode.insertBefore(li, sib) : li.parentNode.insertBefore(sib, li);
  const list = [...li.parentNode.children];
  list.forEach((x, i) => { const [u, d] = x.querySelectorAll('.icon-btn'); u.disabled = i === 0; d.disabled = i === list.length - 1; });
  b.disabled ? li.querySelector('.icon-btn:not([disabled])').focus() : b.focus();
}));
const sent = document.querySelector('[data-sent]');
if (sent) sent.closest('form').addEventListener('submit', e => { e.preventDefault(); sent.hidden = false; });
document.querySelectorAll('form:not(:has([data-sent]))').forEach(f => f.addEventListener('submit', e => e.preventDefault()));
