// Bella's public page: menu, booking form helpers, gallery, map.
// The server checks everything again; this only gives faster feedback.
(function () {
  window.bellaReady = true; // the page shows everything if this script never runs
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const smooth = () => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth');

  // Phone menu
  const menuBtn = $('.menu-btn');
  const mnav = $('#mobile-nav');
  const closeMenu = () => { menuBtn.setAttribute('aria-expanded', 'false'); mnav.hidden = true; };
  menuBtn.addEventListener('click', () => {
    const open = menuBtn.getAttribute('aria-expanded') === 'true';
    menuBtn.setAttribute('aria-expanded', String(!open));
    mnav.hidden = open;
  });
  $$('#mobile-nav a').forEach(a => a.addEventListener('click', closeMenu));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !mnav.hidden) { closeMenu(); menuBtn.focus(); }
  });

  const form = $('#booking-form');
  const book = $('#book');
  let sel, check = () => true, showServiceInfo = () => {};

  function goToForm(serviceId) {
    closeMenu();
    if (!form) { location.href = '/' + (serviceId ? '?service=' + serviceId : '') + '#book'; return; }
    if (serviceId) { sel.value = serviceId; showServiceInfo(); check('service'); }
    book.scrollIntoView({ behavior: smooth() });
    setTimeout(() => $('#f-name').focus({ preventScroll: true }), 400);
    history.replaceState(null, '', '#book');
  }
  $$('[data-book]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); goToForm(); }));
  $$('[data-service]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); goToForm(a.dataset.service); }));

  // Thank-you screen: move focus there so screen readers announce it.
  const thanks = $('#thanks');
  if (thanks) setTimeout(() => thanks.focus(), 100);

  if (form) {
    sel = $('#f-service');
    const info = $('#service-info');
    const dateIn = $('#f-date');
    const ageField = $('[data-field="age"]');
    const openDays = (dateIn.dataset.openDays || '0,1,2,3,4,5,6').split(',').map(Number);
    const dayNames = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

    showServiceInfo = function () {
      const opt = sel.selectedOptions[0];
      if (!opt || !opt.value) { info.hidden = true; return; }
      $('[data-price-out]', info).textContent = opt.dataset.price;
      $('[data-time-out]', info).textContent = opt.dataset.time;
      info.hidden = false;
    };
    showServiceInfo();
    sel.addEventListener('change', () => { showServiceInfo(); check('service'); });

    $$('input[name="who"]').forEach(r => r.addEventListener('change', () => {
      ageField.hidden = form.who.value !== 'child';
      if (ageField.hidden) ageField.classList.remove('has-error');
      check('who');
    }));
    $$('input[name="time_of_day"]').forEach(r => r.addEventListener('change', () => check('time')));

    function dateProblem() {
      const v = dateIn.value;
      if (!v) return 'Please pick a date.';
      if (v < dateIn.min) return 'Please pick a date from tomorrow onwards.';
      if (dateIn.max && v > dateIn.max) return 'Please pick a date in the next 6 months.';
      const wd = (new Date(v + 'T12:00').getDay() + 6) % 7; // Monday = 0
      if (!openDays.includes(wd)) return `We're closed on ${dayNames[wd]}s. Please pick another day.`;
      return '';
    }
    // Each rule returns '' when fine, or a message (null = use the field's default message).
    const rules = {
      name: () => ($('#f-name').value.trim().length >= 2 ? '' : null),
      phone: () => { const n = $('#f-phone').value.replace(/\D/g, '').length; return n >= 7 && n <= 15 ? '' : null; },
      service: () => (sel.value ? '' : null),
      who: () => (form.who.value ? '' : null),
      age: () => (ageField.hidden || /^\d{1,2}$/.test($('#f-age').value.trim()) ? '' : null),
      date: dateProblem,
      time: () => (form.time_of_day.value ? '' : null),
    };
    check = function (name) {
      const f = $(`[data-field="${name}"]`);
      const problem = rules[name]();
      const err = $('.error', f);
      if (problem === '') f.classList.remove('has-error');
      else { err.textContent = problem || err.dataset.msg; f.classList.add('has-error'); }
      const input = $('input:not([type=radio]),select', f);
      if (input) input.setAttribute('aria-invalid', String(problem !== ''));
      return problem === '';
    };
    ['name', 'phone', 'age'].forEach(n => {
      const input = $(`[data-field="${n}"] input`);
      input.addEventListener('blur', () => { if (input.value) check(n); });
      input.addEventListener('input', () => { if ($(`[data-field="${n}"]`).classList.contains('has-error')) check(n); });
    });
    dateIn.addEventListener('change', () => check('date'));

    form.addEventListener('submit', e => {
      const bad = Object.keys(rules).filter(n => !check(n));
      if (bad.length) {
        e.preventDefault();
        $('input,select', $(`[data-field="${bad[0]}"]`)).focus();
        return;
      }
      const btn = $('button[type=submit]', form);
      btn.disabled = true;
      btn.textContent = 'Sending…';
    });

    // Errors from the server: focus the first one.
    const firstErr = $('.has-error input, .has-error select', form);
    if (firstErr) setTimeout(() => firstErr.focus(), 100);
  }

  // Gallery filter + lightbox (the gallery only exists once real photos are added)
  const status = $('#gallery-status');
  $$('.filters button').forEach(b => b.addEventListener('click', () => {
    $$('.filters button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    const f = b.dataset.filter;
    let n = 0;
    $$('.gallery li').forEach(li => { li.hidden = f !== 'all' && li.dataset.cat !== f; if (!li.hidden) n++; });
    if (status) status.textContent = `Showing ${n} photo${n === 1 ? '' : 's'}`;
  }));
  const lb = $('.lightbox');
  if (lb) {
    let opener;
    const img = $('#lb-img');
    $$('.gallery button').forEach(b => b.addEventListener('click', () => {
      opener = b;
      img.src = b.dataset.full;
      img.alt = b.dataset.caption;
      $('#lb-caption').textContent = b.dataset.caption;
      lb.showModal();
    }));
    $('[data-close]', lb).addEventListener('click', () => lb.close());
    lb.addEventListener('click', e => { if (e.target === lb) lb.close(); });
    lb.addEventListener('close', () => opener && opener.focus());
  }

  // Style cards: arrow buttons appear when there are more cards than fit on screen.
  const rail = $('.carousel');
  const btns = $('[data-carousel-btns]');
  if (rail && btns) {
    const [prev, next] = $$('button', btns);
    const step = () => { const c = $('.style-card', rail); return c ? c.getBoundingClientRect().width + 24 : 300; };
    const update = () => {
      const max = rail.scrollWidth - rail.clientWidth;
      btns.hidden = max < 8;
      prev.disabled = rail.scrollLeft < 8;
      next.disabled = rail.scrollLeft > max - 8;
    };
    $$('button', btns).forEach(b => b.addEventListener('click', () => {
      const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
      rail.scrollBy({ left: step() * Number(b.dataset.dir), behavior: still ? 'auto' : 'smooth' });
    }));
    rail.addEventListener('scroll', update, { passive: true });
    addEventListener('resize', update);
    update();
  }

  // Header hairline once the page scrolls.
  const header = $('.site-header');
  const onScroll = () => header.classList.toggle('is-scrolled', scrollY > 8);
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // Gentle fade-in as sections arrive. Without IntersectionObserver, show everything.
  const reveals = $$('.reveal');
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver(entries => entries.forEach(en => {
      if (en.isIntersecting) { en.target.classList.add('is-in'); io.unobserve(en.target); }
    }), { rootMargin: '0px 0px -8% 0px' });
    reveals.forEach(el => io.observe(el));
  } else {
    reveals.forEach(el => el.classList.add('is-in'));
  }

  // Map loads only when asked for: no third-party requests on page load.
  const mapBtn = $('#load-map');
  if (mapBtn) mapBtn.addEventListener('click', () => {
    const map = $('#map');
    const iframe = document.createElement('iframe');
    iframe.title = "Map showing Bella's Hair Braiding";
    iframe.src = 'https://www.google.com/maps?q=' + encodeURIComponent(map.dataset.q) + '&output=embed';
    map.appendChild(iframe);
    mapBtn.hidden = true;
  });
})();
