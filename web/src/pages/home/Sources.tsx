/* Where questions and results come from: free official tests, other prep sites, and chats in other apps. */
import { page } from '../../here';
import './home.css';
import { useEffect, useRef, useState } from 'react';
import { api, finish } from '../../api/client';
import type { Client, Connect, OfficialSource } from '../../api/types';
import { useApp, useScreen } from '../../shell/app-state';
import { Button, Copy, Fold, LinkButton, Page, Problem, Row, useAct, useLoad } from '../../ui';
import { count, shortDay } from '../../ui/format';
import { ChatsSheet } from './ChatsSheet';
import { PrepSites } from './PrepSites';

/** Three parts that do not wait for each other: if one cannot load, the others still work. */
export function Sources() {
  const { state } = useApp();
  const data = useLoad(api.sources, state.profile?.exam);
  useScreen({ line: 'Sources: results from other prep sites, free official practice, other apps', label: 'Sources' });
  const site = state.profile?.stage === 'site';
  const tests = data.data?.official;
  const next = tests?.find((o) => o.how === 'fetch' && o.state === 'none');
  useEffect(() => { if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView(); }, [!data.data]);
  const official = (
    <section id="official" key="official">
      <div className="head"><h2>Free official practice</h2></div>
      {tests?.length ? <ul className="rows">{tests.map((o) => <Official key={o.id} o={o} main={!site && o === next} reload={data.reload} />)}</ul>
        : tests ? <p className="muted">None found for this exam yet.</p> : data.error ? <Problem error={data.error} retry={data.reload} /> : <p className="muted">Loading</p>}
    </section>
  );
  return <Page title="Sources"><PrepSites />{official}{!page && <Apps />}</Page>;
}

function Official({ o, main, reload }: { o: OfficialSource; main: boolean; reload: () => void }) {
  const [note, setNote] = useState<string>();
  const { run, busy, error } = useAct();
  const file = useRef<HTMLInputElement>(null);
  const follow = (job: string) => finish(job, (j) => setNote(j.total && !/\d/.test(j.note ?? '') ? `${j.note ?? 'Getting it'}, ${Math.round((100 * j.done) / j.total)}%` : j.note ?? 'Getting it'));
  const get = (start: () => Promise<{ job: string }>) => run(async () => { try { await follow((await start()).job); } finally { setNote(undefined); reload(); } });
  // The page was closed while it was downloading: pick it up again.
  useEffect(() => { if (o.state === 'fetching' && o.job) { const job = o.job; void get(async () => ({ job })); } }, [o.state, o.job]);

  const bad = error ?? o.error;
  const ready = o.state === 'ready';
  const meta = note ?? (ready ? `${count(o.questions, 'question')} ready in Practice` : [o.publisher, o.what, o.when].filter(Boolean).map((x) => x!.replace(/\.$/, '')).join(' · '));
  return (
    <Row title={o.name} meta={<><span aria-live="polite">{meta}</span>{bad !== null && bad !== undefined && !busy && <span className="row-bad" role="alert">{(bad as OfficialSource['error'])!.message} {(bad as OfficialSource['error'])!.fix}</span>}</>}>
      <div className="actions tight">
        {(page || o.how === 'link') && <LinkButton to={o.url}>Open</LinkButton>}
        {!page && o.how === 'fetch' && !ready && bad && <><Button look="ghost" disabled={busy} onClick={() => file.current!.click()}>Use my file</Button><LinkButton to={o.url} look="ghost">Open the page</LinkButton></>}
        {!page && o.how === 'fetch' && !ready && <Button look={main ? 'primary' : 'quiet'} disabled={busy} onClick={() => get(() => api.fetchSource(o.id))}>{busy ? 'Getting it' : bad ? 'Try again' : 'Get'}</Button>}
        {ready && <><Button look="ghost" disabled={busy} onClick={() => run(async () => { await api.dropSource(o.id); reload(); })}>Remove</Button><LinkButton to="/practice">Practice</LinkButton></>}
        <input ref={file} type="file" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void get(() => api.giveSource(o.id, f)); }} />
      </div>
    </Row>
  );
}

function Apps() {
  const data = useLoad(api.connect);
  return (
    <section id="apps">
      <div className="head"><h2>Use it inside Claude, ChatGPT or Codex</h2></div>
      {data.data ? <AppList c={data.data} reload={data.reload} /> : data.error ? <Problem error={data.error} retry={data.reload} /> : null}
    </section>
  );
}

function AppList({ c, reload }: { c: Connect; reload: () => void }) {
  const [chats, setChats] = useState(false);
  const { run, busy, error } = useAct();
  return (
    <>
      <p className="muted">It can read your record, quiz you, and save what you learn.</p>
      <ul className="rows" style={{ marginTop: 16 }}>
        {c.clients.map((x) => <App key={x.id} c={x} />)}
        <Row title="Past chats" meta={c.chats.length ? c.chats.map((x) => `${count(x.threads, 'chat')} from ${x.source}`).join(', ') : 'From a Claude or ChatGPT export'}>
          <div className="actions tight">
            {c.chats.some((x) => x.id) && <Button look="ghost" disabled={busy} onClick={() => run(async () => { for (const x of c.chats) if (x.id) await api.dropChats(x.id); reload(); })}>Take out</Button>}
            <Button onClick={() => setChats(true)}>Bring in</Button>
          </div>
        </Row>
      </ul>
      {error !== undefined && <Problem error={error} />}
      {c.ask && <Fold title="Or have your coding agent set it up"><Copy text={c.ask} /></Fold>}
      {chats && <ChatsSheet onClose={() => { setChats(false); reload(); }} />}
    </>
  );
}

function App({ c }: { c: Client }) {
  const [open, setOpen] = useState(false);
  const said = c.last_used_at ? `Connected, last used ${shortDay(c.last_used_at)}` : c.connected ? 'Connected' : c.installed ? 'On this computer, not connected' : c.note ?? 'Not found on this computer';
  return (
    <li>
      <div className="row"><div className="row-main"><div className="row-title">{c.name}</div><div className="row-meta num">{said}</div></div>
        <Button look={c.connected ? 'ghost' : 'quiet'} aria-expanded={open} onClick={() => setOpen(!open)}>{c.connected ? 'Steps' : 'Connect'}</Button></div>
      {open && (
        <ol className="steps">
          {c.steps.map((s, i) => <li key={i}><p>{s.text}</p>{s.command && <Copy text={s.command} />}{s.file && <a className="btn quiet" href={s.file} download>Get the file</a>}</li>)}
          {c.note && said !== c.note && <li className="muted small">{c.note}</li>}
        </ol>
      )}
    </li>
  );
}
