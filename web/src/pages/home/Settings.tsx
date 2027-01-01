/* Every change saves itself. Nothing here needs an account. */
import { page } from '../../here';
import { leave, webApi } from '../../chat/link';
import { dropKey, WAYS } from '../../chat/page';
import { Computer } from '../../chat/Setup';
import { Kept } from './Kept';
import './home.css';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useLocation } from 'wouter';
import { api } from '../../api/client';
import type { Note, Settings as SettingsData, State } from '../../api/types';
import brand from '../../brand';
import { chatApi, type Provider } from '../../chat/api';
import { Inline } from '../../chatkit';
import { useApp, useScreen } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Button, LinkButton, Page, Problem, Segmented, Sheet, useAct, useLoad } from '../../ui';
import { WriteFirst } from './AddExam';
import { doTo } from '../../shell/Mine';
import { SwitchExam } from './SwitchExam';
import { shortDay } from '../../ui/format';
import { canWrite } from './facts';

type Patch = Parameters<typeof api.settings>[0];
const THEMES = [{ id: 'system', name: 'Match system' }, { id: 'light', name: 'Light' }, { id: 'dark', name: 'Dark' }] as const;
const TIMES = [{ id: '1', name: 'Standard' }, { id: '1.25', name: '1.25x' }, { id: '1.5', name: '1.5x' }, { id: '2', name: '2x' }] as const;

export function Settings() {
  const { state, setState } = useApp();
  const [, go] = useLocation();
  useScreen({ line: 'Settings', label: 'Settings' });
  const { error, save, said } = useSave(setState);
  const { run, busy, error: other } = useAct();
  const [picking, setPicking] = useState(false), [writing, setWriting] = useState(() => new URLSearchParams(location.search).has('write'));
  const p = state.profile!;
  const s = state.settings;
  return (
    <Page title="Settings">
      <p className="saved" role="status">{said}</p>
      {(error ?? other) !== undefined && <Problem error={error ?? other} />}

      <Group title="Your exam">
        <Line label="Exam" hint={page && state.exams.length === 1 ? undefined : 'Each exam keeps its own record.'} group>{page && state.exams.length === 1 ? <span>{state.exam?.name}</span> : <Button onClick={() => setPicking(true)}>{state.exam?.name ?? p.exam}<Icon name="down" /></Button>}</Line>
        {state.exam && <Line label={`About the ${state.exam.name}`} hint="What it is, how it is scored, and what is here." group><LinkButton to="/about">Open</LinkButton></Line>}
        {!page && state.exam && canWrite(state.exam) && <Line label="Questions for this exam" hint="Written by your AI, then checked by a second one." group><Button onClick={() => setWriting(true)}>Write some</Button></Line>}
        {state.exams.filter((e) => e.own && e.id !== p.exam).map((e) => <Line key={e.id} label={e.name} hint="You added this one. Removing it keeps your answers." group><Button disabled={busy} onClick={() => run(async () => { await api.dropExam(e.id); setState(await api.state()); })}>Remove</Button></Line>)}
        <Line label="Test date"><Typed type="date" value={p.test_date ?? ''} min={state.today} onSave={(v) => save({ test_date: v || null })} /></Line>
        {(state.exam?.scale?.kind ?? 'points') === 'points' && <Line label="Target score"><Typed value={p.goal ?? ''} inputMode="numeric" onSave={(v) => save({ goal: v || null })} /></Line>}
        <Line label="Hours a week"><Typed type="number" min="1" max="80" value={String(p.hours)} onSave={(v) => { if (Number(v) > 0) save({ hours: Number(v) }); }} /></Line>
        <Line label="Time on timed sections" group><Segmented label="Time on timed sections" value={String(s.time_factor) as '1'} options={[...TIMES]} onChange={(v) => save({ time_factor: Number(v) as SettingsData['time_factor'] })} /></Line>
        <Line label="Your answer before the choices" hint="On wordy questions, when you are not timed." group><Segmented label="Your answer before the choices" value={s.predict ?? ('' as 'on')} options={[{ id: 'on', name: 'Ask me' }, { id: 'off', name: 'Skip' }]} onChange={(predict) => save({ predict })} /></Line>
      </Group>

      <Group title="Look">
        <Line label="Theme" group><Segmented label="Theme" value={s.theme} options={[...THEMES]} onChange={(theme) => save({ theme })} /></Line>
      </Group>

      {page ? <WebTutor /> : <Tutor />}
      {!page && <Changes />}

      <Group title="Your records">
        {page ? <Kept /> : <>
        <Line label="Where they are" group><code className="path">{s.data_dir}</code></Line>
        <Line label="A copy of everything" group><a className="btn quiet" href="/api/export" download>Download</a></Line>
        </>}
        {!state.sample && <Line label="A made-up student" hint="Yours stays as it is." group><Button disabled={busy} onClick={() => run(async () => { const n = await api.sample(true); go('/'); setState(n); })}>Look around</Button></Line>}
      </Group>
      {picking && <SwitchExam onClose={() => setPicking(false)} />}
      {writing && state.exam && <Sheet title={`Questions for ${state.exam.name}`} onClose={() => { setWriting(false); void api.state().then(setState, () => {}); }}><WriteFirst exam={state.exam} onDone={() => { setWriting(false); void api.state().then(setState, () => {}); }} /></Sheet>}
      <p className="muted small num">{brand.name} {state.version}. Free and open source. <a href={brand.repo} target="_blank" rel="noreferrer">Code</a></p>
    </Page>
  );
}

/** What the tutor changed for them, newest first. An undone one can come back. */
function Changes() {
  const m = useLoad(api.mine);
  const { run, busy, error } = useAct();
  const all = m.data?.changes ?? [];
  return (
    <Group title="Your changes">
      {error !== undefined && <Problem error={error} />}
      {!all.length && <Line label="None yet" hint="Ask the tutor to change this app: move something, hide it, or add a page of your own numbers. You try it before you keep it." group>{null}</Line>}
      {all.map((c) => <Line key={c.id} label={c.say} hint={c.state === 'undone' ? 'Off' : c.state === 'trying' ? 'Trying it' : 'On'} group><Button disabled={busy} onClick={() => run(() => doTo(c, c.state === 'undone' ? 'try' : 'undo'))}>{c.state === 'undone' ? 'Try again' : 'Undo'}</Button></Line>)}
      {all.some((c) => c.state !== 'undone') && <Line label="Something looks wrong?" hint="Opens the app once without your changes." group><a className="btn quiet" href="/?plain">Open without them</a></Line>}
    </Group>
  );
}

/** Saves run one after another, so two quick changes cannot land in the wrong order. */
function useSave(setState: (s: State) => void) {
  const [error, setError] = useState<unknown>();
  const [said, setSaid] = useState('');
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const clear = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(clear.current), []);
  const save = (b: Patch) => {
    line.current = line.current.then(() => api.settings(b)).then((s) => {
      setState(s); setError(undefined); setSaid('Saved');
      clearTimeout(clear.current); clear.current = setTimeout(() => setSaid(''), 1600);
    }, setError);
  };
  return { error, save, said };
}

/** Which apps it can run on. The model is picked in the chat, where it is used, so it is not asked twice. */
function Tutor() {
  const providers = useLoad(() => chatApi.providers());
  const ready = (p: Provider) => p.installed && p.signed_in;
  const list = [...(providers.data ?? [])].sort((a, b) => Number(ready(b)) - Number(ready(a)) || KEYED.indexOf(a.id) - KEYED.indexOf(b.id));
  return (
    <Group title="Tutor">
      {providers.error !== undefined && <Problem error={providers.error} retry={providers.reload} />}
      {!providers.data && providers.error === undefined && <Line label="Looking for your AI apps" group>{null}</Line>}
      {list.map((p) => KEYED.includes(p.id) ? <Key key={p.id} p={p} on={ready(p)} onDone={() => { providers.reload(); dispatchEvent(new Event('tutor:providers')); }} /> : <Line key={p.id} label={p.name} group>{ready(p) ? <span className="ready"><Icon name="check" />Ready</span> : <span className="muted"><Inline text={p.fix ?? (p.installed ? 'Not signed in' : 'Not on this computer')} /></span>}</Line>)}
      <Learned />
    </Group>
  );
}

/** In the browser version: what the tutor runs on, and a way to stop using it. */
function WebTutor() {
  const got = useLoad(() => webApi.providers()), on = (got.data ?? []).filter((p) => p.signed_in);
  const keyed = on.filter((p) => WAYS.some((w) => w.id === p.id)), near = on.filter((p) => !keyed.includes(p));
  const again = () => { got.reload(); dispatchEvent(new Event('tutor:providers')); };
  return (
    <Group title="Tutor">
      {near.length > 0 && <Line label="Your computer" hint={`Uses ${near.map((p) => p.name).join(', ')}, as signed in there.`} group><Button onClick={() => { leave(); again(); }}>Disconnect</Button></Line>}
      {keyed.map((p) => <Line key={p.id} label={p.name} hint="The key is kept in this browser." group><Button onClick={() => { dropKey(p.id); again(); }}>Remove key</Button></Line>)}
      {got.data && !near.length && <div className="setup-others"><Computer onDone={again} /></div>}
    </Group>
  );
}

/** These take a key in place of a plan. */
const KEYED = ['gemini', 'anthropic', 'openai'];
const KEYS: Record<string, { cost: string; url: string }> = {
  gemini: { cost: 'Free to start, no card. Google may use free chats to improve its products.', url: 'https://aistudio.google.com/apikey' },
  anthropic: { cost: 'You pay for what you use.', url: 'https://platform.claude.com/settings/keys' },
  openai: { cost: 'You pay for what you use.', url: 'https://platform.openai.com/api-keys' },
};
function Key({ p, on, onDone }: { p: Provider; on: boolean; onDone: () => void }) {
  const [v, setV] = useState('');
  const { run, busy, error } = useAct();
  const send = (key: string | null) => run(async () => { await api.providerKey(p.id, key); setV(''); onDone(); });
  return (
    <>
      <Line label={p.name} hint={on ? undefined : <>{p.installed && p.fix ? <Inline text={p.fix} /> : KEYS[p.id]!.cost} <a href={KEYS[p.id]!.url} target="_blank" rel="noreferrer">Get a key</a></>} group>
        {on ? <span className="ready"><Icon name="check" />Ready <Button disabled={busy} onClick={() => send(null)}>Remove key</Button></span> : (
          <form className="actions" onSubmit={(e) => { e.preventDefault(); if (v.trim()) void send(v.trim()); }}>
            <input className="input" type="password" autoComplete="off" spellCheck={false} placeholder="API key" aria-label={`${p.name} key`} value={v} onChange={(e) => setV(e.target.value)} />
            <Button type="submit" disabled={busy || !v.trim()}>Save</Button>
          </form>
        )}
      </Line>
      {error !== undefined && <Problem error={error} />}
    </>
  );
}

/** What the tutor picked up. Every line can go. */
function Learned() {
  const notes = useLoad(() => api.notes({ kind: 'learned', limit: 100 }));
  const { run, error } = useAct();
  const list = notes.data?.notes ?? [];
  const drop = (n: Note) => run(async () => { await api.dropNote(n.id); notes.reload(); });
  return (
    <div className="learned">
      <h3>What it has noticed about you</h3>
      {notes.data && !list.length && <p className="muted">Nothing yet.</p>}
      {error !== undefined && <Problem error={error} />}
      <ul>{list.map((n) => <li key={n.id}><p>{n.text}<small className="num">{shortDay(n.created_at)}, {n.by}</small></p><button type="button" className="sheet-x" aria-label={`Forget: ${n.text}`} onClick={() => drop(n)}><Icon name="close" /></button></li>)}</ul>
    </div>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return <section className="group"><h2>{title}</h2><div>{children}</div></section>;
}
/** `group`: the control is not a single input, so a <label> would point nowhere. */
function Line({ label, hint, group, children }: { label: string; hint?: ReactNode; group?: boolean; children: ReactNode }) {
  const Tag = group ? 'div' : 'label';
  return <Tag className="line"><span>{label}{hint && <small>{hint}</small>}</span>{children}</Tag>;
}
/** Saves when they leave the box or press Enter, not on every key. */
function Typed({ value, onSave, ...p }: { value: string; onSave: (v: string) => void } & Omit<React.InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange'>) {
  const [v, setV] = useState(value);
  useEffect(() => setV(value), [value]);
  const done = () => { if (v.trim() !== value) onSave(v.trim()); };
  return <input className="input num" {...p} value={v} onChange={(e) => setV(e.target.value)} onBlur={done} onKeyDown={(e) => { if (e.key === 'Enter') done(); }} />;
}
