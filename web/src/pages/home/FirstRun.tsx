/* From a stranger to someone with a plan: what this does and which exam, when it is, where they are. Then Today, or for a beginner, what the test is.
   No set starts by itself. Each step is a step in the browser's history too, so its Back goes back one question, not out of the app. */
import { page } from '../../here';
import './home.css';
import './first.css';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useLocation } from 'wouter';
import { api } from '../../api/client';
import type { ExamRow, Profile } from '../../api/types';
import brand from '../../brand';
import { useApp } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Button, Problem, useAct, useLoad } from '../../ui';
import { AddExam, WriteFirst } from './AddExam';
import { ExamPicker, ours, smallSet, titleOf, type View } from './ExamPicker';
import { until, whole } from './facts';

const STAGES: { id: Profile['stage']; name: string; then: string }[] = [
  { id: 'starting', name: 'Just starting', then: 'First, what the test is and how it is scored' },
  { id: 'own', name: 'Studying on my own', then: 'Straight to what to do today' },
  { id: 'site', name: 'Using a prep site or a course', then: 'Keep it, and bring your results here' },
  { id: 'again', name: 'Taking it again', then: 'Start from your last score' },
];
type At = { k: 'pick'; view: View } | { k: 'outline'; exam: string } | { k: 'add'; name: string } | { k: 'write'; exam: ExamRow } | { k: 'when'; exam: string } | { k: 'where'; exam: string };

/** The steps taken so far. The browser's Back and ours do the same thing. */
function useSteps(first: At): [At, number, (to: At) => void, () => void] {
  const [steps, setSteps] = useState([first]);
  const n = steps.length;
  useEffect(() => {
    history.replaceState({ step: 0 }, '');
    const back = (e: PopStateEvent) => setSteps((s) => s.slice(0, Math.max(1, Math.min(s.length, Number(e.state?.step ?? 0) + 1))));
    addEventListener('popstate', back);
    return () => removeEventListener('popstate', back);
  }, []);
  return [steps[n - 1]!, n - 1, (to) => { history.pushState({ step: n }, ''); setSteps((s) => [...s, to]); }, () => history.back()];
}

export function FirstRun() {
  const { state, setState } = useApp();
  const [, go] = useLocation();
  const [at, n, to, back] = useSteps({ k: 'pick', view: { k: 'tiles' } });
  const been = useRef(false);
  if (n) been.current = true;
  const [date, setDate] = useState('');
  const { run, busy, error } = useAct();
  const row = 'exam' in at ? state.exams.find((e) => e.id === (typeof at.exam === 'string' ? at.exam : at.exam.id)) : undefined;

  const pick = (id: string) => { const e = state.exams.find((x) => x.id === id)!; to(ours(e) || e.own ? { k: 'when', exam: id } : { k: 'outline', exam: id }); };
  const look = () => run(async () => { const s = await api.sample(true); go('/', { replace: true }); setState(s); });
  const done = (exam: string, stage: Profile['stage']) => run(async () => {
    const s = await api.onboard({ exam, stage, test_date: date || null, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone });
    go(stage === 'starting' ? '/about' : '/', { replace: true });
    setState(s);
  });
  const picker = (view: View) => <ExamPicker exams={state.exams} view={view} setView={(v) => to({ k: 'pick', view: v })} onPick={pick} onAdd={(name) => to({ k: 'add', name })} disabled={busy} />;

  if (at.k === 'pick' && at.view.k === 'tiles') return (
    <Frame n={0} wide back0={been.current}>
      <div className="first-pitch">
        <h1 id="first-h1" tabIndex={-1}>{brand.tagline}</h1>
        <p className="first-lede">Bring the practice you’ve done elsewhere, or start with the free questions here. It works out what’s costing you points and what to study next. Free, and your record stays {page ? 'in this browser' : 'on this computer'}.{page && ' Don’t use a private window, because it forgets everything when you close it.'}</p>
        {error !== undefined && <Problem error={error} />}
        {page && state.exams.length === 1 ? <div className="actions"><Button look="primary" disabled={busy} onClick={() => pick(state.exams[0]!.id)}>Start with the {state.exams[0]!.name}</Button></div> : <><h2>What are you studying for?</h2>
        {picker(at.view)}</>}
        <p className="first-look">Want to see it first? <Button look="ghost" disabled={busy} onClick={look}>Look around as a made-up student</Button></p>
      </div>
      <Fixed />
    </Frame>
  );
  if (at.k === 'pick') return <Frame n={n} back={back} {...titleOf(at.view, state.exams)}>{picker(at.view)}</Frame>;
  if (at.k === 'add') return (
    <Frame n={n} back={back} title={at.name ? `Add ${at.name}` : 'Add your own exam'} lede="From the outline its makers publish. You get a place to log your work and see your weak areas, and your own AI can write questions for it.">
      <AddExam name={at.name} onDone={(e) => { setState({ ...state, exams: [...state.exams.filter((x) => x.id !== e.id), e] }); to({ k: 'write', exam: e }); }} />
    </Frame>
  );
  if (at.k === 'write') { const next = () => to({ k: 'when', exam: at.exam.id }); return <Frame n={n} back={back} title={`A first set for ${at.exam.name}`}><WriteFirst exam={at.exam} onDone={next} onSkip={next} /></Frame>; }
  if (at.k === 'outline') return <Outline n={n} row={row!} back={back} onGo={() => to({ k: 'when', exam: at.exam })} onAnother={() => history.go(-n)} />;
  if (at.k === 'when') return (
    <Frame n={n} back={back} title={`When is your ${whole(row!.name)}?`} lede={row!.status === 'starter' ? smallSet(row!, row!.questions) ?? undefined : undefined}>
      <form className="when" onSubmit={(e) => { e.preventDefault(); if (date) to({ k: 'where', exam: at.exam }); }}>
        <input className="input" type="date" aria-label="Test date" min={state.today} value={date} onChange={(e) => setDate(e.target.value)} />
        <p className="when-far num" role="status">{date && date >= state.today ? until(state.today, date) : ''}</p>
        <div className="actions"><Button type="submit" look="primary" disabled={!date}>Continue</Button><Button look="ghost" onClick={() => { setDate(''); to({ k: 'where', exam: at.exam }); }}>No date yet</Button></div>
      </form>
    </Frame>
  );
  return (
    <Frame n={n} back={back} title="Where are you now?" error={error}>
      <ul className="picks">{STAGES.map((s) => (
        <li key={s.id}><button type="button" className="pick" disabled={busy} onClick={() => done(at.exam, s.id)}><strong>{s.name}</strong><span>{s.then}</span><Icon name="back" /></button></li>
      ))}</ul>
    </Frame>
  );
}

/** Before anyone settles on an exam we have no questions for: what works today, and what does not. */
function Outline({ n, row, back, onGo, onAnother }: { n: number; row: ExamRow; back: () => void; onGo: () => void; onAnother: () => void }) {
  const exam = useLoad(() => api.exam(row.id), row.id), links = exam.data?.links?.slice(0, 4) ?? [];
  return (
    <Frame n={n} back={back} title={`${whole(row.name)}: no questions here yet`} lede="We have the outline of what it covers, and nothing to practice. It can still be useful:">
      <ul className="can">
        <li><strong>See your weak areas</strong><span>Log what you do in any book, site or class. It is sorted by the exam's own topics.</span></li>
        <li><strong>Have your own AI write questions</strong><span>With a Claude, ChatGPT or Gemini account. A second AI checks each answer. No person does.</span></li>
        {links.length > 0 && <li><strong>Go to the source</strong><span>{links.map((l, i) => <span key={l.url}>{i > 0 && ' · '}<a href={l.url} target="_blank" rel="noreferrer">{l.name}</a>{!l.free && ' (paid)'}</span>)}</span></li>}
      </ul>
      <div className="actions"><Button look="primary" onClick={onGo}>Set up {row.name}</Button><Button look="ghost" onClick={onAnother}>Pick another exam</Button></div>
    </Frame>
  );
}

const DAYS = [
  { day: 'Mon', what: 'You miss one', w: 'C', k: 'A', end: '✕' },
  { day: 'Wed', what: 'You redo it', f: 'A', end: '' },
  { day: 'Fri', what: 'You get a new one like it', f: 'E', end: '✓' },
];
/** What the app does, as three rows of an answer sheet. */
function Fixed() {
  return (
    <figure className="first-sheet" role="img" aria-label="An answer sheet. Monday, you miss one. Wednesday, you redo it. Friday, you get a new one like it, and the miss is fixed.">
      <div className="bs" aria-hidden="true">
        <p className="bs-head">How a miss gets fixed</p>
        <div className="bs-in">{DAYS.map((d) => (
          <div key={d.day}><p><b>{d.day}</b>{d.what}</p>
            <div className="bs-row"><span />{<div className="bs-let">{['A', 'B', 'C', 'D', 'E'].map((l) => <i key={l} className="bb" data-f={d.f === l || undefined} data-w={d.w === l || undefined} data-k={d.k === l || undefined}>{l}</i>)}</div>}<span className="bs-end" data-ok={d.end === '✓' || undefined}>{d.end}</span></div>
          </div>))}</div>
        <p className="first-fixed">Fixed</p>
      </div>
    </figure>
  );
}

/** One step. `wide` is the first screen, which lays itself out. */
function Frame({ n, title, lede, back, error, wide, back0, children }: { /** The first screen, come back to. */ back0?: boolean; n: number; title?: string; lede?: string; back?: () => void; error?: unknown; wide?: boolean; children: ReactNode }) {
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => { document.title = title ? `${title} · ${brand.name}` : brand.name; if (n || back0) { (head.current ?? document.getElementById('first-h1'))?.focus({ preventScroll: true }); document.getElementById('main')?.scrollTo(0, 0); } }, [n, title]);
  return (
    <div className="first">
      <div className="first-top"><img src="/mark.svg" alt="" width="26" height="26" />{brand.name}</div>
      <div className={wide ? 'first-wide' : 'first-in'} key={n}>
        {back && <button type="button" className="first-back" onClick={back}><Icon name="back" />Back</button>}
        {title && <h1 ref={head} tabIndex={-1}>{title}</h1>}
        {lede && <p className="first-lede">{lede}</p>}
        {error !== undefined && <Problem error={error} />}
        {children}
      </div>
    </div>
  );
}
