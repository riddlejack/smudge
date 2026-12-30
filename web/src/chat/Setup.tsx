/* No AI on this computer yet. Practice goes on without one; the free way in comes first, and what needs no AI still works here. */
import { useState } from 'react';
import { api } from '../api/client';
import { Inline, type Chat } from '../chatkit';
import { StartNote, useStart } from '../pages/practice/start';
import { useApp } from '../shell/app-state';
import { Button, Fold, LinkButton, Problem, useAct } from '../ui';

export function Setup({ chat }: { chat: Chat }) {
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
