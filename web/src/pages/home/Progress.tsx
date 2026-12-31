/* Am I getting better, where do my points go, is it time or knowledge, and will I be ready. Every mark opens the questions behind it. */
import './home.css';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Link, useLocation } from 'wouter';
import { api, once } from '../../api/client';
import type { Progress as ProgressData, Score, TopicProgress } from '../../api/types';
import { useApp, useAsk, useScreen } from '../../shell/app-state';
import { page } from '../../here';
import { Icon } from '../../shell/icons';
import { Button, Field, LinkButton, Loaded, Page, Problem, Segmented, Sheet, useAct, useLoad } from '../../ui';
import { Columns, Meter, Plot, Roll, ScorePath, TimeMap, TrendLine, type Mark } from '../../ui/charts';
import { clock, count, fullDay, shortDay, tenth } from '../../ui/format';
import { OnTheTest, rightOf, useBehind, useRecord, type RecordData } from './Behind';
import { anyNew, between, cut, goalOf, official, pace, pct, plus, range, share, spots, trend, weeksOf, type Answer, type Cut } from './facts';

/** What the estimate is made of. Redos, helped answers and old ones are on record and not in it. */
export const basis = (d: Pick<ProgressData, 'answered' | 'recent'>) => (d.recent?.older && !d.recent.answered ? `your latest ${count(d.recent.older, 'first try', 'first tries')}, all over ${d.recent.days} days old` : d.recent && d.recent.answered < d.answered ? `${count(d.recent.answered, 'first try', 'first tries')} in the last ${d.recent.days} days${d.recent.older ? `, and ${d.recent.older} older where there were few` : ''}` : count(d.answered, 'answer'));
type Open = (m: Mark) => void;

export function Progress() {
  const { state } = useApp();
  const data = useLoad(api.progress, state.profile?.exam), record = useRecord();
  useScreen({ line: 'Progress: trend, misses a test by topic, pace and scores', label: 'Progress' });
  return <Loaded of={data}>{(d) => <Loaded of={record}>{(r) => <Ready d={d} r={r} reload={data.reload} />}</Loaded>}</Loaded>;
}

function Ready({ d, r, reload }: { d: ProgressData; r: RecordData; reload: () => void }) {
  const sections = r.exam.sections, [section, setSection] = useState('all'), { open, sheet } = useBehind();
  // An older history brought in from another site would open on an empty page, so it opens on all of it.
  const usual = r.answers.length && !r.answers.some((a) => a.day > plus(r.today, -45)) ? 'all' : '45';
  const [period, setPeriod] = useState(usual), [level, setLevel] = useState('all'), [timing, setTiming] = useState('all');
  const wide = r.answers.filter((a) => (section === 'all' || a.section === section) && (level === 'all' || String(a.level) === level) && (timing === 'all' || a.timed === (timing === 'timed')));
  const mine = period === 'all' ? wide : wide.filter((a) => a.day > plus(r.today, -Number(period)));
  const levels = [...new Set(r.answers.map((a) => a.level))].filter((x): x is number => x !== null).sort(), narrowed = section !== 'all' || period !== usual || level !== 'all' || timing !== 'all';
  useEffect(() => { if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView(); }, []);
  if (!d.answered && !d.scores.length) {
    return (
      <Page title="Progress" lede={`${d.need ? `Answer ${count(d.need, 'question')}` : 'Answer some questions'} and this shows what costs you points.`}>
        <div className="actions near-head">{anyNew(r.d.new) && <LinkButton to="/" look="primary">Start today’s set</LinkButton>}<LinkButton to="/sources#record" look={anyNew(r.d.new) ? 'quiet' : 'primary'}>Bring results from another site</LinkButton></div>
        <OnTheTest exam={r.exam} title="Where the points are" />
        <Scores scores={d.scores} reload={reload} />
      </Page>
    );
  }
  return (
    <Page title="Progress" lede="Pick any bar or dot to see those questions.">
      <Stand d={d} r={r} />
      {d.answered > 0 && <>
        <div className="cut">
          {sections.length > 1 && <Segmented label="Section" value={section} onChange={setSection} options={[{ id: 'all', name: 'Whole test' }, ...sections.map((s) => ({ id: s.id, name: s.short }))]} />}
          <Pick label="Period" value={period} onChange={setPeriod} options={[['45', 'Last 45 days'], ['28', 'Last 4 weeks'], ['7', 'Last 7 days'], ['all', 'All time']]} />
          {levels.length > 1 && <Pick label="Difficulty" value={level} onChange={setLevel} options={[['all', 'Every difficulty'], ...levels.map((x): [string, string] => [String(x), LEVELS[x] ?? `Level ${x}`])]} />}
          <Pick label="Timing" value={timing} onChange={setTiming} options={[['all', 'Timed and untimed'], ['timed', 'Timed only'], ['untimed', 'Untimed only']]} />
          {narrowed && <Button look="ghost" onClick={() => { setSection('all'); setPeriod(usual); setLevel('all'); setTiming('all'); }}>Reset</Button>}
        </div>
        <Totals mine={mine} open={open} />
        {!narrowed && <StandsOut d={d} open={open} />}
        <Glance mine={mine} wide={wide} r={r} open={open} />
        <Points mine={mine} d={d} r={r} section={section} open={open} />
        <Weeks mine={wide} r={r} open={open} />
        <Time mine={mine} d={d} r={r} open={open} />
      </>}
      <Scores scores={d.scores} reload={reload} path={<Path d={d} r={r} />} />
      {sheet}
    </Page>
  );
}

const LEVELS = ['', 'Easy', 'Medium', 'Hard', 'Hardest'];
const Pick = ({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (v: string) => void }) => <select className={`input${value === options[0]![0] ? '' : ' set'}`} aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>{options.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select>;

/** Totals for whatever is picked above. They roll to the new number, and each opens its questions. */
function Totals({ mine, open }: { mine: Answer[]; open: Open }) {
  const f = mine.filter((a) => a.first), right = f.filter((a) => a.right), missed = f.filter((a) => !a.right), times = f.flatMap((a) => (a.seconds ? [a.seconds] : [])).sort((a, b) => a - b), mid = times[Math.floor(times.length / 2)];
  const box = (text: string, what: string, l: Answer[], tone = '') => <button type="button" className={tone} disabled={!l.length} onClick={() => open({ title: what, lines: [count(l.length, 'question')], ids: l.map((a) => a.id) })}><b><Roll text={text} /></b><span>{what}<Icon name="down" /></span></button>;
  return <section className="totals num" aria-label="Totals for what is picked">{box(f.length.toLocaleString('en-US'), 'questions tried', f)}{box(f.length ? `${Math.round((100 * right.length) / f.length)}%` : '–', 'right on the first try', right)}{box(String(missed.length), 'missed', missed, 'bad')}{box(mid ? clock(mid) : '–', 'your middle time', f.filter((a) => a.seconds))}</section>;
}

/** Where I stand, and the way to test day. */
function Stand({ d, r }: { d: ProgressData; r: RecordData }) {
  const { state } = useApp(), goal = goalOf(state.profile?.goal), end = state.profile?.test_date ?? null;
  const pts = d.scores.filter((s) => s.total !== null).sort((a, b) => a.date.localeCompare(b.date)), first = pts[0], last = pts.at(-1), needs = d.misses_a_test ? [] : (d.needs ?? []).filter((n) => n.need > 0);
  const left = end ? between(r.today, end) : null, gap = goal !== null && last ? goal - last.total! : null, gained = first && last && first !== last ? last.total! - first.total! : null;
  const ahead = left !== null && left > 0 ? Math.round((pace(r.answers, r.today) ?? 0) * left / 10) * 10 : 0;
  return (
    <section className="stand num" aria-label="Where you stand">
      {last && <div><b><Roll text={String(last.total)} /></b><strong>on your last official test</strong><span>{gap === null ? shortDay(last.date) : gap > 0 ? `${gap} to go to ${goal}` : `Past your goal of ${goal}`}{gained !== null && gained !== 0 && `, ${gained > 0 ? 'up' : 'down'} ${Math.abs(gained)} since ${shortDay(first!.date)}`}</span></div>}
      {d.misses_a_test ? <div><b><Roll text={tenth(d.misses_a_test.mid)} /></b><strong>likely misses a test</strong><span>Range {tenth(d.misses_a_test.low)} to {tenth(d.misses_a_test.high)}, from {basis(d)}. The real test can differ by more.</span></div>
        : <div className="stand-say"><strong>Not enough yet for an estimate</strong><span>{needs.length ? `${needs.map((n) => `${n.need} more ${n.name}`).join(' and ')} to go.` : `${count(d.need, 'more answer')} to go.`}</span>{needs[0] && <Fill n={needs[0]} exam={r.exam} />}</div>}
      {left !== null && left > 0 && <div><b><Roll text={String(left)} /></b><strong>{left === 1 ? 'day' : 'days'} to test day</strong><span>{shortDay(end!)}{ahead >= 20 && `. About ${ahead} more answers at your pace`}</span></div>}
      {!last && <div className="stand-say"><strong>No official score yet</strong><span>One full official test shows how far your goal is. <Link href="/sources">{official(r.exam).all}</Link></span></div>}
    </section>
  );
}

/** Official scores on the way to test day. Nothing before the first one. */
function Path({ d, r }: { d: ProgressData; r: RecordData }) {
  const { state } = useApp(), goal = goalOf(state.profile?.goal), end = state.profile?.test_date ?? null, day = (x: string) => between('2020-01-01', x);
  const pts = d.scores.filter((s) => s.total !== null).sort((a, b) => a.date.localeCompare(b.date)), first = pts[0], last = pts.at(-1);
  if (pts.length < 2) return null;
  return <div className="score-path num"><ScorePath goal={goal} today={day(r.today)} end={end ? day(end) : null} words={{ start: shortDay(first!.date), end: end && day(end) >= day(last!.date) ? `Test day, ${shortDay(end)}` : shortDay(r.today) }} scores={pts.map((s) => ({ id: s.id, day: day(s.date), total: s.total!, mark: { title: `${s.total}, ${s.name}`, lines: [fullDay(s.date), ...Object.entries(s.sections).map(([k, v]) => `${r.exam.sections.find((x) => x.id === k)?.short ?? k} ${v}`)] } }))} /></div>;
}

type Bar3 = { key: string; name: string; right: number; n: number; ids: string[] };
/** Share right, one bar each. Every bar on this page reads the same: green is right, the rest of the track is not. */
function Shares({ rows, enough, open }: { rows: Bar3[]; enough: number; open: Open }) {
  return <Plot label="Share right">{(_, hover) => <ul className="shares num">{rows.map((x) => { const p = x.n ? Math.round((100 * x.right) / x.n) : 0, few = x.n < enough; return (
    <li key={x.key}><button type="button" disabled={!x.n} {...hover({ title: x.name, lines: [x.n ? `${x.right} of ${x.n} right` : 'Nothing yet'] })} onClick={() => open({ title: x.name, lines: [`${x.right} of ${x.n} right`], ids: x.ids })}>
      <span>{x.name}</span><Meter right={few ? 0 : x.right} of={x.n} /><b>{!x.n ? '' : few ? <small>{x.n} so far</small> : <Roll text={`${p}%`} />}</b>
    </button></li>); })}</ul>}</Plot>;
}

const SAID = { up: 'Getting better.', down: 'Down lately.', flat: 'Holding steady.', thin: 'Too early to say.' };
/** What stands out in everything they have done, worked out by code. The tutor reads the misses behind it. */
function StandsOut({ d, open }: { d: ProgressData; open: Open }) {
  const ask = useAsk(), l = d.look, weak = l?.findings.filter((f) => f.weak) ?? [], strong = l?.findings.filter((f) => !f.weak) ?? [];
  if (!l || l.need) return null;
  return (
    <section className="spots" aria-labelledby="spots-h">
      <h2 id="spots-h">What stands out</h2>
      {weak.length ? <ol>{weak.slice(0, 4).map((f) => <li key={f.kind + f.what}>
        <p><strong>{TITLE[f.kind]?.(f.what) ?? f.what}</strong> <button type="button" className="link" onClick={() => open({ title: TITLE[f.kind]?.(f.what) ?? f.what, lines: [`${f.wrong} wrong of ${f.of}`], ids: f.ids })}>See the {count(f.wrong, 'miss', 'misses')}</button></p>
        <p>{f.says} About {count(Math.max(1, Math.round(f.extra_misses)), 'extra miss', 'extra misses')}.</p></li>)}</ol>
        : <p>Nothing is clearly worse than the rest. Your misses are spread about evenly over {count(l.answers, 'answer')}.</p>}
      {strong.length > 0 && <p className="muted">Better than your average: {strong.slice(0, 3).map((f) => (TITLE[f.kind]?.(f.what) ?? f.what)).join('; ')}.</p>}
      <p className="muted small">Compared {l.compared} ways with your own other answers. Only gaps too big to be luck are here.</p>
      {weak.length > 0 && !page && <div className="actions"><Button look="primary" onClick={() => ask(FIRST_LOOK)}>Go through them with the tutor</Button></div>}
    </section>
  );
}
const TITLE: Record<string, (w: string) => string> = { fast: (w) => `Quick answers in ${w}`, slow: (w) => `Questions you spend long on in ${w}`, clock: (w) => `${w} on the clock`, late: () => 'Late in a long sitting', after_miss: () => 'The question after a miss', trend: (w) => `${w}, lately` };
const FIRST_LOOK = 'Go through what stands out in my whole record. Start with the biggest one: read some of the misses behind it, tell me what they have in common, and check it with me before you save it. Then say what to practice first.';

/** Three small answers: lately, by difficulty, by time. */
function Glance({ mine, wide, r, open }: { wide: Answer[]; mine: Answer[]; r: RecordData; open: Open }) {
  const t = trend(wide, r.today), firsts = wide.filter((a) => a.first), now = firsts.filter((a) => a.day > plus(r.today, -28)), before = firsts.filter((a) => a.day > plus(r.today, -56) && a.day <= plus(r.today, -28));
  const bar = (key: string, name: string, l: Answer[]): Bar3 => ({ key, name, right: l.filter((a) => a.right).length, n: l.length, ids: l.map((a) => a.id) });
  const by = (k: Cut) => cut(mine, k).map((g) => ({ key: g.key, name: g.name, right: g.share.right, n: g.share.n, ids: g.ids }));
  return (
    <div className="glance">
      <section aria-labelledby="g-now"><h2 id="g-now">Right on the first try</h2><Shares enough={r.d.enough} open={open} rows={[bar('now', 'Last 4 weeks', now), bar('before', '4 weeks before', before)]} /><p><strong>{SAID[t.way]}</strong>{t.way === 'flat' && ' A gap this size can be luck.'}{t.way === 'thin' && ' It takes 20 first tries in each month.'}</p></section>
      <section aria-labelledby="g-level"><h2 id="g-level">By difficulty</h2>{mine.length > 0 && mine.every((a) => a.level === null) ? <p className="muted">The site these came from didn’t say how hard each one was.</p> : <><p className="muted small">Our estimate, not measured on real students yet.</p><Shares enough={r.d.enough} open={open} rows={by('level')} /></>}</section>
      <section aria-labelledby="g-time"><h2 id="g-time">By time spent</h2><Shares enough={r.d.enough} open={open} rows={by('time')} /><p>How long you took, against the section’s average.</p></section>
    </div>
  );
}

/** How much, and how well, each week. */
function Weeks({ mine, r, open }: { mine: Answer[]; r: RecordData; open: Open }) {
  const weeks = weeksOf(mine, r.today);
  if (!weeks.length) return null;
  return (
    <section aria-labelledby="weeks">
      <h2 id="weeks">Week by week</h2>
      <div className="weeks num">
        <div><h3>Questions answered</h3><Columns height={150} label="Questions answered each week" onOpen={open} cols={weeks.map((w) => { const s = share(w.all); return { key: w.start, label: shortDay(w.start), right: s.right, n: s.n, mark: { title: `Week of ${shortDay(w.start)}`, lines: [count(s.n, 'answer'), `${s.right} right`], ids: w.all.map((a) => a.id) } }; })} /><p className="muted small">The solid part is what you got right.</p></div>
        <div><h3>Right on the first try</h3><TrendLine enough={r.d.enough} onOpen={open} pts={weeks.map((w) => { const s = share(w.firsts), v = s.n ? s.right / s.n : 0; return { key: w.start, label: shortDay(w.start), right: s.right, n: s.n, low: v, high: v, mark: { title: `Week of ${shortDay(w.start)}`, lines: [`${rightOf(s)}, ${pct(s)}%`], ids: w.firsts.map((a) => a.id) } }; })} /></div>
      </div>
    </section>
  );
}

const FIRST = 8;
function Points({ mine: got, d, r, section, open }: { mine: Answer[]; d: ProgressData; r: RecordData; section: string; open: Open }) {
  const [whole, setWhole] = useState(false);
  const f = got.filter((a) => a.first), avg = f.length ? f.filter((a) => a.right).length / f.length : undefined, of = (t: TopicProgress) => f.filter((a) => a.type === t.scope), missed = (t: TopicProgress) => of(t).filter((a) => !a.right).length;
  const mine = d.topics.filter((t) => section === 'all' || t.section === section), known = mine.filter((t) => of(t).length).sort((a, b) => missed(b) - missed(a) || of(b).length - of(a).length), thin = mine.filter((t) => !of(t).length);
  const line = [...known, ...thin], some = whole || line.length <= FIRST + 2 ? line : line.slice(0, FIRST);
  return (
    <section id="points" aria-labelledby="points-h">
      <h2 id="points-h">Which questions you miss</h2>
      <div className="topics num">
        <p className="viz-key"><span>Most missed first. The bar is the share you got right.</span>{avg !== undefined && <span><u />your average, {Math.round(100 * avg)}%</span>}</p>
        <Plot label="Topics">{(_, hover) => <ul>{some.map((t) => <Topic key={t.scope} t={t} got={of(t)} avg={avg} hover={hover} r={r} open={open} />)}</ul>}</Plot>
      </div>
      {some.length < line.length && <p className="actions more"><Button look="ghost" onClick={() => setWhole(true)}>All {line.length} topics</Button><span className="muted small">{thin.length > 0 && `${thin.length} not tried in what is picked`}</span></p>}
      {d.rule && <p className="rule">{d.rule}</p>}
    </section>
  );
}

function Topic({ t, got, avg, hover, r, open: show }: { t: TopicProgress; got: Answer[]; avg?: number; hover: (m: Mark) => Record<string, unknown>; r: RecordData; open: Open }) {
  const [open, setOpen] = useState(false), ok = got.filter((a) => a.right).length, m = t.misses_a_test, all = r.all.filter((a) => a.type === t.scope && a.first), dated = all.filter((a) => !a.undated);
  const subs = (r.exam.types.find((x) => x.id === t.scope)?.subtypes ?? []).map((u) => ({ ...u, mine: all.filter((a) => a.scope === `${t.scope}.${u.id}`) })).sort((a, b) => b.mine.filter((x) => !x.right).length - a.mine.filter((x) => !x.right).length || b.mine.length - a.mine.length);
  const untold = all.filter((a) => a.scope === t.scope).length, pace = t.pace && ` Your middle time here is ${clock(t.pace.yours)}. The section allows ${clock(t.pace.test)} a question on average, and some kinds take longer than others.`;
  return (
    <li className={open ? 'open' : undefined}>
      <button type="button" className="topic" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="topic-name">{t.name}<small>{r.exam.sections.find((s) => s.id === t.section)?.name}</small>{t.state === 'secure' && <em><Icon name="check" />Closed</em>}{t.state === 'due' && <em>Check again</em>}</span>
        <span className="topic-bar" {...hover({ title: t.name, lines: got.length ? [`${ok} of ${got.length} right on the first try`, ...(m ? [`Costs about ${tenth(m.mid)} a test, likely ${tenth(m.low)} to ${tenth(m.high)}`] : [])] : ['Not tried in what is picked'] })}><Meter right={ok} of={got.length} line={avg} /></span>
        <b className="topic-pct">{got.length ? <Roll text={`${Math.round((100 * ok) / got.length)}%`} /> : '–'}</b>
        <span className="topic-right">{got.length ? <><b>{got.length - ok} missed</b> of {got.length}</> : 'Not tried'}</span>
        <Icon name="down" />
      </button>
      {open && (
        <div className="topic-more">
          <p>{t.short ?? t.closes ?? (t.state === 'secure' ? 'Closed. It comes back in a while to check it held.' : '')}{pace}</p>
          {!!t.clock_misses && <p>{t.clock_misses === 1 ? 'One of these misses was' : `${t.clock_misses} of these misses were`} right without the clock, so {t.clock_misses === 1 ? 'it counts' : 'they count'} as a timing problem.</p>}
          {all.length > dated.length && <p className="muted">{count(all.length - dated.length, 'answer')} came without dates. They count towards this rate, not towards any day.</p>}
          {subs.length > 0 && <ul className="subs">{subs.map((u) => { const s = share(u.mine); return <li key={u.id}><Link href={`/practice/${t.scope}/${u.id}`}>{u.name}</Link><Meter right={s.right} of={s.n} />{s.n ? <button type="button" className="quiet-link" onClick={() => show({ title: u.name, lines: [rightOf(s)], ids: u.mine.map((a) => a.id) })}>{s.right} of {s.n}</button> : <span className="muted">Not tried</span>}</li>; })}{all.length > 0 && untold > 0 && <li><span className="muted">No sub-topic on record</span><span /><span className="muted">{untold}</span></li>}</ul>}
          <div className="actions"><LinkButton to={`/practice/${t.scope}`}>Open topic</LinkButton>{t.open_misses > 0 && <LinkButton to={`/review?scope=${encodeURIComponent(t.scope)}`} look="ghost">{count(t.open_misses, 'miss', 'misses')} still open</LinkButton>}</div>
        </div>
      )}
    </li>
  );
}

function Time({ mine: ever, d, r, open }: { mine: Answer[]; d: ProgressData; r: RecordData; open: Open }) {
  const mine = ever, all = spots(mine, r.exam, r.d.enough), f = share(mine.filter((a) => a.first && a.pace !== null));
  const cost = (t: string) => d.topics.find((x) => x.scope === t)?.misses_a_test?.mid ?? 0, dots = [...all].sort((a, b) => cost(b.type) - cost(a.type)), names = (k: string) => all.filter((s) => s.kind === k).map((s) => s.name);
  const says = [['low', 'Below your own average:', 'Start here'], ['long', 'Mostly right, over the section’s average time:', 'Some kinds take longer, so this matters only if you run out of time in a timed section']] as const;
  return (
    <section aria-labelledby="time">
      <h2 id="time">Rushed or stuck?</h2>
      <div className="time">
        <div>
          {all.length > 0 ? <>
            <TimeMap avg={f.n ? f.right / f.n : .5} onOpen={open} dots={dots.map((s) => { const [low, high] = range(s.share); return { key: s.type, name: s.name, tone: 0, x: s.pace, y: s.share.right / s.share.n, size: cost(s.type), few: s.kind === 'thin', mark: { title: s.name, lines: [`${rightOf(s.share)}, likely ${Math.round(low * 100)} to ${Math.round(high * 100)}%`, `${Math.round(s.pace * 100)}% of the section’s average time`], ids: s.ids } }; })} />
            <p className="viz-key"><span>Bigger costs more. Dashed: the section’s average time a question, and your own share right.</span></p>
          </> : <p className="muted">Topics show here after 5 answers with a time.</p>}
        </div>
      </div>
      <ul className="time-says">{says.map(([k, what, why]) => names(k).length > 0 && <li key={k}><strong>{what}</strong> {names(k).join(', ')}.<span className="muted"> {why}.</span></li>)}</ul>
    </section>
  );
}

/** The answers the estimate still waits for: one tap starts exactly those. */
function Fill({ n, exam }: { n: NonNullable<ProgressData['needs']>[number]; exam: RecordData['exam'] }) {
  const [, go] = useLocation();
  const { run, busy, error } = useAct();
  const request = useRef(once()), deal = Math.min(n.need, n.left);
  return (
    <div className="actions fill">
      {deal > 0 ? <Button look="primary" disabled={busy} onClick={() => run(async () => { const s = await api.startSet({ intent: 'new', scope: n.section, n: deal, request: request.current }); go(s.id ? `/set/${s.id}` : '/practice'); })}>Start {deal} {n.name}</Button> : <LinkButton to="/sources" look="primary">{official(exam).get}</LinkButton>}
      {error !== undefined && <Problem error={error} />}
    </div>
  );
}

function Scores({ scores, reload, path }: { scores: Score[]; reload: () => void; path?: ReactNode }) {
  const [adding, setAdding] = useState(false);
  const { run, error } = useAct();
  const { state } = useApp();
  const name = (id: string) => state.exam?.sections.find((s) => s.id === id)?.short ?? id;
  return (
    <section id="scores">
      <div className="head"><h2>Official scores</h2><Button look="ghost" onClick={() => setAdding(true)}>Add a score</Button></div>
      {path}
      <p className="muted">{scores.length === 0 && 'From a full official practice test or the real one. '}A section you retake here keeps its first score.</p>
      {error !== undefined && <Problem error={error} />}
      {scores.length > 0 && (
        <ul className="scores num">{[...scores].sort((a, b) => b.date.localeCompare(a.date)).map((s) => (
          <li key={s.id}>
            <span><strong>{s.total ?? ''}</strong> {s.name}<span className="muted">{[fullDay(s.date), ...Object.entries(s.sections).map(([k, v]) => `${name(k)} ${v}`)].join(', ')}</span></span>
            <button type="button" className="sheet-x" aria-label={`Remove ${s.name}`} onClick={() => run(async () => { await api.dropScore(s.id); reload(); })}><Icon name="close" /></button>
          </li>
        ))}</ul>
      )}
      {adding && <AddScore onClose={() => setAdding(false)} done={() => { setAdding(false); reload(); }} />}
    </section>
  );
}

function AddScore({ onClose, done }: { onClose: () => void; done: () => void }) {
  const { state } = useApp();
  const { run, busy, error } = useAct();
  const save = (f: FormData) => run(async () => {
    const n = (k: string) => { const v = String(f.get(k) ?? '').trim(); return v === '' ? undefined : Number(v); };
    const sections = Object.fromEntries(state.exam!.sections.map((s) => [s.id, n(`s:${s.id}`)]).filter(([, v]) => v !== undefined)) as Record<string, number>;
    await api.addScore({ name: String(f.get('name')).trim(), date: String(f.get('date')), total: n('total'), sections });
    done();
  });
  return (
    <Sheet title="Add an official score" onClose={onClose}>
      <form className="form" onSubmit={(e) => { e.preventDefault(); void save(new FormData(e.currentTarget)); }}>
        <Field label="Test"><input className="input" name="name" required autoFocus placeholder="Practice Test 2" /></Field>
        <Field label="Date"><input className="input" type="date" name="date" required max={state.today} defaultValue={state.today} /></Field>
        <Field label="Total score"><input className="input num" type="number" step="any" name="total" required inputMode="decimal" /></Field>
        {(state.exam?.sections.length ?? 0) > 1 && <div className="form-row">{state.exam!.sections.map((s) => <Field key={s.id} label={`${s.short}, if you have it`}><input className="input num" type="number" step="any" name={`s:${s.id}`} inputMode="decimal" /></Field>)}</div>}
        {error !== undefined && <Problem error={error} />}
        <div className="actions"><Button type="submit" look="primary" disabled={busy}>Save</Button></div>
      </form>
    </Sheet>
  );
}
