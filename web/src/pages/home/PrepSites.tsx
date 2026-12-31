/* "Which site do you use?" Pick one and see its own steps, what comes across, what does not, and when it last came in.
   Every way in, for a site we know or one we do not, ends in a sheet they look over before anything counts. */
import { page } from '../../here';
import '../../../../connectors/browser/reader.js';
import { useEffect, useRef, useState } from 'react';
import { api, finish } from '../../api/client';
import type { Brought, ImportDraft, PrepSite, PrepSites as Data, TopicTotal } from '../../api/types';
import brand from '../../brand';
import { useApp } from '../../shell/app-state';
import { Button, Copy, Field, Fold, Problem, Row, useAct, useLoad } from '../../ui';
import { count, shortDay } from '../../ui/format';
import { ImportSheet } from './ImportSheet';
import { TotalsSheet } from './TotalsSheet';

const KEEP = 'sources:site', OTHER = 'other';
const other: PrepSite = { id: OTHER, name: 'Another site, a book or a class', url: '', ways: ['file', 'paste', 'shots', 'type'], why: null, steps: ['Open the page that lists your answers: often called history, analytics or review.', 'Copy the list and paste it here. Or bring a file, if the site has an export.', 'If it only shows totals, type those.'],
  comes: ['Right or wrong, topic, time, date and difficulty, as far as your list has them'], missing: ['The questions themselves: they belong to the site'], terms_url: null, tried: false, listed: false, last_at: null, answers: 0, upto: null };

/** "today", "3 days ago". */
export const ago = (iso: string, now = Date.now()): string => {
  const d = Math.floor((now - Date.parse(iso)) / 864e5);
  return d < 1 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`;
};

/** What a copied page or a saved one holds: its tables, and its plain words as a fallback. */
export function readPage(html: string, text = ''): { text: string; tables: ReturnType<typeof globalThis.readResults>['tables'] } {
  if (!html) return { text, tables: [] };
  const body = new DOMParser().parseFromString(html, 'text/html').body;       // parsed, never shown and never run
  return { text, tables: globalThis.readResults(body).tables };
}

export function PrepSites() {
  const { state } = useApp();
  const data = useLoad(api.sites, state.profile?.exam);
  const imports = useLoad(api.imports, state.profile?.exam);
  const [draft, setDraft] = useState<ImportDraft>();
  const { run, busy, error } = useAct();
  const refresh = () => { data.reload(); imports.reload(); };
  // The browser extension opens this page on what it has just sent.
  useEffect(() => {
    const id = new URLSearchParams(location.search).get('look');
    if (id) void run(async () => { setDraft(await api.oneImport(id)); history.replaceState(null, '', location.pathname); });
  }, []);
  const waiting = imports.data?.imports.filter((i) => i.state === 'draft') ?? [], saved = imports.data?.imports.filter((i) => i.state === 'saved') ?? [];
  return (
    <section id="record">
      <div className="head"><h2>Which site do you use?</h2></div>
      <p className="muted">Keep the site you pay for. Bring your results here, not its questions.</p>
      {data.data ? <Picker d={data.data} open={setDraft} refresh={refresh} /> : data.error ? <Problem error={data.error} retry={data.reload} /> : <p className="muted">Loading</p>}
      {waiting.length > 0 && <><h3 className="ps-sub">Waiting for you to look over</h3><ul className="rows">{waiting.map((i) => (
        <Row key={i.id} title={i.name} meta={`${count(i.rows, 'row')}, ${shortDay(i.created_at)}. Not counted yet`}><div className="actions tight">
          <Button look="ghost" disabled={busy} onClick={() => run(async () => { await api.undoImport(i.id); refresh(); })}>Throw away</Button><Button disabled={busy} onClick={() => run(async () => setDraft(await api.oneImport(i.id)))}>Look over</Button></div></Row>))}</ul></>}
      {saved.length > 0 && <><h3 className="ps-sub">What came in</h3><ul className="rows">{saved.map((i) => (
        <Row key={i.id} title={i.name} meta={[i.source && !i.name.includes(i.source) && i.source, count(i.added, 'answer'), `added ${shortDay(i.created_at)}`].filter(Boolean).join(' · ')}>
          <Button look="ghost" disabled={busy} onClick={() => run(async () => { await api.undoImport(i.id); refresh(); })}>Take out</Button></Row>))}</ul></>}
      {error !== undefined && <Problem error={error} />}
      {draft && <ImportSheet first={draft} onClose={() => { setDraft(undefined); refresh(); }} />}
    </section>
  );
}

function Picker({ d, open, refresh }: { d: Data; open: (x: ImportDraft) => void; refresh: () => void }) {
  const { state } = useApp();
  const mine = state.profile?.site?.toLowerCase();
  const all = [...d.sites].sort((a, b) => Number(!!b.last_at) - Number(!!a.last_at) || (b.last_at ?? '').localeCompare(a.last_at ?? '') || Number(b.name.toLowerCase() === mine) - Number(a.name.toLowerCase() === mine)
    || Number(a.ways[0] === 'type') - Number(b.ways[0] === 'type')).concat(other);      // theirs first, then the ones that give the most
  const [id, setId] = useState(() => localStorage.getItem(KEEP) ?? all[0]!.id);
  const site = all.find((s) => s.id === id) ?? all[0]!;
  const pick = (x: string) => { setId(x); localStorage.setItem(KEEP, x); };
  return (
    <div className="ps">
      <div className="ps-list" role="radiogroup" aria-label="Your site">{all.map((s) => (
        <label key={s.id} className={s === site ? 'on' : ''}><input type="radio" name="prep-site" checked={s === site} onChange={() => pick(s.id)} /><span>{s.name}</span>{s.last_at && <small className="num">{ago(s.last_at)}</small>}</label>
      ))}</div>
      <label className="ps-select field"><span>Your site</span><select className="input" value={site.id} onChange={(e) => pick(e.target.value)}>{all.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
      <OneSite key={site.id} s={site} open={open} refresh={refresh} />
    </div>
  );
}

function OneSite({ s, open, refresh }: { s: PrepSite; open: (d: ImportDraft) => void; refresh: () => void }) {
  const [typing, setTyping] = useState<{ first?: TopicTotal[] }>();
  const [key, setKey] = useState<string>();
  const [name, setName] = useState('');
  const [over, setOver] = useState(false);
  const [note, setNote] = useState<string>();
  const [picture, setPicture] = useState<{ file: File; reader: string | null }>();
  const file = useRef<HTMLInputElement>(null);
  const { run, busy, error } = useAct();
  const source = s.id === OTHER ? name.trim() || undefined : s.name;
  const can = (w: PrepSite['ways'][number]) => s.ways.includes(w) && !(page && (w === 'shots' || w === 'extension'));      // both need something outside the page

  const take = (b: Brought) => { if (b.totals) setTyping({ first: b.totals }); else if (b.draft) open(b.draft); };
  const paste = (html: string, text: string) => run(async () => take(await api.bringPaste({ ...readPage(html, text), source })));
  const bring = (f: File | undefined) => f && run(async () => {
    setPicture(undefined);
    if (f.type === 'text/html' || /\.html?$/i.test(f.name)) { const h = await f.text(), p = new DOMParser().parseFromString(h, 'text/html'); take(await api.bringPaste({ ...readPage(h, p.body.innerText), source })); return; }
    const got = await api.bringFile(f, source);
    if (!got.look) return take(got);
    if (!can('shots')) throw Object.assign(new Error(`${s.name} does not allow screenshots of its pages. Type your totals instead.`), { name: 'Said' });
    setPicture({ file: f, reader: (await api.imageReader()).name });
  });
  const look = () => run(async () => {
    try {
      const got = await finish((await api.lookAt(picture!.file, source)).job, (j) => setNote(j.note ?? 'Reading it')) as Brought;
      setPicture(undefined);
      take(got);
    } finally { setNote(undefined); }
  });

  // Listed first, the extension reads a whole history and is the way to do it. Listed later, it only saves copying one page.
  const whole = s.ways[0] === 'extension';
  const extension = can('extension') && <Fold title={whole ? 'Bring in your whole history, with the browser extension' : 'Skip the copying: browser extension, optional'}><ol className="ps-steps">
    <li>Get the folder <code>connectors/browser</code> from <a href={brand.repo} target="_blank" rel="noreferrer">the project page</a>.</li>
    <li>In Chrome or Edge, open <code>chrome://extensions</code>, turn on Developer mode, press Load unpacked, and choose it.</li>
    <li>Give it this key. Then switch on {s.name}, open {whole ? 'the site where you are signed in and press Read all my results' : 'your results there and press Read'}.{key ? <Copy text={key} /> : <Button disabled={busy} onClick={() => run(async () => setKey((await api.extensionKey()).key))}>Show the key</Button>}</li></ol>
    <p className="muted small">{whole ? 'It takes a few minutes. You see every row before you send it, and it goes' : 'It reads only the page in front of you, only when you press Read, and sends it'} only to this computer.</p></Fold>;

  return (
    <div className={over ? 'ps-one over' : 'ps-one'} onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); setOver(true); } }} onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); void bring(e.dataTransfer.files[0]); }}>
      <header><h3>{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a> : s.name}</h3>
        <p className="muted num">{s.last_at ? `${count(s.answers, 'answer')} here. Last came in ${ago(s.last_at)}${s.upto ? `, up to ${shortDay(s.upto)}` : ''}.` : s.id === OTHER ? 'Works for any place you practise.' : 'Nothing from here yet.'}</p></header>
      {s.id === OTHER && <Field label="What is it called?"><input className="input" value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder="So you can tell its results apart" /></Field>}
      {s.why && <p className="ps-why">{s.why}{s.terms_url && <> <a href={s.terms_url} target="_blank" rel="noreferrer">Its terms</a></>}</p>}
      {whole && extension}
      {s.steps.length > 0 && <ol className="ps-steps">{s.steps.map((x) => <li key={x}>{x}</li>)}</ol>}
      {can('paste') && <textarea className="input ps-paste" rows={2} aria-label="Paste your results here" placeholder="Paste your results here" value="" readOnly={busy} onChange={() => undefined}
        onPaste={(e) => { e.preventDefault(); const f = e.clipboardData.files[0]; const h = e.clipboardData.getData('text/html'), t = e.clipboardData.getData('text/plain'); if (f && !t) void bring(f); else if (h || t) void paste(h, t); }} />}
      <div className="actions">
        {!can('paste') && !can('file') && <Button look="primary" disabled={busy} onClick={() => setTyping({})}>Type totals</Button>}
        <Button look={can('file') && s.ways[0] === 'file' ? 'primary' : can('paste') ? 'quiet' : 'ghost'} disabled={busy} onClick={() => file.current!.click()}>{can('shots') ? 'Choose a file or screenshot' : can('paste') || can('file') ? 'Choose a file' : 'I keep my own spreadsheet'}</Button>
        {(can('paste') || can('file')) && <Button look="ghost" disabled={busy} onClick={() => setTyping({})}>Type totals</Button>}
        <input ref={file} type="file" hidden accept={`.csv,.tsv,.txt,.xlsx,.xls,.json,.pdf,.html,.htm${can('shots') ? ',image/*' : ''}`} onChange={(e) => { void bring(e.target.files?.[0]); e.target.value = ''; }} />
      </div>
      {picture && (picture.reader
        ? <div className="note"><p>{picture.reader} can read {picture.file.name} for you. The picture is sent to it, under your own account. Show only your results, not the questions.</p><div className="actions" style={{ marginTop: 10 }}><Button look="primary" disabled={busy} onClick={look}>{busy ? note ?? 'Reading it' : `Read it with ${picture.reader}`}</Button><Button look="ghost" disabled={busy} onClick={() => setPicture(undefined)}>Cancel</Button></div></div>
        : <div className="note"><p>Reading a picture needs an AI you are signed in to. Set one up in Settings, or copy and paste the results.</p></div>)}
      {error !== undefined && <Problem error={error} />}
      <div className="ps-what">
        {s.comes.length > 0 && <div><h4>Comes across</h4><ul>{s.comes.map((x) => <li key={x}>{x}</li>)}</ul></div>}
        {s.missing.length > 0 && <div><h4>Does not</h4><ul>{s.missing.map((x) => <li key={x}>{x}</li>)}</ul></div>}
      </div>
      {s.listed && !s.tried && <p className="muted small">We wrote these steps from the site's public pages and have not tried them with a real account.</p>}
      {!whole && extension}
      {typing && <TotalsSheet site={source} first={typing.first} running={s.id !== OTHER} onClose={() => { setTyping(undefined); refresh(); }} />}
    </div>
  );
}
