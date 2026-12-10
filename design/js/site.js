// Design prototype behaviour. In the build, the server renders services/hours from the
// database and validates everything again on submit.
(function () {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];

  // Mobile menu
  const menuBtn = $('.menu-btn');
  const mnav = $('#mobile-nav');
  menuBtn.addEventListener('click', () => {
    const open = menuBtn.getAttribute('aria-expanded') === 'true';
    menuBtn.setAttribute('aria-expanded', String(!open));
    mnav.hidden = open;
  });
  $$('#mobile-nav a').forEach(a => a.addEventListener('click', () => {
    menuBtn.setAttribute('aria-expanded', 'false'); mnav.hidden = true;
  }));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !mnav.hidden) { mnav.hidden = true; menuBtn.setAttribute('aria-expanded', 'false'); menuBtn.focus(); }
  });

  // Booking form
  const form = $('#booking-form');
  const sel = $('#f-service');
  const info = $('#service-info');
  const dateIn = $('#f-date');
  const tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate() + 1);
  dateIn.min = tomorrow.toISOString().slice(0, 10);

  function showServiceInfo() {
    const opt = sel.selectedOptions[0];
    if (!opt || !opt.value) { info.hidden = true; return; }
    $('[data-price-out]', info).textContent = opt.dataset.price;
    $('[data-time-out]', info).textContent = opt.dataset.time;
    info.hidden = false;
  }
  sel.addEventListener('change', () => { showServiceInfo(); check('service'); });

  function openForm(service) {
    if (service) { sel.value = service; showServiceInfo(); }
    $('#book').scrollIntoView();
    setTimeout(() => $('#f-name').focus({ preventScroll: true }), 350);
  }
  $$('[data-book]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); showForm(); openForm(); }));
  $$('[data-service]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); showForm(); openForm(a.dataset.service); }));

  // "Who is it for" -> child age
  const ageField = $('[data-field="age"]');
  $$('input[name="who"]').forEach(r => r.addEventListener('change', () => {
    ageField.hidden = r.value !== 'child' || !r.checked;
    check('who');
  }));
  $$('input[name="time"]').forEach(r => r.addEventListener('change', () => check('time')));

  const rules = {
    name: () => $('#f-name').value.trim().length >= 2,
    phone: () => $('#f-phone').value.replace(/[^\d]/g, '').length >= 7,
    service: () => !!sel.value,
    who: () => !!form.who.value,
    age: () => ageField.hidden || /^\d{1,2}$/.test($('#f-age').value.trim()),
    date: () => !!dateIn.value && dateIn.value >= dateIn.min,
    time: () => !!form.time.value,
  };
  function check(name) {
    const f = $(`[data-field="${name}"]`);
    const ok = rules[name]();
    f.classList.toggle('has-error', !ok);
    const input = $('input,select', f);
    if (input && input.type !== 'radio') input.setAttribute('aria-invalid', String(!ok));
    return ok;
  }
  ['name', 'phone', 'age', 'date'].forEach(n => {
    const input = $(`[data-field="${n}"] input`);
    input.addEventListener('blur', () => { if (input.value || n === 'date') check(n); });
    input.addEventListener('input', () => { if ($(`[data-field="${n}"]`).classList.contains('has-error')) check(n); });
  });

  form.addEventListener('submit', e => {
    e.preventDefault();
    const bad = Object.keys(rules).filter(n => !check(n));
    if (bad.length) {
      const first = $(`[data-field="${bad[0]}"] input, [data-field="${bad[0]}"] select`);
      first && first.focus();
      return;
    }
    const name = $('#f-name').value.trim().split(/\s+/)[0];
    const d = new Date(dateIn.value + 'T12:00');
    showThanks({
      name,
      service: sel.selectedOptions[0].text,
      date: d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }),
      time: form.time.value[0].toUpperCase() + form.time.value.slice(1),
    });
  });

  function showThanks(d) {
    const t = $('#thanks');
    if (d) {
      $('[data-name]', t).textContent = d.name;
      ['service', 'date', 'time'].forEach(k => ($(`[data-sum="${k}"]`, t).textContent = d[k]));
    }
    form.hidden = true; t.hidden = false;
    t.focus({ preventScroll: true });
    if (d) $('#book').scrollIntoView();
  }
  function showForm() { form.hidden = false; $('#thanks').hidden = true; }

  // Design-board states
  if (location.hash === '#thanks') { showThanks(); setTimeout(() => $('#thanks').scrollIntoView({ block: 'center' }), 50); }
  if (location.hash === '#errors') {
    sel.value = 'knotless'; showServiceInfo();
    $('#f-name').value = 'Amara';
    dateIn.value = '2020-01-01';
    ['phone', 'who', 'date', 'time'].forEach(check);
    setTimeout(() => $('#booking-form').scrollIntoView(), 50);
  }
  if (new URLSearchParams(location.search).has('reviews')) $('#reviews').hidden = false;
  if (new URLSearchParams(location.search).has('menu')) menuBtn.click();

  // Gallery filter + lightbox
  $$('.filters button').forEach(b => b.addEventListener('click', () => {
    $$('.filters button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    const f = b.dataset.filter;
    $$('.gallery li').forEach(li => (li.hidden = f !== 'all' && li.dataset.cat !== f));
  }));
  const lb = $('.lightbox');
  $$('.gallery button').forEach(b => b.addEventListener('click', () => {
    const label = b.querySelector('.ph').firstChild.textContent.trim();
    $('#lb-photo').textContent = label + ' (large photo)';
    $('#lb-caption').textContent = label;
    lb.showModal();
  }));
  $('[data-close]', lb).addEventListener('click', () => lb.close());
  lb.addEventListener('click', e => { if (e.target === lb) lb.close(); });

  // Map loads only on tap
  $('#load-map').addEventListener('click', () => {
    $('#map').innerHTML = '<p style="margin:0"><strong>Map of [ADDRESS], [CITY]</strong><br>The embedded map loads here, only after a tap.</p>';
  });
})();
