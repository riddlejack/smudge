/* Before first paint, so the page never flashes the wrong theme. Light until someone picks another in Settings. */
try {
  var t = localStorage.getItem('theme');
  if (t !== 'system') document.documentElement.dataset.theme = t === 'dark' ? 'dark' : 'light';
} catch (e) { document.documentElement.dataset.theme = 'light'; }
