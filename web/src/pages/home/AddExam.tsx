/* Add an exam from its outline: bring it, look it over, then let your own AI write a first set. Works without an AI too. */
import './exams.css';
import { useEffect, useRef, useState } from 'react';
import { api, finish, once } from '../../api/client';
import type { ExamRow, OwnOutline, OutlineRead, Written } from '../../api/types';
import { Icon } from '../../shell/icons';
import { Button, Field, Problem, Segmented, useAct, useLoad } from '../../ui';
import { chatApi } from '../../chat/api';
import { count } from '../../ui/format';

type How = 'url' | 'file' | 'text';
const HOWS = [{ id: 'url', name: 'Link' }, { id: 'file', name: 'File' }, { id: 'text', name: 'Paste' }] as const;

/** Is an AI signed in? Undefined while it looks. */
function useAi(): boolean | undefined {
  const p = useLoad(() => chatApi.providers());
  return p.error !== undefined ? false : p.data?.some((x) => x.installed && x.signed_in);
}

export function AddExam({ name: first = '', onDone }: { name?: string; onDone: (e: ExamRow) => void }) {
  const ai = useAi();
  const [name, setName] = useState(first), [how, setHow] = useState<How>('url');
  const [url, setUrl] = useState(''), [text, setText] = useState(''), [file, setFile] = useState<File>();
  const [read, setRead] = useState<OutlineRead>(), [draft, setDraft] = useState<OwnOutline>(), [by, setBy] = useState<string>(), [notes, setNotes] = useState<string[]>([]);
  const [says, setSays] = useState('');
  const { run, busy, error } = useAct();
  // Looking it over is a step of its own: the browser's Back returns to the form with everything still in it.
  const looking = !!draft;
  useEffect(() => {
    if (!looking) return;
    history.pushState(history.state, '');
    const back = () => setDraft(undefined);
    addEventListener('popstate', back);
    return () => removeEventListener('popstate', back);
  }, [looking]);
  const ready = name.trim() && (how === 'url' ? url.trim() : how === 'file' ? file : text.trim());

  const bring = (use: boolean) => run(async () => {
    setSays('Reading the outline');
    try {
      const r = how === 'file' ? await api.outlineFile(file!) : await api.outline(how === 'url' ? { url: url.trim() } : { text });
      setRead(r);
      if (use) {
        const { job } = await api.mapOutline(r.id, name.trim());
        const m = await finish<{ outline: OwnOutline; notes: string[]; made_by: string }>(job, (j) => j.note && setSays(j.note));
        setDraft(m.outline); setNotes(m.notes); setBy(m.made_by);
      } else { setDraft({ ...r.outline, name: name.trim() }); setNotes([]); setBy(undefined); }
    } finally { setSays(''); }
  });

  if (draft && read) return <Look draft={draft} notes={notes} by={by} text={read.start} onBack={() => history.back()} onSave={async (o) => onDone(await api.saveOutline(read.id, { outline: o, by_ai: !!by }))} />;
  return (
    <form className="ae" onSubmit={(e) => { e.preventDefault(); if (ready && ai !== undefined) void bring(!!ai); }}>
      <Field label="Exam"><input className="input" value={name} maxLength={60} placeholder="CompTIA Security+" onChange={(e) => setName(e.target.value)} /></Field>
      <div className="field"><span>Its official outline</span><Segmented label="How to bring the outline" value={how} options={[...HOWS]} onChange={setHow} /></div>
      {how === 'url' && <Field label="Address" hint={<>The page or PDF where the people who run the exam list what it covers.{name.trim() && <> <a href={`https://www.google.com/search?q=${encodeURIComponent(`${name.trim()} exam official content outline`)}`} target="_blank" rel="noreferrer">Look for it on the web</a></>}</>}><input className="input" type="url" value={url} placeholder="https://" onChange={(e) => setUrl(e.target.value)} /></Field>}
      {how === 'file' && <Field label="PDF, web page or text file"><input className="input" type="file" accept=".pdf,.html,.htm,.txt,.md,application/pdf,text/*" onChange={(e) => setFile(e.target.files?.[0])} /></Field>}
      {how === 'text' && <Field label="Outline" hint="One area on each line, with its percent if it has one. Topics on the lines under it."><textarea className="input" rows={9} value={text} placeholder={'Security Operations 28%\n  Hardening\n  Monitoring\nGeneral Concepts 12%'} onChange={(e) => setText(e.target.value)} /></Field>}
      {error !== undefined && <Problem error={error} />}
      <div className="actions">
        <Button type="submit" look="primary" disabled={!ready || busy || ai === undefined}>{busy ? says || 'Reading' : ai ? 'Read it with my AI' : 'Read it'}</Button>
        {ai && !busy && <Button look="ghost" disabled={!ready} onClick={() => bring(false)}>Without AI</Button>}
      </div>
      <p className="muted small">{ai ? 'The outline goes to your own AI account. The exam stays on this computer.' : ai === false ? 'No AI account is ready, so you can fix the outline by hand. That is enough to log your work and see your weak areas.' : ''}</p>
    </form>
  );
}

type Row = { key: string; name: string; percent: string; topics: string };
/** The outline as rows they can correct. Nothing is saved until they say so. */
function Look({ draft, notes, by, text, onBack, onSave }: { draft: OwnOutline; notes: string[]; by?: string; text: string; onBack: () => void; onSave: (o: OwnOutline) => Promise<void> }) {
  const [name, setName] = useState(draft.name), [minutes, setMinutes] = useState(String(draft.minutes ?? '')), [questions, setQuestions] = useState(String(draft.questions ?? '')), [pass, setPass] = useState(draft.pass ?? '');
  const [rows, setRows] = useState<Row[]>(() => draft.areas.map((a) => ({ key: once(), name: a.name, percent: String(a.percent ?? ''), topics: a.topics.join('\n') })));
  const { run, busy, error } = useAct();
  const edit = (k: string, b: Partial<Row>) => setRows((r) => r.map((x) => (x.key === k ? { ...x, ...b } : x)));
  const sum = rows.reduce((n, r) => n + (Number(r.percent) || 0), 0), some = rows.some((r) => r.percent);
  const out = (): OwnOutline => ({ name, minutes: minutes ? Number(minutes) : null, questions: questions ? Number(questions) : null, pass: pass || null,
    areas: rows.filter((r) => r.name.trim()).map((r) => ({ name: r.name.trim(), percent: r.percent ? Number(r.percent) : null, topics: r.topics.split('\n').map((t) => t.trim()).filter(Boolean) })) });
  return (
    <form className="ae" onSubmit={(e) => { e.preventDefault(); void run(() => onSave(out())); }}>
      <p ref={(e) => { if (e && !e.dataset.said) { e.dataset.said = '1'; e.focus(); } }} tabIndex={-1}>{by ? `${by} read this from your outline. Check it against the original before you save.` : 'This is our best reading of the lines. Fix what is wrong.'}</p>
      {notes.length > 0 && <ul className="note ae-notes">{notes.map((n) => <li key={n}>{n}</li>)}</ul>}
      <div className="form-row">
        <Field label="Name"><input className="input" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Minutes"><input className="input" inputMode="numeric" value={minutes} placeholder="Not given" onChange={(e) => setMinutes(e.target.value)} /></Field>
        <Field label="Questions"><input className="input" inputMode="numeric" value={questions} placeholder="Not given" onChange={(e) => setQuestions(e.target.value)} /></Field>
        <Field label="To pass"><input className="input" value={pass} placeholder="Not given" onChange={(e) => setPass(e.target.value)} /></Field>
      </div>
      <ul className="ae-areas">
        {rows.map((r, i) => (
          <li key={r.key}>
            <div className="ae-area">
              <input className="input" aria-label={`Area ${i + 1}`} value={r.name} maxLength={120} onChange={(e) => edit(r.key, { name: e.target.value })} />
              <span className="ae-share"><input className="input num" aria-label={`Share of area ${i + 1}, percent`} inputMode="decimal" value={r.percent} onChange={(e) => edit(r.key, { percent: e.target.value })} />%</span>
              <button type="button" className="sheet-x" aria-label={`Remove area ${i + 1}`} onClick={() => setRows((x) => x.filter((y) => y.key !== r.key))}><Icon name="close" /></button>
            </div>
            <details><summary className="muted small">{r.topics.trim() ? count(r.topics.trim().split('\n').length, 'topic') : 'Add topics'}</summary>
              <textarea className="input" aria-label={`Topics in area ${i + 1}, one on each line`} rows={Math.min(10, r.topics.split('\n').length + 1)} value={r.topics} onChange={(e) => edit(r.key, { topics: e.target.value })} /></details>
          </li>
        ))}
      </ul>
      <div className="ae-sum"><Button onClick={() => setRows((r) => [...r, { key: once(), name: '', percent: '', topics: '' }])}>Add an area</Button>{some && <span className="num muted small">{Math.round(sum * 10) / 10}% in all</span>}</div>
      <details className="ae-src"><summary className="muted small">The start of what you brought</summary><pre>{text}</pre></details>
      {error !== undefined && <Problem error={error} />}
      <div className="actions"><Button type="submit" look="primary" disabled={busy}>Save this exam</Button><Button look="ghost" onClick={onBack}>Back</Button></div>
    </form>
  );
}

/** Their AI writes cards and questions; another one solves each blind before it is kept. */
export function WriteFirst({ exam, onDone, onSkip }: { exam: { id: string; name: string }; onDone: () => void; onSkip?: () => void }) {
  const ai = useAi();
  const [notes, setNotes] = useState(''), [n, setN] = useState('40');
  const [at, setAt] = useState<{ done: number; total: number | null; note: string | null }>(), [got, setGot] = useState<Written>();
  const { run, busy, error } = useAct();
  const request = useRef(once());
  const go = () => run(async () => {
    try {
      const { job } = await api.writeExam(exam.id, { n: Number(n), notes, request: request.current });
      setGot(await finish<Written>(job, (j) => setAt({ done: j.done, total: j.total, note: j.note })));
    } finally { setAt(undefined); request.current = once(); }
  });
  if (got) {
    const off = got.made - got.kept;
    return (
      <div className="ae">
        <h3>{count(got.kept, 'question')} and {count(got.cards, 'card')} ready</h3>
        <p>{off ? `${off} of ${got.made} were thrown away because the check did not agree with the answer.` : `All ${got.made} passed the check.`} Written by {got.written_by}, checked by {got.fresh_eyes ? got.checked_by : 'the same AI in a separate chat'}. No person has checked them, so look up anything that surprises you.</p>
        {got.stopped && <p className="note">{got.stopped}</p>}
        <ul className="ae-got">{got.areas.map((a) => <li key={a.id}><span>{a.name}</span><span className="num muted">{a.kept} kept of {a.made}</span></li>)}</ul>
        <div className="actions"><Button look="primary" onClick={onDone}>Done</Button><Button onClick={() => setGot(undefined)}>Write more</Button></div>
      </div>
    );
  }
  if (ai === false) return <div className="ae"><p>{exam.name} is saved. With no AI account ready, log your work by hand from Sources. To have questions written later, sign in to one under Tutor in Settings.</p><div className="actions"><Button look="primary" onClick={onDone}>Done</Button></div></div>;
  return (
    <form className="ae" onSubmit={(e) => { e.preventDefault(); void go(); }}>
      <p>Your AI writes them. A second AI, or a separate chat if you have only one, solves each without seeing the answer, and any it disputes are thrown away.</p>
      <div className="field"><span>How many</span><Segmented label="How many questions" value={n} options={['20', '40', '80'].map((x) => ({ id: x, name: x }))} onChange={setN} /></div>
      <Field label="Your notes, if you have some" hint="They stay on this computer, apart from what goes to your AI."><textarea className="input" rows={6} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
      <Field label="Or a text file of them"><input className="input" type="file" accept=".txt,.md,text/*" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setNotes(await f.text()); }} /></Field>
      {error !== undefined && <Problem error={error} />}
      {busy && <p role="status" className="num">{at?.note ?? 'Starting'}{at?.total ? `: ${at.done} of ${count(at.total, 'area')}` : ''}. It takes a few minutes.</p>}
      <div className="actions"><Button type="submit" look="primary" disabled={busy || ai === undefined}>{busy ? 'Writing' : 'Write my first set'}</Button>{onSkip && !busy && <Button look="ghost" onClick={onSkip}>Not now</Button>}</div>
    </form>
  );
}
