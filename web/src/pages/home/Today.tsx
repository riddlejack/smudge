/* The day: what to do now and why, the rest of it to tick off, how the week went, how far the test is, and where the points are. */
import { KeepLine } from './Kept';
import './home.css';
import { useRef } from 'react';
import { Link, useLocation } from 'wouter';
import { api, once } from '../../api/client';
import type { Action, Plan as PlanData, Progress, Score, Today as TodayData } from '../../api/types';
import { useApp, useScreen } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Button, Fold, LinkButton, Loaded, Problem, WayThere, useAct, useLoad } from '../../ui';
import { BubbleFigure, Strip } from '../../ui/BubbleSheet';
import { Columns, Plot, Roll, Runway } from '../../ui/charts';
import { count, longDay, shortDay, tenth, weekday } from '../../ui/format';
import { OnTheTest, rightOf, useBehind, useRecord, type RecordData } from './Behind';
import { bests, findings, goalOf, pct, plus, share, stationOf } from './facts';

export function Today() {
  const { state } = useApp();
  useScreen({ line: 'Today: what to do next', label: 'Today' });
  const today = useLoad(api.today, state.profile?.exam), record = useRecord(), progress = useLoad(api.progress, state.profile?.exam);
  document.title = 'Today';
  return <Loaded of={today}>{(t) => <Ready t={t} r={record.data} p={progress.data} />}</Loaded>;
}

function Ready({ t, r, p }: { t: TodayData; r?: RecordData; p?: Progress }) {
  const { state } = useApp(), exam = state.exam!, { open, sheet } = useBehind();
  const mine = r?.answers.filter((a) => a.day === t.date) ?? [], started = t.week.answered > 0 || !!r?.all.length;
  const list = [t.main, ...t.more], done = list.filter((a) => a.done).length;
  return (
    <div className="page today">
      <header className="day-head"><p className="num muted">{longDay(t.date)}</p><h1 id="plan">Today</h1>
            <p className="num">{mine.length ? `${count(mine.length, 'answer')} so far, ${share(mine).right} right.` : started ? 'Nothing done yet today.' : 'Start here, or pick another way in.'}{done > 0 && ` ${done} of ${list.length} on the list done.`}</p></header>
      <div className="top-band"><Cost p={p} exam={exam.name} questions={t.days_left} filled={r?.all.length ?? 0} /><Lead a={t.main} why={t.why} /></div>
      <div className="day">
        <section aria-label="Also today">
          {t.more.length > 0 && <ul className="day-list">{t.more.map((a, i) => <More key={a.id} a={a} letter={'ABCDE'[i] ?? ''} />)}</ul>}
          {r && !state.sample && <KeepLine answers={r.answers.length} />}
          <PlanFold open={!t.more.length} />
        </section>
        {started && r ? <Week r={r} open={open} /> : <Shape set={!!t.main.start || t.main.kind === 'set'} />}
      </div>
      <Road days={t.days_left} scores={p?.scores ?? []} />
      {r && (started ? <><Focus p={p} r={r} open={open} /><Says r={r} open={open} /></> : <OnTheTest exam={exam} />)}
      {sheet}
    </div>
  );
}

function Lead({ a, why }: { a: Action; why: string }) {
  const act = useGo(a);
  return (
    <div className="day-lead">
      <div><h2>{a.title}</h2>{why && <p>{why}</p>}{a.meta && <p className="muted num small">{a.meta}</p>}{act.error !== undefined && <Problem error={act.error} />}</div>
      <Go a={a} look="primary" act={act} />
    </div>
  );
}
/** What a test costs now, filled in on the sheet. Until there are enough answers, the days left; with no date, how many are answered, or an empty sheet. */
function Cost({ p, exam, questions: days, filled }: { p?: Progress; exam: string; questions: number | null; filled: number }) {
  const m = p?.misses_a_test, left = !m && days !== null && days >= 0 ? days : null;
  return (
    <div className="top-count num">
      <BubbleFigure text={m ? tenth(m.mid) : left !== null ? String(left) : filled ? String(filled) : ''} label={m ? `${tenth(m.mid)} likely misses a test` : left !== null ? `${count(left, 'day')} to test day` : filled ? `${count(filled, 'answer')} so far` : 'An empty answer sheet'} />
      <p>{m ? <><strong>likely misses a test</strong> Range {tenth(m.low)} to {tenth(m.high)}</> : left !== null ? <strong>{left === 1 ? 'day' : 'days'} to the {exam}</strong> : filled ? <><strong>{filled === 1 ? 'answer' : 'answers'} so far</strong> A few more show what a test costs you</> : <strong>Nothing filled in yet</strong>}</p>
    </div>
  );
}
function More({ a, letter }: { a: Action; letter: string }) {
  const act = useGo(a);
  return (
    <li className={a.done ? 'did' : undefined}>
      <i className="dot" style={{ fontStyle: 'normal' }} aria-hidden="true">{a.done ? <Icon name="check" /> : letter}</i>
      <div><strong>{a.title}</strong>{a.done && <span className="sr"> (done)</span>}<span className="row-meta num">{act.error === undefined ? a.meta : <span role="alert">{(act.error as Error).message} <WayThere error={act.error} /></span>}</span></div>
      {!a.done && <Go a={a} act={act} />}
    </li>
  );
}

/** The last 7 days against the 7 before, and each of the 7. */
function Week({ r: { answers, d, today }, open }: { r: RecordData; open: ReturnType<typeof useBehind>['open'] }) {
  const from = plus(today, -6), was = plus(today, -13), now = answers.filter((a) => a.day >= from), before = answers.filter((a) => a.day >= was && a.day < from);
  const a = share(now.filter((x) => x.first)), b = share(before.filter((x) => x.first)), fixed = d.misses.filter((m) => m.closed_on && m.closed_on >= from), best = bests(answers, today);
  const cols = Array.from({ length: 7 }, (_, i) => {
    const day = plus(today, i - 6), mine = answers.filter((x) => x.day === day), s = share(mine);
    return { key: day, label: day === today ? 'Today' : weekday(day), now: day === today, right: s.right, n: s.n, mark: { title: `${weekday(day)}, ${shortDay(day)}`, lines: [mine.length ? rightOf(s) : 'No answers'], ids: mine.map((x) => x.id) } };
  });
  return (
    <section className="week num" aria-labelledby="week">
      <div className="head"><h2 id="week">Last 7 days</h2><Link href="/progress">Progress</Link></div>
      <dl>
        <Stat n={now.length} what="answered" was={before.length ? `${before.length} the week before` : undefined} />
        <Stat n={a.n >= 10 ? pct(a) : null} unit="%" what="right on the first try" was={a.n < 10 ? `after ${10 - a.n} more` : b.n >= 10 ? `${pct(b)}% the week before` : undefined} />
        <Stat n={new Set(now.map((x) => x.day)).size} what="days with practice" was={before.length ? `${new Set(before.map((x) => x.day)).size} the week before` : undefined} />
        <Stat n={fixed.length} what={fixed.length === 1 ? 'miss fixed' : 'misses fixed'} was={`${d.misses.filter((m) => m.state !== 'closed').length} still open`} />
      </dl>
      <Columns cols={cols} label="Answers a day, last 7 days" height={92} onOpen={open} />
      {now.length > 0 && <p className="muted small">A bubble a question. Filled in is right, a red line is a miss.</p>}
      {best.week && best.week.right >= 5 && <p className="muted small">{best.thisWeek > best.week.right ? `Your best week yet: ${best.thisWeek} right.` : `Your best week: ${best.week.right} right, from ${shortDay(best.week.start)}.`}{best.run >= 8 && ` Longest run: ${best.run} in a row.`}</p>}
    </section>
  );
}
const Stat = ({ n, unit = '', what, was }: { n: number | null; unit?: string; what: string; was?: string }) => <div><dt>{what}</dt><dd>{n === null ? '–' : <Roll text={`${Math.round(n)}${unit}`} />}</dd>{was && <dd className="was">{was}</dd>}</div>;

/** First day: the test in three lines, where the week will be. */
function Shape({ set }: { set: boolean }) {
  const { state } = useApp(), exam = state.exam!;
  return (
    <section className="week num" aria-labelledby="shape">
      <div className="head"><h2 id="shape">The {exam.name}</h2><Link href="/about">How it works</Link></div>
      <ul className="shape">{exam.sections.map((s) => <li key={s.id}><strong>{s.name}</strong><span>{!exam.own?.guessed?.includes('questions') && `${count(s.scored_questions_per_test, 'question')}, `}{count(exam.types.filter((t) => t.section === s.id).length, 'topic')}</span></li>)}</ul>
      <p className="muted small">{set ? 'After your first set' : 'Once there are some answers'}, this shows your week.</p>
    </section>
  );
}

/** How long is left, and how far the last official score is from the goal. */
function Road({ days, scores }: { days: number | null; scores: Score[] }) {
  const { state } = useApp(), said = state.profile?.goal, goal = goalOf(said), last = [...scores].filter((s) => s.total !== null).sort((a, b) => a.date.localeCompare(b.date)).at(-1);
  const from = new Date(`${state.today}T12:00:00Z`).getUTCDay(), date = state.profile?.test_date;
  const lo = last && goal ? Math.min(last.total!, goal) : 0, hi = last && goal ? Math.max(last.total!, goal) : 1, pad = Math.max(1, (hi - lo) * .35), at = (v: number) => `${(100 * (v - lo + pad)) / (hi - lo + 2 * pad)}%`;
  return (
    <section className="road num" aria-label="The road to test day">
      {days !== null && days >= 0 && date
        ? <div><p className="road-big"><b>{days}</b><span><strong>{days === 1 ? 'day' : 'days'} to test day</strong>{longDay(date)}</span></p>{days > 0 && <Runway days={days} from={from} />}</div>
        : <div><p className="road-say"><strong>{date ? 'Your test day has passed' : 'No test date yet'}</strong>A date turns the plan into weeks.</p><LinkButton to="/settings">Set the date</LinkButton></div>}
      {last && goal
        ? <div className="goal"><p><strong>{last.total! >= goal ? 'At your goal' : `${goal - last.total!} to go`}</strong> {last.name}, {shortDay(last.date)}.</p>
          <div className="goal-line" role="img" aria-label={`Last score ${last.total}, goal ${goal}`}><i style={{ left: 0, width: at(last.total!) }} /><em style={{ left: at(lo), width: `calc(${at(hi)} - ${at(lo)})` }} />
            {last.total === goal ? <b className="me" style={{ left: at(goal) }}><span>{goal}</span></b> : <><b className="me" style={{ left: at(last.total!) }}><span>{last.total}</span></b><b className="to" style={{ left: at(goal) }}><span>{goal}</span></b></>}</div></div>
        : (state.exam!.scale?.kind ?? 'points') !== 'points' ? /^Passing: /.test(state.exam!.scale?.shown ?? '') ? <div><p className="road-say"><strong>{state.exam!.scale!.shown!.replace(/\.$/, '')}</strong>From the outline you added.</p></div> : <div><p className="road-say"><strong>{state.exam!.scale?.pass ? `${state.exam!.scale.pass} to pass` : state.exam!.own ? 'Pass mark not given' : state.exam!.scale?.kind === 'none' ? 'No score' : 'Pass or fail'}</strong>{state.exam!.own ? 'Its outline did not come with one.' : 'There is no higher score to aim at.'}</p><LinkButton to="/about">How it is scored</LinkButton></div>
        : <div><p className="road-say"><strong>{said ? `Goal: ${said}` : 'No goal yet'}</strong>{goal ? 'Add an official score to see how far it is.' : said ? 'Write it as one total to see how far it is.' : 'Give it a score to aim at.'}</p><LinkButton to={goal ? '/progress#scores' : '/settings'}>{goal ? 'Add a score' : said ? 'Change it' : 'Set a goal'}</LinkButton></div>}
    </section>
  );
}

/** The three topics that cost most, with the last answers in each. */
function Focus({ p, r, open }: { p?: Progress; r: RecordData; open: ReturnType<typeof useBehind>['open'] }) {
  const top = (p?.topics ?? []).filter((t) => t.misses_a_test && t.state !== 'secure').slice(0, 3);
  if (!p || !top.length) return null;
  return (
    <section aria-labelledby="focus">
      <div className="head"><h2 id="focus">Where your points are</h2><Link href="/progress#points">All topics</Link></div>
      <ul className="focus num">{top.map((t) => {
        const last = r.answers.filter((a) => a.type === t.scope && a.first).slice(-24), due = r.d.misses.filter((m) => (m.scope === t.scope || m.scope.startsWith(`${t.scope}.`)) && stationOf(m) === 'redo').length, got = last.filter((a) => a.right).length;
        return <li key={t.scope}><div><Link className="focus-name" href={`/practice/${t.scope}`}>{t.name}</Link><span className="row-meta">Costs about {tenth(t.misses_a_test!.mid)} a test · {got} of the last {last.length} right{due > 0 && ` · ${count(due, 'miss', 'misses')} to redo`}</span></div>
          <Plot label={`Right on the last ${last.length} first tries in ${t.name}`} onOpen={open}>{(mark) => <span className="focus-bar" {...mark({ title: t.name, lines: [`${got} of the last ${last.length} right on the first try`], ids: last.map((a) => a.id) })}><Strip answers={last} /><b>{Math.round((100 * got) / Math.max(1, last.length))}%</b></span>}</Plot>
          <LinkButton to={`/practice/${t.scope}`}>Open topic</LinkButton></li>;
      })}</ul>
    </section>
  );
}

/** Habits the record supports, or what it takes to see them. */
function Says({ r, open }: { r: RecordData; open: ReturnType<typeof useBehind>['open'] }) {
  const found = findings(r.answers, r.d.misses, r.exam, r.today).slice(0, 3), n = r.answers.filter((a) => a.first).length;
  if (!found.length) return n < 40 ? <section aria-labelledby="says"><h2 id="says">What your answers say</h2><p className="muted says-none">Habits show after about 40 answers. You have {n}.</p></section> : null;
  return (
    <section aria-labelledby="says">
      <h2 id="says">What your answers say</h2>
      <ul className="says">{found.map((f) => <li key={f.id}><b className="num">{f.figure}</b><div><strong>{f.title}</strong><p>{f.text}</p></div><div className="says-go">{f.to && <LinkButton to={f.to}>{f.go}</LinkButton>}{f.ids.length > 0 && <Button look={f.to ? 'ghost' : 'quiet'} onClick={() => open({ title: f.title, lines: [f.text.replace(/\.$/, '')], ids: f.ids })}>See the {f.ids.length}</Button>}</div></li>)}</ul>
    </section>
  );
}

/** The road, not every stop: weeks with one aim are one line, and only this week says what is in it. Past weeks are gone. */
export function stretches(weeks: PlanData['weeks']): { from: string; weeks: number; title: string; items: string[]; now: boolean }[] {
  const out: ReturnType<typeof stretches> = [];
  const at = Math.max(0, weeks.findIndex((w) => w.now));
  for (const w of weeks.slice(at)) {
    const last = out.at(-1);
    if (last && last.title === w.title) last.weeks++;
    else out.push({ from: w.start, weeks: 1, title: w.title, items: w.now ? w.items.map((i) => i.text) : [], now: w.now });
  }
  return out;
}

/** Four words closed. Open: each stretch and what it is for. */
function PlanFold({ open }: { open: boolean }) {
  const plan = useLoad(api.plan);
  if (!plan.data?.weeks.length) return null;
  return <Fold open={open} title={plan.data.test_date ? 'Plan to test day' : 'Your plan'}><Plan p={plan.data} /></Fold>;
}
export function Plan({ p }: { p: PlanData }) {
  const ends = (w: { from: string; weeks: number }) => { const d = plus(w.from, 7 * w.weeks - 1); return p.test_date && p.test_date < d ? p.test_date : d; };
  return (
    <ol className="plan">
      {stretches(p.weeks).map((w) => (
        <li key={w.from} aria-current={w.now ? 'step' : undefined}>
          <span className="num muted">{w.now ? 'Now' : shortDay(w.from)}</span>
          <div><strong>{w.title}</strong>{w.items.length > 0 && <span className="muted">{w.items.join(' · ')}</span>}</div>
          <span className="num muted">to {shortDay(ends(w))}</span>
        </li>
      ))}
    </ol>
  );
}

export function useGo(a: Action) {
  const [, go] = useLocation();
  const { run, busy, error } = useAct();
  const request = useRef(once());      // one per row on screen, so a second tap finds the same set
  const start = () => run(async () => {
    const s = a.section ? await api.newSection({ ...a.section, request: request.current }) : await api.startSet({ ...a.start!, request: request.current });
    go(s.id ? `/set/${s.id}` : '/practice');
  });
  return { start, busy, error };
}

/** The button for one action: start a set, start a section, go somewhere, or open a link. */
export function Go({ a, act, look = 'quiet' }: { a: Action; act: { start: () => void; busy: boolean }; look?: 'primary' | 'quiet' }) {
  if (a.href) return <LinkButton to={a.href} look={look}>{a.button}</LinkButton>;
  if (a.to) return <LinkButton to={a.to} look={look}>{a.button}</LinkButton>;
  return <Button look={look} onClick={act.start} disabled={act.busy}>{a.button}</Button>;
}
