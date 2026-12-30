import '@kit/tokens.css';
import '@kit/chatkit.css';
import './card.css';
import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Figure } from '@kit/figures/Figure';
import { Inline, Markdown } from '@kit/markdown/Markdown';
import type { Checked, Given, Passage, Question } from '../src/api/types';
import { call, connect, inform, say, type Context } from './host';

type Shown =
  | { kind: 'none' }
  | { kind: 'figure'; title?: string; figure: any }
  | { kind: 'question'; set_id?: string; title?: string; scope?: string; cards: { pos: number; question: Question }[] };
type Done = Checked & { given: Given };

const words = (v: unknown): string => v == null ? '' : Array.isArray(v) ? v.join(', ') : typeof v === 'object' ? 'value' in v ? String(v.value) : Object.entries(v).map(([k, x]) => `${k}: ${x}`).join(', ') : String(v);
const plain = (t: string, focus?: string | null) => t.replace(/\[([^\]]*)\]\{#(\w+)\}/g, (_, w, m) => m === focus ? `**${w}**` : w);

function App() {
  const [shown, setShown] = useState<Shown | null>(null);
  const [bad, setBad] = useState('');
  useEffect(() => {
    const context = (c: Context) => {
      if (c.theme) document.documentElement.dataset.theme = c.theme;
      for (const [k, v] of Object.entries(c.styles?.variables ?? {})) if (/^--(font-sans|font-mono)$/.test(k) && v) document.documentElement.style.setProperty(k, v);
    };
    void connect({ context, result: (r) => r.isError || !r.structuredContent?.kind ? setBad(r.content?.[0]?.text ?? 'Nothing to show.') : setShown(r.structuredContent) });
  }, []);
  if (bad) return <p className="quiet" role="status">{bad}</p>;
  if (!shown) return <p className="quiet" role="status">Loading</p>;
  if (shown.kind === 'none') return <p className="quiet">No new questions left here.</p>;
  return shown.kind === 'figure' ? <Figure spec={shown.figure} {...(shown.title ? { title: shown.title } : {})} /> : <Questions key={shown.set_id ?? shown.cards[0]?.question.id} first={shown} />;
}

function Questions({ first }: { first: Extract<Shown, { kind: 'question' }> }) {
  const [set, setSet] = useState(first);
  const [at, setAt] = useState(0);
  const [done, setDone] = useState<Record<string, Done>>({});
  const [busy, setBusy] = useState(false);
  const [bad, setBad] = useState('');
  const top = useRef<HTMLDivElement>(null);
  const card = set.cards[at];
  if (!card) return <p className="quiet">No new questions left here.</p>;
  const q = card.question, d = done[q.id], all = Object.values(done), last = at === set.cards.length - 1;
  const next = async () => {
    setBad('');
    if (!last) setAt(at + 1);
    else {
      setBusy(true);
      try {
        const more: Shown = await call('show', { topic: set.scope ?? `${q.type}${q.subtype ? `.${q.subtype}` : ''}` });
        if (more?.kind !== 'question' || !more.cards.length) throw new Error('No new ones left in this topic.');
        setSet(more); setAt(0);
      } catch (e) { setBad((e as Error).message); }
      setBusy(false);
    }
    top.current?.focus();
  };
  return (
    <div ref={top} tabIndex={-1} className="card">
      <div className="top"><span>{q.topic_name}{set.cards.length > 1 ? `, ${at + 1} of ${set.cards.length}` : ''}</span>{all.length > 0 && <span className="num">{all.filter((x) => x.correct).length} right of {all.length}</span>}</div>
      <One key={q.id} q={q} done={d} onDone={(x) => setDone({ ...done, [q.id]: x })} set={set.set_id} pos={card.pos} />
      {d && <div className="foot"><button className="main" disabled={busy} onClick={next}>{last ? 'Another like this' : 'Next'}</button>
        <button disabled={busy} onClick={() => void say(d.correct ? 'Is there a faster way to do that one?' : 'Talk me through where I went wrong.').catch(() => setBad('Type your question in the chat.'))}>{d.correct ? 'Faster way?' : 'Talk me through it'}</button></div>}
      {bad && <p className="quiet" role="alert">{bad}</p>}
    </div>
  );
}

function One({ q, done, onDone, set, pos }: { q: Question; done?: Done; onDone: (d: Done) => void; set?: string; pos: number }) {
  const r = q.response;
  const [given, setGiven] = useState<Given | null>(r.kind === 'many' ? [] : r.kind === 'blanks' || r.kind === 'grid' ? {} : null);
  const [busy, setBusy] = useState(false);
  const [bad, setBad] = useState('');
  const since = useRef(Date.now()), once = useRef(crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`);
  const g = done?.given ?? given, key = done?.reveal?.key as any, ex = done?.reveal?.explanation;
  const slots = 'slots' in r ? r.slots : [];
  const ready = r.kind === 'many' ? (r.pick ? (g as string[]).length === r.pick : (g as string[]).length > 0) : slots.length ? slots.every((s) => (g as Record<string, string>)[s.id]) : Boolean(g);
  const check = async () => {
    setBusy(true); setBad('');
    try {
      const x: Checked = await call('submit_answer', { given, seconds: Math.round((Date.now() - since.current) / 1000), set_id: set, pos, request: once.current });
      onDone({ ...x, given: given! });
      void inform(`The student answered ${q.id} (${q.topic_name}) on the card: ${words(given)}, ${x.correct ? 'right' : `wrong. The key is ${words(x.reveal?.key)}`}. It is saved. They can see the explanation.`);
    } catch (e) { setBad((e as Error).message); }
    setBusy(false);
  };
  const pick = (id: string) => setGiven(r.kind === 'many' ? (given as string[]).includes(id) ? (given as string[]).filter((x) => x !== id) : [...(given as string[]), id].sort() : id);
  const mark = (on: boolean, isKey: boolean) => done ? (isKey ? ' right' : on ? ' wrong' : '') : on ? ' on' : '';
  const answer = slots.length ? slots.map((s) => (s.choices ?? q.choices).find((c) => c.id === key?.[s.id])?.text).join(', ') : words(key);
  const isKey = (id: string) => Array.isArray(key) ? key.includes(id) : key === id;
  return (
    <>
      {q.passage && <PassageView p={q.passage} focus={q.focus} />}
      {q.directions && <p className="quiet">{q.directions}</p>}
      <div className="stem"><Markdown text={q.stem.replace(/\{\{(\w+)\}\}/g, (_, s) => `**(${s}) \\_\\_\\_\\_\\_**`)} /></div>
      {q.figure && <Figure spec={q.figure as any} />}
      {(r.kind === 'one' || r.kind === 'many') && (
        <div className="choices" role={r.kind === 'one' ? 'radiogroup' : 'group'} aria-label="Choices">
          {q.choices.map((c) => { const on = r.kind === 'many' ? (g as string[]).includes(c.id) : g === c.id; return (
            <button key={c.id} role={r.kind === 'one' ? 'radio' : 'checkbox'} aria-checked={on} disabled={Boolean(done) || busy} className={`choice${mark(on, isKey(c.id))}`} onClick={() => pick(c.id)}>
              <b>{c.id}</b><span><Inline text={c.text} />{done && (isKey(c.id) || on) && ex?.per_choice?.[c.id] && <small><Inline text={ex.per_choice[c.id]!} /></small>}</span>
            </button>); })}
          {r.kind === 'many' && !done && <p className="quiet">{r.pick ? `Pick ${r.pick}.` : 'Pick all that apply.'}</p>}
        </div>)}
      {r.kind === 'number' && <label className="number">{r.before}<input inputMode="text" autoComplete="off" aria-label="Your answer" placeholder={r.form === 'fraction' ? '3/4' : ''} disabled={Boolean(done)} value={(g as string) ?? ''} onChange={(e) => setGiven(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && ready && !done && !busy) void check(); }} />{r.after}</label>}
      {slots.map((s) => (
        <fieldset key={s.id} className="slot"><legend>{s.label ? <Inline text={s.label} /> : `Blank ${s.id}`}</legend>
          {(s.choices ?? q.choices).map((c) => { const on = (g as Record<string, string>)[s.id] === c.id; return (
            <button key={c.id} aria-pressed={on} disabled={Boolean(done) || busy} className={`choice${mark(on, key?.[s.id] === c.id)}`} onClick={() => setGiven({ ...(given as Record<string, string>), [s.id]: c.id })}><span><Inline text={c.text} /></span></button>); })}
        </fieldset>))}
      {r.kind === 'text' && <textarea aria-label="Your answer" rows={6} disabled={Boolean(done)} value={(g as string) ?? ''} onChange={(e) => setGiven(e.target.value)} />}
      {!done && <div className="foot"><button className="main" disabled={!ready || busy} onClick={check}>Check</button></div>}
      {bad && <p className="quiet" role="alert">{bad}</p>}
      {done && (
        <div className="after" role="status">
          <p className={done.correct ? 'verdict right' : 'verdict wrong'}><Inline text={done.correct == null ? 'Saved' : done.correct ? 'Right' : `Not this one${key != null ? `. It is ${answer}` : ''}`} /></p>
          {ex?.key_step && <p><b>Key step</b> <Inline text={ex.key_step} /></p>}
          {!done.correct && ex?.trap && <p><b>The trap</b> <Inline text={ex.trap} /></p>}
          {ex?.full && <details><summary>Full explanation</summary><Markdown text={ex.full} />{done.reveal?.key_origin?.detail && <p className="quiet">{done.reveal.key_origin.detail}</p>}</details>}
        </div>)}
    </>
  );
}

function PassageView({ p, focus }: { p: Passage; focus?: string | null }) {
  return (
    <details className="passage" open><summary>{p.title || 'Passage'}</summary>
      {p.body && <Markdown text={plain(p.body, focus)} />}
      {p.figure && <Figure spec={p.figure as any} />}
      {p.parts.map((x) => <section key={x.id}><h2>{x.label}</h2>{x.body && <Markdown text={plain(x.body, focus)} />}{x.figure && <Figure spec={x.figure as any} />}</section>)}
    </details>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
