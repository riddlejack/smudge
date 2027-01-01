/* No AI on this computer yet. Practice goes on without one; the free way in comes first, and what needs no AI still works here. */
import { useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { Inline, type Chat } from '../chatkit';
import { StartNote, useStart } from '../pages/practice/start';
import { page } from '../here';
import { message, met, wait } from './link';
import { KEYS, saveKey, signIn } from './page';
import { useApp } from '../shell/app-state';
import { Button, Fold, LinkButton, Problem, useAct } from '../ui';

export function Setup({ chat }: { chat: Chat }) { return page ? <PageSetup chat={chat} /> : <HomeSetup chat={chat} />; }

function HomeSetup({ chat }: { chat: Chat }) {
  const { screen } = useApp();
  const [key, setKey] = useState('');
  const { run, busy, error } = useAct();
  const start = useStart(), q = screen.question_id;
  const own = chat.providers.filter((p) => !['gemini', 'anthropic', 'openai'].includes(p.id));
  return (
    <div className="setup">
      <h2>Add a tutor</h2>
      <p>Practice works without one. A Gemini key is free to start and needs no card.</p>
      <div><LinkButton to="https://aistudio.google.com/apikey">Get a free key</LinkButton></div>
      <form className="actions" onSubmit={(e) => { e.preventDefault(); if (key.trim()) void run(async () => { await api.providerKey('gemini', key.trim()); setKey(''); await chat.refresh(); dispatchEvent(new Event('tutor:providers')); }); }}>
        <input className="input" type="password" autoComplete="off" spellCheck={false} placeholder="Paste it here" aria-label="Gemini API key" value={key} onChange={(e) => setKey(e.target.value)} />
        <Button type="submit" look="primary" disabled={busy || !key.trim()}>Save</Button>
      </form>
      {error !== undefined && <Problem error={error} />}
      <p className="muted small">It stays on this computer. Google may use free chats to improve its products.</p>
      <Fold title="Use a plan you already pay for"><dl>{own.map((p) => <div key={p.id}><dt>{p.name}</dt><dd><Inline text={p.fix ?? (p.installed ? 'Not signed in.' : 'Not on this computer.')} /></dd></div>)}</dl><p className="small"><LinkButton to="/settings" look="ghost">Other API keys</LinkButton></p></Fold>
      {q && <div className="setup-q"><Button disabled={start.busy} onClick={() => start.like(q)}>One like this question</Button><StartNote s={start} /></div>}
    </div>
  );
}

const narrow = () => matchMedia('(pointer: coarse)').matches && innerWidth < 900;
/** On the web: the plan they already have first, through their own agent. A key or a free sign-in for everyone else. */
function PageSetup({ chat }: { chat: Chat }) {
  const phone = narrow();
  const near = chat.providers.filter((p) => ['claude', 'codex', 'agy'].includes(p.id));      // it is running, but nothing is signed in
  return (
    <div className="setup">
      <h2>Use the AI you already pay for</h2>
      {phone ? <p>Your Claude or ChatGPT plan can be the tutor when you open this page on your computer. On a phone, use one of these.</p>
        : near.length ? <><p>Your computer is connected. Now sign in to one of these there.</p><dl>{near.map((p) => <div key={p.id}><dt>{p.name}</dt><dd><Inline text={p.fix ?? 'Not signed in.'} /></dd></div>)}</dl>
            <div><Button onClick={() => void chat.refresh()}>I signed in</Button></div></>
        : <Computer onDone={chat.refresh} />}
      <Others chat={chat} open={phone} />
      {!phone && <p className="muted small">What you ask goes from your computer to Claude or ChatGPT, not to us. To keep chats out of AI training, turn that off in your account there.</p>}
    </div>
  );
}

/** One message for their agent, then this page waits for their computer to answer. */
export function Computer({ onDone }: { onDone: () => unknown }) {
  const [waiting, setWaiting] = useState(false), [late, setLate] = useState(false);
  const quit = useRef<AbortController>(null);
  useEffect(() => () => quit.current?.abort(), []);
  const go = () => {
    void navigator.clipboard.writeText(message());
    quit.current?.abort();
    const mine = quit.current = new AbortController();
    setWaiting(true);
    setTimeout(() => { if (!mine.signal.aborted) setLate(true); }, 90_000);
    void wait(mine.signal).then(async (ok) => { if (ok) { mine.abort(); await onDone(); setWaiting(false); } });
  };
  return (
    <>
      <p>{met() ? 'The tutor on this computer is not connected. It stops when the computer restarts. Give Claude Code or Codex this message to start it again.' : 'Your Claude or ChatGPT plan can be the tutor. Give this message to Claude Code or Codex on this computer, and it sets everything up.'}</p>
      <div><Button look="primary" onClick={go}>{waiting ? 'Copy it again' : 'Copy the message'}</Button></div>
      {waiting && <p role="status">Copied. Paste it there and come back: the tutor opens here by itself. If your browser asks to reach apps on this computer, allow it.</p>}
      {waiting && late && <p className="muted small">Not connected yet. If you use Safari, try Chrome, Edge or Firefox there.</p>}
      <Fold title="See the message"><pre className="setup-msg">{message()}</pre></Fold>
    </>
  );
}

function Others({ chat, open }: { chat: Chat; open: boolean }) {
  const [of, setOf] = useState(KEYS[0]!.id), [key, setKey] = useState('');
  const { run, busy, error } = useAct();
  const k = KEYS.find((x) => x.id === of)!;
  const inside = (<>
    <p>Free, no card: sign in to OpenRouter, a service that runs many AIs. About 50 messages a day.</p>
    <div><Button disabled={busy} onClick={() => run(signIn)}>Sign in with OpenRouter</Button></div>
    <p>Or paste a key. It stays in this browser.</p>
    <form className="actions" onSubmit={(e) => { e.preventDefault(); if (key.trim()) void run(async () => { await saveKey(of, key.trim()); setKey(''); await chat.refresh(); }); }}>
      <select className="input" aria-label="Which AI" value={of} onChange={(e) => setOf(e.target.value)}>{KEYS.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
      <input className="input" type="password" autoComplete="off" spellCheck={false} placeholder="Paste it here" aria-label={`${k.name} key`} value={key} onChange={(e) => setKey(e.target.value)} />
      <Button type="submit" disabled={busy || !key.trim()}>Save</Button>
    </form>
    <p className="muted small">{k.cost} <a href={k.get} target="_blank" rel="noreferrer">Get a key</a></p>
    {error !== undefined && <Problem error={error} />}
  </>);
  return open ? <div className="setup-others">{inside}</div> : <Fold title="No plan? Other ways">{inside}</Fold>;
}
