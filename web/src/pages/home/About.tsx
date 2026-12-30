/* What the test is, how it is scored, where to begin and the road to the day. A beginner lands here after setup; it stays under the exam's name.
   Every fact is from the exam's own file. */
import './home.css';
import './about.css';
import { api } from '../../api/client';
import type { Action, Exam } from '../../api/types';
import { useApp, useScreen } from '../../shell/app-state';
import { LinkButton, Loaded, Page, Problem, useLoad } from '../../ui';
import { fullDay, longDay } from '../../ui/format';
import { OnTheTest } from './Behind';
import { ExamFacts } from './ExamFacts';
import { smallSet } from './ExamPicker';
import { hours, until, whole } from './facts';
import { Go, Plan, useGo } from './Today';

export function About() {
  const { state } = useApp(), exam = state.exam!, date = state.profile?.test_date, left = state.days_left ?? -1;
  useScreen({ line: `About the ${exam.name}: what it is, how it is scored and where to begin`, label: `About the ${exam.name}` });
  const today = useLoad(api.today, exam.id), plan = useLoad(api.plan, `${exam.id} ${date}`), row = state.exams.find((e) => e.id === exam.id), small = smallSet(exam, row?.questions);
  const by = [exam.full_name !== exam.name && exam.full_name, exam.body && `from ${exam.body.name}`, exam.edition && `${exam.edition.year} version`].filter(Boolean).join(', ');
  return (
    <Page title={`${exam.own ? '' : 'The '}${whole(exam.name)} at a glance`} lede={by || undefined}>
      <div className="ab-two">
        <TestDay exam={exam} />
        <Score exam={exam} />
      </div>
      {!!exam.know?.length && <section aria-labelledby="ab-know"><h2 id="ab-know">Good to know</h2><ul className="ab-know">{exam.know.map((k) => <li key={k.text}>{k.text} <a href={k.url} target="_blank" rel="noreferrer" aria-label={`Source: ${k.text}`}>Source{k.read && `, read ${fullDay(k.read)}`}</a></li>)}</ul></section>}
      <section aria-labelledby="ab-first">
        <h2 id="ab-first">Where to begin</h2>
        {small && <p className="ab-small">{small}</p>}
        <Loaded of={today}>{(t) => <ul className="ab-first">{[t.main, ...t.more].filter((a) => !a.done).slice(0, 4).map((a, i) => <Way key={a.id} a={a} why={i ? undefined : t.why} first={!i} />)}</ul>}</Loaded>
      </section>
      <section aria-labelledby="ab-plan">
        <div className="head"><h2 id="ab-plan">{date && left >= 0 ? `${longDay(date)}, ${until(state.today, date).replace('That is ', '')}` : 'Your first eight weeks'}</h2><LinkButton to="/settings">{date ? 'Change the date' : 'Set a date'}</LinkButton></div>
        {plan.data ? plan.data.weeks.length ? <Plan p={plan.data} /> : <p className="muted">That day has passed. Set the next one and the plan starts again.</p> : plan.error !== undefined && <Problem error={plan.error} retry={plan.reload} />}
      </section>
      <OnTheTest exam={exam} title="What it asks" />
      {!!(exam.edition || exam.own || exam.question_formats?.length || exam.missing?.length || exam.links?.length) && <section aria-labelledby="ab-here"><h2 id="ab-here">What is here, and what is not</h2><ExamFacts exam={exam} /></section>}
    </Page>
  );
}

function Way({ a, why, first }: { a: Action; why?: string; first: boolean }) {
  const act = useGo(a);
  return <li><div><strong>{a.title}</strong><span className="num">{why ?? a.why ?? a.meta}</span>{act.error !== undefined && <Problem error={act.error} />}</div><Go a={a} act={act} look={first ? 'primary' : 'quiet'} /></li>;
}

/** The day to scale: every part as wide as it is long, with its breaks. */
function TestDay({ exam }: { exam: Exam }) {
  const parts = exam.test_day_timer?.length ? exam.test_day_timer : exam.sections.map((s) => ({ kind: 'section' as const, label: s.name, minutes: s.minutes }));
  const sum = (k: boolean) => parts.filter((p) => (p.kind === 'section') === k).reduce((n, p) => n + p.minutes, 0), rest = sum(false), shown = parts.filter((p) => p.kind !== 'pause');
  const guessed = exam.own?.guessed ?? [];
  if (guessed.includes('minutes')) return <section aria-labelledby="ab-day"><h2 id="ab-day">How long it is</h2><p className="ab-big"><strong>Not given</strong></p><p className="ab-said">Its length was left blank when you added it.</p></section>;
  return (
    <section aria-labelledby="ab-day">
      <h2 id="ab-day">How long it is</h2>
      <p className="ab-big num"><strong>{hours(sum(true))}</strong>{rest >= 5 && <span>and {hours(rest)} of breaks</span>}</p>
      <div className="ab-bar" aria-hidden="true">{parts.map((p, i) => <i key={i} className={p.kind === 'section' ? undefined : 'gap'} style={{ flexGrow: p.minutes }} />)}</div>
      <ol className="ab-parts num">{shown.map((p, i) => <li key={i} className={p.kind === 'section' ? undefined : 'gap'}><span>{p.label}</span><span>{hours(p.minutes)}</span></li>)}</ol>
    </section>
  );
}

function Score({ exam }: { exam: Exam }) {
  const passing = exam.own && /^Passing: (.+)\.$/.exec(exam.scale?.shown ?? '')?.[1];      // as they typed it from the outline
  const s = exam.scale, line = s && (s.kind ?? 'points') === 'points' && s.min !== undefined && s.max !== undefined, at = line && s.pass !== undefined ? (100 * (s.pass - s.min!)) / (s.max! - s.min!) : null;
  return (
    <section aria-labelledby="ab-score">
      <h2 id="ab-score">The score</h2>
      <p className="ab-big num"><strong>{line ? `${s.min} to ${s.max}` : passing ? `${passing} to pass` : exam.own && s?.kind === 'none' ? 'Not given' : s?.kind === 'none' ? 'No score' : 'Pass or fail'}</strong>{s?.pass !== undefined && <span>{s.pass} to pass</span>}</p>
      {line && <div className="ab-scale num" aria-hidden="true">{at !== null && <b style={{ left: `${at}%` }} />}</div>}
      <p className="ab-said">{passing ? '' : s?.shown ?? (s?.unit ? `Reported as a ${s.unit}.` : '')}</p>
      {exam.essay && <p className="ab-said">{exam.essay.name}, {hours(exam.essay.minutes)}, is not taught here. <a href={exam.essay.url} target="_blank" rel="noreferrer">Its own free page</a></p>}
    </section>
  );
}
