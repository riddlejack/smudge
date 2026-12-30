/* The record every page reads, and the questions behind any mark on a chart. */
import './pages.css';
import { useMemo, useState, type ReactNode } from 'react';
import { Link } from 'wouter';
import { api } from '../../api/client';
import type { Everything, Exam, NamedAnswer } from '../../api/types';
import { useApp } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Loaded, Sheet, useLoad } from '../../ui';
import type { Mark } from '../../ui/charts';
import { clock, count, shortDay } from '../../ui/format';
import { Rich } from '../../ui/Rich';
import { tidy } from '../practice/given';
import { read, type Answer } from './facts';

/** `answers`: the ones with a day of their own. `all`: with totals typed in and lists without dates, for a topic's rate. */
export interface RecordData { d: Everything; answers: Answer[]; all: Answer[]; exam: Exam; today: string; reload: () => void }
/** The whole record once, then every count on the page comes from it. */
export function useRecord(): { data: RecordData | undefined; error: unknown; reload: () => void } {
  const { state } = useApp(), exam = state.exam!, got = useLoad(api.answers, exam.id), { reload } = got;
  const data = useMemo(() => { if (!got.data) return undefined; const all = read(got.data, exam); return { d: got.data, all, answers: all.filter((a) => !a.undated), exam, today: state.today, reload }; }, [got.data, exam, state.today, reload]);
  return { data, error: got.error, reload };
}

/** `open(mark)` shows the questions behind it. Put `sheet` on the page once. */
export function useBehind(): { open: (m: Mark) => void; sheet: ReactNode } {
  const [m, open] = useState<Mark>();
  return { open, sheet: m?.ids?.length ? <Behind m={m} onClose={() => open(undefined)} /> : null };
}
const SOME = 40;
function Behind({ m, onClose }: { m: Mark; onClose: () => void }) {
  const [n, setN] = useState(SOME), ids = useMemo(() => [...m.ids!].reverse(), [m]);      // newest first
  const got = useLoad(() => api.named(ids.slice(0, n)), n);
  return (
    <Sheet title={m.title} onClose={onClose} wide>
      {m.lines && <p className="muted num behind-lede">{m.lines.join('. ')}</p>}
      <Loaded of={got}>{({ answers }) => <>
        <ul className="rows">{answers.map((a) => <Named key={a.id} a={a} />)}</ul>
        {ids.length > n && <p className="actions behind-more"><button type="button" className="btn quiet" onClick={() => setN(Math.min(100, ids.length))}>{n >= 100 ? `The newest 100 of ${ids.length}` : `Show ${Math.min(100, ids.length) - n} more`}</button></p>}
      </>}</Loaded>
    </Sheet>
  );
}
export const STATE_WORD = { due: 'ready to redo', prove: 'needs a new one right', resting: 'resting', clock: 'right without the clock', closed: 'fixed' } as const;
export const titleOf = (a: Pick<NamedAnswer, 'playable' | 'title'>): ReactNode => (a.playable ? <Rich text={tidy(a.title)} inline /> : a.title);
function Named({ a }: { a: NamedAnswer }) {
  const facts = [a.topic_name, shortDay(a.missed_at), a.seconds && clock(a.seconds), a.timed && 'timed', a.cause_label, a.state && (a.playable || a.state === 'closed' ? STATE_WORD[a.state] : STATE_WORD.prove)].filter(Boolean).join(' · ');
  const body = <><i className={`ok-ic ${a.correct ? 'good' : 'bad'}`}><Icon name={a.correct ? 'check' : 'close'} /></i><span className="named-main"><span className="named-title">{titleOf(a)}</span><span className="row-meta num"><span className="sr">{a.correct ? 'Right. ' : 'Missed. '}</span>{facts}</span></span></>;
  const to = a.correct ? (a.playable ? `/question/${encodeURIComponent(a.question_id)}` : null) : `/review/${encodeURIComponent(a.id)}`;
  return <li>{to ? <Link className="named" href={to}>{body}</Link> : <div className="named">{body}</div>}</li>;
}
/** "24 of 30 right". */
export const rightOf = (s: { right: number; n: number }) => (s.n ? `${s.right} of ${s.n} right` : 'None yet');

/** Before there is a record: what the test is made of. Each part is a way in. */
export function OnTheTest({ exam, title = `What is on the ${exam.name}` }: { exam: Exam; title?: string }) {
  const top = Math.max(...exam.types.map((t) => t.test_weight)), all = exam.types.reduce((n, t) => n + t.test_weight, 0), share = !!exam.own?.guessed?.includes('questions');      // no count was given: shares are all we know, if those were
  const bare = !!exam.own?.guessed?.includes('shares');
  return (
    <section aria-labelledby="on-test">
      <h2 id="on-test">{title}</h2>
      <div className="on-test">{exam.sections.map((s) => (
        <div key={s.id}>
          <h3>{s.name}<small className="num">{share || bare ? !bare && 'Share of the test' : `about ${count(s.scored_questions_per_test, 'question')}${exam.own?.guessed?.length ? '' : `, ${clock(s.seconds_per_question)} each`}`}</small></h3>
          <ul>{exam.types.filter((t) => t.section === s.id).sort((a, b) => b.test_weight - a.test_weight).map((t) => (
            <li key={t.id}><Link href={`/practice/${t.id}`}><span>{t.name}</span>{!bare && <><span className="on-bar" aria-hidden="true"><i style={{ width: `${(100 * t.test_weight) / top}%` }} /></span><b className="num">{share ? `${Math.round((100 * t.test_weight) / all)}%` : Math.max(1, Math.round(t.test_weight))}<span className="sr">{share ? ' of the test' : ' questions a test'}</span></b></>}</Link></li>
          ))}</ul>
        </div>
      ))}</div>
    </section>
  );
}
