// An email link does nothing visible on a computer without an email app.
// So a click also copies the address and says so for a few seconds.
(function () {
  var note = document.createElement('div'), timer;
  note.setAttribute('role', 'status');
  note.className = 'mail-note';
  var css = document.createElement('style');
  css.textContent = '.mail-note{position:fixed;left:0;right:0;bottom:7rem;margin:0 auto;width:fit-content;max-width:calc(100vw - 2rem);z-index:9500;padding:.6rem 1rem;border-radius:8px;background:#1e1e24;color:#fff;border:1px solid #c8c5d0;font:600 15px/1.4 Inter,system-ui,sans-serif;text-align:center;overflow-wrap:anywhere;pointer-events:none}.mail-note:empty{display:block;visibility:hidden}@media print{.mail-note{display:none}}';
  document.head.appendChild(css);
  document.body.appendChild(note);

  function say(text) {
    clearTimeout(timer);
    note.textContent = text;
    timer = setTimeout(function () { note.textContent = ''; }, 5000);
  }
  document.addEventListener('click', function (e) {
    var link = e.target.closest('a[href^="mailto:"]');
    if (!link) return;
    var address = link.getAttribute('href').slice(7).split('?')[0];
    var plain = function () { say('Email: ' + address); };
    if (!navigator.clipboard) return plain();
    navigator.clipboard.writeText(address).then(function () { say('Email copied: ' + address); }, plain);
  });
})();
