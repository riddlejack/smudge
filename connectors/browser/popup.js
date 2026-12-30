/* The whole program. No background worker and no script that waits on a page: nothing runs until this window is open and Read is pressed. */
'use strict';
const $ = (id) => document.getElementById(id);
let tab, tables, conn;

const said = (el, text, bad) => { el.textContent = text; el.classList.toggle('bad', !!bad); };
const pattern = (s) => ({ origins: [`https://*.${s.host}/*`] });

async function ask(path, body, c = conn) {
  let r;
  try {
    r = await fetch(c.app + path, { method: body ? 'POST' : 'GET', headers: { 'X-Import-Key': c.key, 'Content-Type': 'application/json' }, body: body && JSON.stringify(body), credentials: 'omit', redirect: 'error' });
  } catch { throw new Error('The app does not answer. Start it, then try again.'); }
  const got = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(got.error ? [got.error.message, got.error.fix].filter(Boolean).join(' ') : 'The app could not take that.');
  return got;
}

async function draw() {
  conn = (await chrome.storage.local.get('conn')).conn;
  $('setup').hidden = !!conn;
  $('sites').hidden = !conn;
  [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const site = tab && siteOf(tab.url);          // the address is only visible on a site that is switched on
  $('read').hidden = !conn || !site;
  if (site) $('where').textContent = site.name;
  const list = $('sites').querySelector('ul');
  list.replaceChildren(...await Promise.all(SITES.map(async (s) => {
    const li = document.createElement('li'), label = document.createElement('label'), box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = await chrome.permissions.contains(pattern(s));
    box.onchange = async () => { await (box.checked ? chrome.permissions.request(pattern(s)) : chrome.permissions.remove(pattern(s))); draw(); };
    label.append(s.name, box);
    li.append(label);
    return li;
  })));
}

$('setup').querySelector('form').onsubmit = async (e) => {
  e.preventDefault();
  const app = appAt($('app').value.trim());
  if (!app) return said($('setup-said'), 'The app runs on this computer: its address starts with http://127.0.0.1', true);
  const c = { app, key: $('key').value.trim() };
  try { await ask('/api/ext/hello', null, c); await chrome.storage.local.set({ conn: c }); draw(); } catch (x) { said($('setup-said'), x.message, true); }
};
$('forget').onclick = async () => { await chrome.storage.local.remove('conn'); $('key').value = ''; draw(); };

$('go').onclick = async () => {
  tables = null;
  $('peek').hidden = $('send').hidden = true;
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['reader.js'] });
    const [{ result }] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => ({ url: location.origin + location.pathname, ...readResults(document.body) }) });
    if (!siteOf(result.url)) return said($('found'), 'This page is not on a site that is switched on.', true);
    const big = result.tables.sort((a, b) => b.rows.length - a.rows.length);
    if (!big.length) return said($('found'), 'No list of results on this page. Open the page that lists your answers.', true);
    tables = { url: result.url, tables: big.slice(0, 200) };
    const all = tables.tables.reduce((n, x) => n + x.rows.length, 0);
    said($('found'), `${all} rows${big.length > 1 ? ` in ${big.length} lists` : ''}. This is all that will be sent${result.left ? `; ${result.left} long texts were left out` : ''}.`);
    const row = (tag, cells) => { const tr = document.createElement('tr'); tr.append(...cells.map((c) => { const x = document.createElement(tag); x.textContent = c; return x; })); return tr; };
    $('peek').querySelector('table').replaceChildren(...tables.tables.flatMap((x) => [row('th', x.columns), ...x.rows.map((r) => row('td', x.columns.map((c) => r[c])))]));
    $('peek').hidden = $('send').hidden = false;
  } catch { said($('found'), 'This page could not be read. Reload it and try again.', true); }
};

$('send').onclick = async () => {
  $('send').disabled = true;
  try {
    const { id } = await ask('/api/ext/results', tables);
    await chrome.tabs.create({ url: `${conn.app}/sources?look=${encodeURIComponent(id)}` });      // nothing counts until they save it there
  } catch (x) { said($('found'), x.message, true); }
  $('send').disabled = false;
};
draw();
