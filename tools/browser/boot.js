/* The app with nothing installed: its own Python runs in this page, and /api/ goes to it instead of to a server. The record is a file in this browser's storage. */
const V = '__FILES__', COPIED = 'copied-at';
const say = (t) => { const e = document.getElementById('boot'); if (e) e.textContent = t; };
const sync = (fs, read) => new Promise((ok, no) => fs.syncfs(read, (e) => (e ? no(e) : ok())));
const said = (m) => Object.assign(new Error(m), { name: 'Said' });      // words for the student, shown as they are
const got = async (f) => { const r = await fetch(`/${V}/${f}`); if (!r.ok) throw new Error(`${f}: ${r.status}`); return r; };
let moved = false;
try {
  // Two tabs on one record would overwrite each other, so the newest one takes it and the older one stops. A phone keeps old tabs for weeks, so asking them to close one would not do.
  if (navigator.locks) await new Promise((ok) => {
    navigator.locks.request('record', { steal: true }, () => { ok(); return new Promise(() => {}); }).catch(() => {
      moved = true; document.body.innerHTML = '<p role="status" style="font:17px/1.5 system-ui;padding:32px 24px">This is open in a newer tab. <button type="button" onclick="location.reload()" style="font:inherit">Use it here</button></p>';
    });
  });
  const { loadPyodide } = await import(`/${V}/pyodide.mjs`);
  const py = await loadPyodide({ indexURL: `/${V}/` });
  const need = '__NEED__', left = () => need.filter((n) => !(n in py.loadedPackages));
  for (let k = 0; k < 4 && left().length; k++) await py.loadPackage(left(), { messageCallback: () => {}, errorCallback: () => {} }).catch(() => {});      // Safari's engine now and then drops one it has cached, and without the time zones today could be the wrong day
  if (left().length) throw new Error(`Not loaded: ${left()}`);
  const fs = py.FS;
  fs.mkdirTree('/data'); fs.mount(fs.filesystems.IDBFS, {}, '/data'); await sync(fs, true);
  py.unpackArchive(await (await got('app.zip')).arrayBuffer(), 'zip', { extractDir: '/app' });
  py.runPython(await (await got('bridge.py')).text());
  const call = py.globals.get('call'), real = window.fetch.bind(window);
  const warn = (on) => {                                             // a full disk or a private window: say so, because the answers are only in memory
    let e = document.getElementById('unsaved'); if (!on) return e?.remove(); if (e) return;
    e = Object.assign(document.createElement('p'), { id: 'unsaved', textContent: 'This browser is not saving your answers. Before you close this page, go to Settings and save a copy.' });
    e.setAttribute('role', 'alert'); e.style.cssText = 'position:fixed;inset:0 0 auto;z-index:99;margin:0;padding:12px 20px;font:15px/1.4 system-ui;background:#AC281B;color:#fff'; document.body.append(e);
  };
  let saving = null, again = false, pdf = false, kept = false;
  const save = () => { if (moved) return Promise.resolve(); if (saving) { again = true; return saving; } saving = sync(fs, false).then(() => warn(false), (e) => { console.error(e); warn(true); }).finally(() => { saving = null; if (again) { again = false; void save(); } }); return saving; };
  window.fetch = async (i, o = {}) => {
    const u = new URL(typeof i === 'string' ? i : i.url ?? String(i), location.href);
    if (u.origin !== location.origin || !u.pathname.startsWith('/api/')) return real(i, o);
    if (moved) return new Promise(() => {});
    const method = (o.method ?? 'GET').toUpperCase(), body = o.body == null ? new Uint8Array() : new Uint8Array(await new Response(o.body).arrayBuffer());
    if (body[0] === 0x25 && body[1] === 0x50 && !pdf) {
      try { await got('__PDF__'); await py.loadPackage(`/${V}/__PDF__`, { messageCallback: () => {} }); pdf = true; }
      catch (e) { console.error(e); return new Response(JSON.stringify({ error: { message: 'The part that reads PDFs did not load.', fix: 'Check your connection, then try again.' } }), { status: 503, headers: { 'Content-Type': 'application/json' } }); }
    }      // %P: a PDF, so its reader comes now
    if (method !== 'GET' && !kept) { kept = true; void navigator.storage?.persist?.().catch(() => {}); }      // asks the browser not to clear the record to save space
    const [status, type, out] = call(method, u.pathname + u.search, body, JSON.stringify([...new Headers(o.headers ?? {})])).toJs();
    if (method !== 'GET') await save();                             // an answer is on record before the page says so
    return new Response(out, { status, headers: { 'Content-Type': type } });
  };
  window.__page = {
    copied: () => localStorage.getItem(COPIED),
    save: async () => {
      const r = await fetch('/api/export'); if (!r.ok) throw said('The copy could not be made.');
      const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(await r.blob()), download: `__SLUG__-${new Date().toLocaleDateString('en-CA')}.zip` });
      document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); localStorage.setItem(COPIED, new Date().toISOString());
    },
    load: async (f) => { const no = py.globals.get('load')(new Uint8Array(await f.arrayBuffer())); if (no) throw said(no); await sync(fs, false); location.href = '/'; },
  };
  document.getElementById('boot')?.remove();
  await import('__ENTRY__');
} catch (e) { console.error(e); say(await fetch('/', { cache: 'no-store' }).then((r) => r.ok, () => false) ? 'This did not start. Reload the page. If it stops here again, update your browser. Answers you saved before are still in this one.' : 'The connection dropped before everything loaded. Check it, then reload this page.'); }
