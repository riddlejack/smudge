/* How a set went, and the next one. The main button is always more of the same topic, never a repeat. */
import { page } from '../../here';
import './practice.css';
import { useEffect, useState, type ReactNode } from 'react';
import { useLocation } from 'wouter';
import { api } from '../../api/client';
import type { Action, Result as Data, Sims, WholeTest, StartLevel } from '../../api/types';
import { useApp, useAsk, useScreen } from '../../shell/app-state';
import { Button, LinkButton, Loaded, Page, Problem, useLoad } from '../../ui';
import { Go, Plan, useGo } from '../home/Today';
import { official } from '../home/facts';
import { count } from '../../ui/format';
import { clock, lettersIn, minutes, targets } from './given';
import { BubbleSheet } from '../../ui/BubbleSheet';
import { countedOf, halvesOf, pageOf, percent } from './parts';
import { elsewhere, StartNote, Steps, useStart } from './start';

/** What blind review showed. Time is blamed only for answers that were blank or rushed. */
export function second(t: NonNullable<Data['timed']>, cards: Data['cards']): string {
  const fixed = t.fixed ?? cards.filter((c) => c.correct !== true && c.blind_correct).length, late = Math.min(fixed, t.rushed ?? cards.filter((c) => c.correct === null && c.blind_correct).length);
  const looked = t.looked_again === undefined ? '' : t.looked_again ? `You looked at ${t.looked_again} again` : 'You looked at none again';
  if (!fixed) return looked ? `${looked}${t.looked_again ? ' and fixed none' : ''}.` : 'A second look changed nothing.';
  return `${looked ? `${looked} and fixed ${fixed}.` : `You fixed ${fixed} on a second look.`}${late ? ` ${late === fixed ? (late > 1 ? 'Those were' : 'That one was') : `${late} of them ${late > 1 ? 'were' : 'was'}`} short of time.` : ''}`;
}

export function Result({ id }: { id: string }) {
  const data = useLoad(() => api.result(id), id);
  return <Loaded of={data}>{(d) => <Ready d={d} />}</Loaded>;
}

function Ready({ d }: { d: Data }) {
  const [, go] = useLocation(), s = useStart(), ask = useAsk(), { exam } = useApp().state;
  useScreen({ line: `The result of ${d.set.title}: ${d.right} of ${d.answered} right`, label: 'Result', set_id: d.set.id });
  const missed = d.cards.filter((c) => c.correct === false), first = missed[0], t = d.timed;
  const look = (pos: number) => go(`/set/${d.set.id}?q=${pos + 1}`);
  const lesson = d.set.way === 'lesson', part = d.next_part;
  const topic = /^([^.]+\.[^.]+)\../.exec(d.set.scope ?? '')?.[1];       // set only for a sub-topic: its topic's page lists the other lessons
  const skipped = d.total - d.answered - (lesson ? 1 : 0), slow = t ? Math.min(t.allowed, t.used ?? d.seconds) : d.seconds;
  return (
    <Page title={d.set.title}>
      <div className="re-top"><div>
      <div className="re-score">
        <p className="re-big num">{lesson && d.alone ? <><b>{d.alone.right}</b> of {d.alone.answered} right on your own</> : d.sims && d.sims.n === d.total ? <><b>{d.sims.right}</b> of {count(d.sims.of, 'row')} right</> : <><b>{t ? t.right : d.right}</b> of {t ? d.total : d.answered} right</>}</p>
        {!!d.helped && <p className="muted">{count(d.helped, 'answer')} with help {d.helped === 1 ? 'is' : 'are'} kept apart and {d.helped === 1 ? 'does' : 'do'} not count toward your record.</p>}
        <p className="muted num">{[t ? `on the clock, in ${minutes(slow)} of ${minutes(t.allowed)}` : `in ${minutes(slow)}`, d.answered ? `about ${clock(d.seconds / d.answered)} each` : '', skipped ? `${skipped} not answered` : ''].filter(Boolean).join(', ')}</p>
        {t && t.blind_right !== null && <p className="num re-blind"><b>{t.blind_right}</b> after blind review. {second(t, d.cards)}{(t.fixed ?? 0) > 0 && d.cards.some((c) => c.correct === false && c.blind_correct) && ' A miss you get right without the clock counts as a timing problem, not a gap in the topic.'}</p>}
      </div>
      {d.sims && <Halves sims={d.sims} right={(t ? t.right : d.right) - d.cards.filter((c) => c.rows && c.correct).length} of={(t ? d.total : d.answered) - (t ? d.sims.n : d.cards.filter((c) => c.rows && c.correct !== null).length)} />}
      {d.test && <Whole t={d.test} />}
      {!!d.levels?.length && <Levels l={d.levels} />}
      {d.under && <div className="re-next re-under"><p>You missed {d.under.missed} of your last {d.under.tried} in {d.under.over_name}. It builds on {d.under.name}, so that may be what is missing.</p><div className="actions"><Button disabled={s.busy} onClick={() => s.set({ intent: 'new', scope: d.under!.scope, n: d.under!.n })}>Try {d.under.n} on {d.under.name}</Button></div></div>}
      {d.set.intent === 'first' && !d.set.scope ? <First main={d.today} look={first && <Button onClick={() => look(first.pos)}>Go over {count(missed.length, 'miss', 'misses')}</Button>} /> : <div className="re-next">
        {part && <div className="actions"><Button look="primary" disabled={s.busy} onClick={() => s.section({ section: part.section, test_id: part.test_id, test_section: part.test_section })}>Next section: {part.name}</Button><span className="muted small num">{part.test}, {part.minutes} min{part.break === 0 ? '. The real test goes straight on' : ''}</span></div>}
        {!!part?.break && <Break minutes={part.break} />}
        <div className="actions">
          {!part && d.more && <Button look="primary" disabled={s.busy} onClick={() => s.set({ intent: 'new', scope: d.more!.scope, n: d.more!.n })}>{d.more.label}</Button>}
          {first && <Button look={d.more ? 'quiet' : 'primary'} onClick={() => look(first.pos)}>Go over {count(missed.length, 'miss', 'misses')}</Button>}
          {lesson && topic && <LinkButton to={pageOf(topic)}>More lessons</LinkButton>}
          {!page && !t && d.set.scope && d.answered >= 4 && d.right * 2 <= d.answered && <Button look="ghost" onClick={() => ask(`Teach me ${d.set.title} from the start, one step at a time.`)}>Teach me this</Button>}
        </div>
        {!d.more && <><p>{d.set.scope ? 'No new ones left here.' : 'What next?'}</p><Steps steps={d.next} s={s} first={!first}>
          {!elsewhere(d.next) && <LinkButton to="/sources">{official(exam).all}</LinkButton>}
          {!page && d.set.scope && !d.next.some((x) => x.do === 'tutor') && <Button look="ghost" onClick={() => s.write(d.set.scope!)}>Ask the tutor for 5</Button>}
        </Steps></>}
        <StartNote s={s} />
      </div>}
      </div><Marked d={d} look={look} /></div>
      <section aria-labelledby="re-each">
        <h2 id="re-each">Each question</h2>
        <ul className="re-cards">{d.cards.map((c) => {
          const st = c.correct ? 'right' : c.correct === false ? 'missed' : 'blank';
          return (
            <li key={c.pos}><button type="button" data-st={st} onClick={() => look(c.pos)} aria-label={`Question ${c.pos + 1}, ${st === 'blank' ? (lesson && !c.pos ? 'watched' : 'not answered') : st}, ${clock(c.seconds)}${c.flagged ? ', flagged' : ''}`}>
              <b className="num">{c.pos + 1}</b><span>{c.rows && st !== 'blank' ? `${c.rows[0]} of ${c.rows[1]} rows` : st === 'right' ? 'Right' : st === 'missed' ? 'Missed' : lesson && !c.pos ? 'Watched' : 'Skipped'}{t && t.blind_right !== null && c.correct !== true && c.blind_correct ? ', then right' : ''}</span><span className="num muted">{c.seconds ? clock(c.seconds) : ''}</span>
            </button></li>
          );
        })}</ul>
      </section>
      {d.topics.length > 1 && (
        <section aria-labelledby="re-topics"><h2 id="re-topics">By topic</h2>
          <ul className="rows">{d.topics.map((x) => <li key={x.scope}><div className="row"><div className="row-main row-title">{x.name}</div><span className="num muted">{x.right} of {x.answered}</span></div></li>)}</ul>
        </section>
      )}
    </Page>
  );
}

/** Their own sheet, marked: what they picked against the right answer. A row opens its question. */
function Marked({ d, look }: { d: Data; look: (pos: number) => void }) {
  const set = useLoad(() => api.set(d.set.id), d.set.id), cards = set.data?.cards;
  if (!cards?.some((c) => targets(c.question).length)) return null;
  return <BubbleSheet title="Your sheet" side="Pick a number to open it" cols={cards.length > 13 ? 2 : 1} onRow={(i) => look(cards[i]!.pos)} rows={cards.map((c, i) => {
    const r = d.cards.find((x) => x.pos === c.pos), letters = targets(c.question).map((t) => t.letter), answer = lettersIn(c.question, c.reveal?.key), given = lettersIn(c.question, c.given), mark = r?.correct === true ? 'right' : r?.correct === false ? 'wrong' : 'not answered';
    return { key: String(c.pos), name: String(i + 1), letters, given, answer, wrong: (r?.correct === false && (given.length > 0 || !letters.length)) || undefined, late: r?.correct === false && !!r.blind_correct, flagged: false,
      said: mark === 'wrong' && given.length && answer.length ? `wrong, you picked ${given.join(' and ')}, the answer is ${answer.join(' and ')}` : `${c.question.response.kind === 'number' && typeof c.given === 'string' ? `${c.given}, ` : ''}${mark}` };
  })} />;
}

/** Multiple choice and simulations apart, since the real test marks them apart and gives part of the credit for a simulation. */
function Halves({ sims, right, of }: { sims: Sims; right: number; of: number }) {
  return (
    <ul className="rows" aria-label="By kind of question">
      {of > 0 && <li><div className="row"><div className="row-main row-title">Multiple choice</div><span className="num muted">{right} of {of} right, {percent(right / of)}</span></div></li>}
      <li><div className="row"><div className="row-main row-title">Simulations, by row</div><span className="num muted">{sims.right} of {count(sims.of, 'row')} right, {percent(sims.credit / sims.n)} of the credit</span></div></li>
    </ul>
  );
}

/** The break the real test gives here. It never holds anyone up: the next section can start at any time. */
function Break({ minutes: m }: { minutes: number }) {
  const [ends, setEnds] = useState<number | null>(null), [now, setNow] = useState(Date.now());
  useEffect(() => { if (ends === null) return; const t = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(t); }, [ends]);
  const left = ends === null ? null : Math.max(0, Math.ceil((ends - now) / 1000));
  return <div className="actions"><span className="num" role={left === 0 ? 'status' : undefined}>{left === null ? `The real test has a ${m}-minute break here.` : left ? `Break: ${clock(left)} left` : 'The break is over.'}</span>{left === null && <Button look="ghost" onClick={() => { setNow(Date.now()); setEnds(Date.now() + m * 60000); }}>Time it</Button>}</div>;
}

/** The last section is done, so the test has a result of its own. */
function Whole({ t }: { t: WholeTest }) {
  const { right, of, extra } = countedOf(t), again = t.sections.some((x) => x.again), h = halvesOf(t);
  return (
    <section className="re-whole" aria-labelledby="re-whole"><h2 id="re-whole">{t.name}, all done</h2>
      <p className="num">{t.score?.total ? <><b>Score {t.score.total}</b> on a scale of {t.score.low} to {t.score.high}{again ? ', from your first try' : ''}. </> : ''}{h ? <>Multiple choice: <b>{percent(h.choice)}</b>. Simulations, by row: <b>{percent(h.sims)}</b>.{h.both !== null && <> Weighted as on the real test, that is <b>{percent(h.both)}</b> of the points{!t.ours && <>. It is a share of the questions, not a scaled score</>}</>}</> : <>{right} of {of} right</>}{again ? ' the first time' : ''}.{t.ours ? ' These are not official questions, so there is no score.' : ''}{extra && ` ${extra} was the unscored section, so it is not counted.`}</p>
      <ul className="rows">{t.sections.map((x) => <li key={x.id}><div className="row"><div className="row-main row-title">{x.name}{x.unscored && <span className="muted"> Unscored</span>}</div><span className="num muted">{x.sims ? `${x.sims.right} of ${x.sims.of} rows` : `${x.right} of ${x.questions}`}{x.again && !x.sims ? `. Retake: ${x.again.right}` : ''}</span></div></li>)}</ul>
    </section>
  );
}

/** The first set ends in what setup promised: the plan, and the one thing Today would say. */
const LEVEL = ['', 'Easy', 'Medium', 'Hard', 'Hardest'];
/** What a few answers say about where to start, and how little that is. */
function Levels({ l }: { l: StartLevel[] }) {
  return (
    <section aria-labelledby="re-level" className="re-level"><h2 id="re-level">Where to start</h2>
      <ul className="rows">{l.map((x) => <li key={x.scope}><div className="row"><div className="row-main row-title">{x.name}</div><span className="num">{LEVEL[x.level]} <span className="muted">from {count(x.n, 'answer')}</span></span></div></li>)}</ul>
      <p className="muted small">A first guess. About 1 student in 7 lands a level off, and after five answers in a topic, your own results there take over.</p>
    </section>
  );
}
function First({ main, look }: { main?: Action | null; look: ReactNode }) {
  const today = useLoad(async () => main ?? (await api.today()).main), plan = useLoad(api.plan);
  return (
    <>
      <div className="re-next">{today.data && <Do a={today.data} look={look} />}</div>
      {!!plan.data?.weeks.length && <section aria-labelledby="re-plan"><h2 id="re-plan">{plan.data.test_date ? 'Your plan to test day' : 'Your plan'}</h2><Plan p={plan.data} /></section>}
    </>
  );
}
function Do({ a, look }: { a: Action; look: ReactNode }) {
  const act = useGo(a);
  return <><p>Next: {a.title}</p><div className="actions"><Go a={a} look="primary" act={act} />{look}</div>{act.error !== undefined && <Problem error={act.error} />}</>;
}
