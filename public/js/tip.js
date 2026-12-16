// Explanations for labels: <span class="tip" tabindex="0" data-tip="...">Label</span>.
//
// One box, placed above the label on hover, keyboard focus or tap. It is
// positioned against the window, so a table that scrolls sideways can't clip
// it. If there is no room above, it opens below. On a phone it sits along the
// bottom of the screen. Without this script the CSS in site.css shows the
// same text.
(function () {
  const box = document.createElement('div');
  box.className = 'tip-box';
  box.setAttribute('role', 'tooltip');
  box.hidden = true;
  document.body.appendChild(box);
  document.documentElement.classList.add('tip-js');

  function show(el) {
    box.textContent = el.dataset.tip || '';
    if (!box.textContent) return;
    box.hidden = false;
    const bar = window.matchMedia('(max-width: 39.99rem)').matches;
    box.classList.toggle('bar', bar);
    if (bar) {
      box.style.left = '';
      box.style.top = '';
      return;
    }
    const r = el.getBoundingClientRect();
    const left = Math.min(Math.max(8, r.left), window.innerWidth - box.offsetWidth - 8);
    let top = r.top - box.offsetHeight - 6;
    if (top < 8) top = r.bottom + 6;
    box.style.left = left + 'px';
    box.style.top = top + 'px';
  }

  function hide() {
    box.hidden = true;
  }

  function tipOf(e) {
    return e.target instanceof Element ? e.target.closest('.tip') : null;
  }

  document.addEventListener('mouseover', function (e) {
    const t = tipOf(e);
    if (t) show(t);
  });
  document.addEventListener('mouseout', function (e) {
    const t = tipOf(e);
    if (t && !t.contains(e.relatedTarget)) hide();
  });
  document.addEventListener('focusin', function (e) {
    const t = tipOf(e);
    if (t) show(t);
  });
  document.addEventListener('focusout', function (e) {
    if (tipOf(e)) hide();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') hide();
  });
  window.addEventListener('scroll', hide, { passive: true, capture: true });
}());
