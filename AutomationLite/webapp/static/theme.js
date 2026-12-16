/* Light / dark theme, shared by the app, the sign-in pages (served as /assets/theme.js) and inlined in the app head.
   The choice made with a toggle is kept in this browser (localStorage); without one the system setting applies.
   Runs in <head>, before the page is painted, so a dark page never flashes light. */
(function () {
  var KEY = 'autoplay-theme', root = document.documentElement;
  var media = window.matchMedia('(prefers-color-scheme: dark)');
  function stored() { try { var v = localStorage.getItem(KEY); return v === 'light' || v === 'dark' ? v : null; } catch (e) { return null; } }
  function apply(theme) { root.setAttribute('data-theme', theme); }
  apply(stored() || (media.matches ? 'dark' : 'light'));
  media.addEventListener('change', function () { if (!stored()) apply(media.matches ? 'dark' : 'light'); });
  window.anyToggleTheme = function () {
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem(KEY, next); } catch (e) {}
    apply(next);
  };
  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('[data-theme-toggle]')) window.anyToggleTheme();
  });
})();
