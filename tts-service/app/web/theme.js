// Reveal sections as they scroll into view, and loop the topic strip.
(function () {
  var track = document.querySelector('.strip .track');
  if (track) track.innerHTML += track.innerHTML.replace(/<span>/g, '<span aria-hidden="true">');
  var items = document.querySelectorAll('.reveal');
  if (!items.length || !('IntersectionObserver' in window)) return;
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, { rootMargin: '0px 0px -8% 0px' });
  document.documentElement.classList.add('js');
  items.forEach(function (el) { io.observe(el); });
})();

// Signed in? Then the "ورود / ثبت‌نام" button in the header becomes the account button (phone number).
(function () {
  var btn = document.querySelector('header.top .cell.go');
  if (!btn || !window.fetch) return;
  fetch('/auth/me', { credentials: 'same-origin', cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (me) {
      if (!me || !me.phone) return;
      btn.textContent = me.phone;
      btn.setAttribute('dir', 'ltr');
      btn.href = '/text-to-speech';
      var out = document.createElement('a');
      out.className = 'cell out';
      out.href = '#';
      out.textContent = 'خروج از حساب';
      out.style.display = 'flex';               // stays visible on phones too
      out.addEventListener('click', function (e) {
        e.preventDefault();
        fetch('/auth/logout', { method: 'POST', credentials: 'same-origin' })
          .catch(function () {})
          .then(function () { location.reload(); });
      });
      btn.parentNode.insertBefore(out, btn);
    })
    .catch(function () {});
})();
