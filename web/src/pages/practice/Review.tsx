/* Misses, and what moves each one on: redo it, prove it on a new one like it, fixed. Grouped by why, topic or week, so a pattern is one row and not a scroll. */
import { page } from '../../here';
import './practice.css';
import './review.css';
import { useMemo, useRef, useState } from 'react';
import { Link, useLocation, useSearch } from 'wouter';
import { api, once } from '../../api/client';
import type { Miss, MissRow, NamedAnswer } from '../../api/types';
import { useApp, useAsk, useScreen } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Button, LinkButton, Loaded, Page, Problem, Segmented, useAct, useLoad } from '../../ui';
import { Pile, Plot, Roll, type Mark } from '../../ui/charts';
import { count, shortDay } from '../../ui/format';
import { BubbleSheet } from '../../ui/BubbleSheet';
import { FigureView, Rich } from '../../ui/Rich';
import { OnTheTest, titleOf, useBehind, useRecord, type RecordData } from '../home/Behind';
import { anyNew, flow, monday, official, plus, provable, proving, stationOf, typeOf, weeksOf, type Station } from '../home/facts';
import { ScopeOptions, scopeName } from '../home/scopes';
import { Answer, blankSlots } from './Answer';
import { Explain, Why } from './Explain';
import { clock, say, when } from './given';
import { StartNote, useStart } from './start';
import { PassageView } from './Text';

/** The list, or one miss when there is an id. */
export function Review({ id }: { id?: string }) { return id ? <One key={id} id={id} /> : <List />; }

const STATIONS: { id: Station; name: string; what: string }[] = [
  { id: 'resting', name: 'Just missed', what: 'Each comes back two days later, once it is not fresh.' }, { id: 'redo', name: 'Ready to redo', what: 'Answer the same question again, without the key.' },
  { id: 'prove', name: 'Try a new one', what: 'You got the redo right. Now get a new one like it right.' }, { id: 'closed', name: 'Fixed', what: 'You got a new one right on a later day.' }];
/** Not a step on the way: there is nothing to redo, only the clock to beat. Shown when there are any. */
const CLOCK = { id: 'clock' as const, name: 'Right without the clock', what: 'You missed these in a timed section, then got them right in blind review. Each is fixed when you get a new one like it right on the clock.' };
type By = 'why' | 'topic' | 'week';
type Row = MissRow & { at: Station };

/** New questions on the ideas behind these misses: the only thing that closes one. */
function useProve() {
  const act = useAct(), [, go] = useLocation(), [none, setNone] = useState(false), request = useRef(once());
  const prove = (ids: string[], n: number) => act.run(async () => { const s = await api.prove({ ids, n, request: request.current }); if (s.id) go(`/set/${s.id}`); else { setNone(true); request.current = once(); } });
  return { ...act, prove, none };
}
const More = () => <Link href="/sources">{official(useApp().state.exam).one}</Link>;
/** Why the button offers fewer than there are to prove. */
const Stuck = ({ n, today }: { n: number; today: number }) => <>
  {today > 0 && <p className="muted">{today} missed today can be proved from tomorrow.</p>}
  {n > 0 && <p className="muted">{n} of them {n === 1 ? 'has' : 'have'} no new question left here. <More /> has more.</p>}</>;
const Told = ({ p }: { p: ReturnType<typeof useProve> }) => <>{p.error !== undefined && <Problem error={p.error} />}{p.none && <p className="note" role="status">No new questions on this are left here. <More /> has more.</p>}</>;

function List() {
  const data = useRecord();
  return <Loaded of={data}>{(r) => <Listed r={r} />}</Loaded>;
}
function Listed({ r }: { r: RecordData }) {
  const q = new URLSearchParams(useSearch()), scope = q.get('scope') ?? '', why = q.get('why');
  const [, go] = useLocation(), s = useStart(), p = useProve(), { open, sheet } = useBehind(), [show, setShow] = useState<Station>(), [by, setBy] = useState<By>('why'), [every, setEvery] = useState(false);
  const here = (m: { scope: string }) => !scope || m.scope === scope || m.scope.startsWith(`${scope}.`) || typeOf(r.exam, m.scope)?.section === scope;
  const rows: Row[] = useMemo(() => r.d.misses.filter(here).map((m) => ({ ...m, at: stationOf(m) })), [r, scope]);
  const n = (x: Station) => rows.filter((m) => m.at === x).length, ready = rows.filter((m) => m.redo), p2 = proving(rows, r.today), can = provable(p2.ready, r.d.new, r.exam), held = rows.filter((m) => m.set && m.at !== 'closed'), on = show ? rows.filter((m) => m.at === show) : rows;
  const groups = useMemo(() => group(on, by, r), [on, by, r]), first = !r.d.misses.length;
  useScreen({ line: `Review: ${n('redo')} misses to redo, ${n('prove')} to prove, ${n('closed')} fixed`, label: 'Review' });
  if (first) return (
    <Page title="Review" lede="Every question you miss comes here, and leaves when it is fixed.">
      <ol className="rv-how">{([['Miss one', 'It rests two days, so you cannot answer from memory.'], ['Redo it', 'Cold, with the old answer hidden.'], ['Prove it', 'Get a different question on the same idea right, on a later day.']] as const).map(([a, b]) => <li key={a}><strong>{a}</strong><span>{b}</span></li>)}</ol>
      <div className="actions">{anyNew(r.d.new) && <LinkButton to="/" look="primary">Start today’s set</LinkButton>}<LinkButton to="/sources" look={anyNew(r.d.new) ? 'quiet' : 'primary'}>Bring misses in</LinkButton></div>
      {!r.all.length && <OnTheTest exam={r.exam} title="Pick somewhere to start" />}
    </Page>
  );
  const redo = Math.min(10, ready.length), next = Math.min(10, can), slow = rows.filter((m) => m.at === 'clock'), timed = most(slow.map((m) => typeOf(r.exam, m.scope)?.section)), weeks = flow(r.answers.filter(here), rows, weeksOf(r.answers, r.today, 12));
  return (
    <Page title="Review">
      <section className="rv-top" aria-label="Where your misses stand">
        <div className="rv-line num" role="group" aria-label="Show">{STATIONS.map((x) => (
          <button key={x.id} type="button" className={`rv-at ${x.id}`} aria-pressed={show === x.id} onClick={() => setShow(show === x.id ? undefined : x.id)}>
            <b><Roll text={String(n(x.id))} /></b><strong>{x.name}</strong><span>{x.what}</span></button>
        ))}</div>
        {slow.length > 0 && <button type="button" className="rv-at rv-clock num" aria-pressed={show === 'clock'} onClick={() => setShow(show === 'clock' ? undefined : 'clock')}><b><Roll text={String(slow.length)} /></b><span><strong>{CLOCK.name}</strong>{CLOCK.what}</span></button>}
        <div className="actions">
          {redo > 0 && <Button look="primary" disabled={s.busy} onClick={() => s.set({ intent: 'redo', scope: scope || undefined, n: redo })}>Redo {redo}</Button>}
          {next > 0 && <Button look={redo ? 'quiet' : 'primary'} disabled={p.busy} onClick={() => p.prove(p2.ready.map((m) => m.id), next)}>{next === 1 ? 'Try a new one like it' : `Try ${next} new ones like them`}</Button>}
          {timed && <Button look={redo || next ? 'quiet' : 'primary'} disabled={s.busy} onClick={() => s.section({ section: timed })}>Timed {r.exam.sections.find((x) => x.id === timed)?.name}</Button>}
          {held.length > 0 && <LinkButton to={`/set/${held.at(-1)!.set}`} look={redo || next ? undefined : 'primary'}>Go on with {held.length} you started</LinkButton>}
          {!redo && !next && !held.length && !timed && (n('resting') || !n('prove')) && <p className="muted">{n('resting') ? 'Nothing is ready today. The resting ones come back on their own.' : rows.length ? (n('redo') ? 'Nothing here can be dealt now.' : 'Everything here is fixed.') : 'No misses here.'}</p>}
          {(scope || rows.length > 12) && <select className="input" aria-label="Topic" value={scope} onChange={(e) => go(e.target.value ? `/review?scope=${encodeURIComponent(e.target.value)}` : '/review', { replace: true })}><option value="">All topics</option>{r.exam.sections.map((x) => <option key={x.id} value={x.id}>All {x.short}</option>)}<ScopeOptions exam={r.exam} /></select>}
        </div>
        <Stuck n={p2.ready.length - can} today={p2.today.length} /><StartNote s={s} /><Told p={p} />
      </section>
      <Missed rows={on} show={show} />
      {rows.length > 0 && <section aria-labelledby="rv-g">
        <div className="head"><h2 id="rv-g">{show ? [...STATIONS, CLOCK].find((x) => x.id === show)!.name : by === 'why' ? 'Why you miss' : by === 'topic' ? 'Where you miss' : 'When you missed'}<small className="num">{show ? on.length : `${on.length - n('closed')} to fix, ${n('closed')} fixed`}</small></h2><Segmented label="Group by" value={by} onChange={setBy} options={[{ id: 'why', name: 'Why' }, { id: 'topic', name: 'Topic' }, { id: 'week', name: 'Week' }]} /></div>
        {on.length ? <Plot label="Misses by reason">{(_, hover) => <ul className="rv-groups num">{(every || groups.length <= MOST + 2 ? groups : groups.slice(0, MOST)).map((g) => <Group most={Math.max(...groups.map((x) => x.rows.length))} key={`${by}${g.key}`} g={g} r={r} start={by === 'why' && g.key === why} s={s} hover={hover} />)}</ul>}</Plot> : <p className="muted">None here.</p>}
        {groups.length > MOST + 2 && !every && <p className="actions more"><Button look="ghost" onClick={() => setEvery(true)}>All {groups.length}</Button></p>}
        <p className="viz-key"><span><i className="left" />still to fix</span><span><i className="fixed" />fixed</span><span>A longer bar is a bigger habit.</span></p>
      </section>}
      {weeks.length > 1 && <section aria-labelledby="rv-w"><h2 id="rv-w">Is the pile shrinking?</h2>
        <p className="muted">Misses still to fix at the end of each week. Down is good.</p>
        <Pile label="Misses still to fix at the end of each week" onOpen={open} pts={weeks.map((w) => { const end = plus(w.start, 6), left = rows.filter((m) => m.day <= end && !(m.closed_on && m.closed_on <= end)); return { key: w.start, label: shortDay(w.start), n: left.length, mark: { title: `Week of ${shortDay(w.start)}`, lines: [`${left.length} still to fix`, `${w.missed.length} new, ${w.closed.length} fixed that week`], ids: left.map((m) => m.id) } }; })} /></section>}
      {sheet}
    </Page>
  );
}

const SHEET = 24;
/** The misses as one sheet: one ready to redo is blank, since its old answer must stay hidden, and the rest show the pick against the right answer. */
function Missed({ rows, show }: { rows: Row[]; show?: Station }) {
  const [, go] = useLocation(), [all, setAll] = useState(false), order: Station[] = ['redo', 'resting', 'prove', 'clock', 'closed'];
  const list = useMemo(() => rows.filter((m) => m.at !== 'closed' || show === 'closed').sort((a, b) => order.indexOf(a.at) - order.indexOf(b.at) || +b.here - +a.here || b.day.localeCompare(a.day)), [rows, show]);
  const cut = list.slice(0, all ? 100 : SHEET), got = useLoad(async () => (cut.length ? (await api.named(cut.map((m) => m.id))).answers : []), cut.map((m) => m.id + m.at).join());
  if (!list.length || !got.data?.length) return null;
  const at = new Map(list.map((m) => [m.id, m.at])), hid = (s?: Station) => s === 'redo', letter = (x?: string | null) => (x && /^[A-H]$/.test(x) ? [x] : []), fill = (m: (typeof got.data & object)[number]) => (m.sheet?.answer.length || !m.logged ? m.sheet : { ...m.sheet!, given: letter(m.logged.given), answer: letter(m.logged.key) }),
    mine = got.data.filter((m) => hid(at.get(m.id)) || m.sheet?.said || fill(m)?.answer.length), bare = got.data.length - mine.length;
  if (!mine.length) return null;
  const part = (s: Station) => { const n = list.filter((m) => m.at === s).length; return <>{[...STATIONS, CLOCK].find((x) => x.id === s)!.name}, {n}<small>{hid(s) ? 'answers hidden' : ''}</small></>; };
  return (
    <section aria-label="Your misses on one sheet">
      <BubbleSheet title="Your misses" side="Pick a row to open it" named cols={mine.length > 16 ? 3 : mine.length > 7 ? 2 : 1} onRow={(i) => go(`/review/${mine[i]!.id}`)} rows={mine.map((m, i) => {
        const s = at.get(m.id)!, x = hid(s) ? m.sheet! : fill(m)!, given = hid(s) ? [] : x.given, answer = hid(s) ? [] : x.answer;
        return { key: m.id, name: m.topic_name, begins: m.playable ? titleOf(m) : placeOf(m), letters: x.letters.length || x.said ? x.letters : ['A', 'B', 'C', 'D', 'E'], given, answer, wrong: (!hid(s) && s !== 'clock' && !x.letters.length && !!x.said) || undefined, late: s === 'clock', part: i === 0 || at.get(mine[i - 1]!.id) !== s ? part(s) : undefined, said: hid(s) ? 'answer hidden until you redo it' : given.length ? `you picked ${given.join(' and ')}, the answer is ${answer.join(' and ')}` : (x.said ?? `the answer is ${answer.join(' and ')}`) };
      })} />
      {bare > 0 && <p className="muted small" style={{ marginTop: 10 }}>{bare} more came from another site without {bare === 1 ? 'its letter' : 'their letters'}, so {bare === 1 ? 'it is' : 'they are'} only in the list below.</p>}
      {list.length > SHEET && !all && <p className="actions" style={{ marginTop: 12 }}><Button look="ghost" onClick={() => setAll(true)}>Show all {Math.min(100, list.length)}</Button></p>}
    </section>
  );
}

const MOST = 6;
interface Grouped { key: string; name: string; text?: string; rows: Row[]; to?: string }
function group(rows: Row[], by: By, r: RecordData): Grouped[] {
  const out = new Map<string, Row[]>(), loose = new Set(r.all.filter((a) => a.undated).map((a) => a.id));
  for (const m of rows) { const k = by === 'why' ? (m.cause ?? (m.at === 'clock' ? 'clock' : '')) : by === 'topic' ? (typeOf(r.exam, m.scope)?.id ?? m.scope) : loose.has(m.id) ? '' : monday(m.day); out.set(k, [...(out.get(k) ?? []), m]); }
  const all = [...out].map(([key, rows]): Grouped => {
    if (by === 'topic') return { key, rows, name: scopeName(r.exam, key), to: `/practice/${key}` };
    if (by === 'week') return { key, rows, name: key ? `Week of ${shortDay(key)}` : 'No date' };
    const c = r.exam.causes.find((x) => x.id === key);
    return { key, rows, name: c?.label ?? (key === 'clock' ? CLOCK.name : key === '' ? 'No reason yet' : key === 'unsure' ? 'Could not tell' : key.replace(/^OTHER:/, '')), text: c?.description ?? (key === 'clock' ? CLOCK.what : key === '' ? 'Say why you missed each one, and the pattern shows.' : undefined) };
  });
  return all.sort((a, b) => (by === 'week' ? b.key.localeCompare(a.key) : +(a.key === '' || a.key === 'unsure') - +(b.key === '' || b.key === 'unsure') || opens(b.rows) - opens(a.rows) || b.rows.length - a.rows.length));
}
/** The section most of them are in. */
const most = (ids: (string | undefined)[]) => { const n = new Map<string, number>(); for (const i of ids) if (i) n.set(i, (n.get(i) ?? 0) + 1); return [...n].sort((a, b) => b[1] - a[1])[0]?.[0]; };
const opens = (rows: Row[]) => rows.filter((m) => m.at !== 'closed').length;
const TONE = { redo: 'bad', prove: 'half', resting: 'rest', clock: 'half', closed: 'good' } as const, ORDER: Station[] = ['redo', 'prove', 'clock', 'resting', 'closed'];

/** One pattern: closed it is one bar, how often it happened and how much of it is fixed, open it is what to do about it and the questions. */
function Group({ g, r, start, s, most, hover }: { most: number; hover: (m: Mark) => Record<string, unknown>; g: Grouped; r: RecordData; start: boolean; s: ReturnType<typeof useStart> }) {
  const [open, setOpen] = useState(start), [n, setN] = useState(8), ask = useAsk(), p = useProve();
  const rows = [...g.rows].sort((a, b) => ORDER.indexOf(a.at) - ORDER.indexOf(b.at) || b.day.localeCompare(a.day)), ready = rows.filter((m) => m.redo).slice(0, 10), { ready: prove, today } = proving(rows, r.today), all = provable(prove, r.d.new, r.exam), can = Math.min(10, all);
  const got = useLoad(async () => (open ? (await api.named(rows.slice(0, n).map((m) => m.id))).answers : []), `${open}${n}${rows.map((m) => m.id + m.at).join()}`);
  return (
    <li>
      <button type="button" className="rv-g" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="rv-name">{g.name}</span>
        <span className="rv-bar" {...hover({ title: g.name, lines: [`Missed ${count(g.rows.length, 'time')}`, `${opens(g.rows)} still to fix, ${g.rows.length - opens(g.rows)} fixed`] })}><span style={{ width: `${(100 * g.rows.length) / most}%` }}><i className="left" style={{ flexGrow: opens(g.rows) }} /><i className="fixed" style={{ flexGrow: g.rows.length - opens(g.rows) }} /></span></span>
        <b>{opens(g.rows) ? <>{opens(g.rows)} <small>to fix</small></> : <small>all fixed</small>}</b><Icon name="down" />
      </button>
      {open && <div className="rv-open">
        {g.text && <p>{g.text}</p>}
        <div className="actions">
          {ready.length > 0 && <Button disabled={s.busy} onClick={() => s.set({ intent: 'pick', ids: ready.map((m) => m.question_id) })}>Redo {ready.length}</Button>}
          {can > 0 && <Button disabled={p.busy} onClick={() => p.prove(prove.map((m) => m.id), can)}>{can === 1 ? 'Try a new one like it' : `Try ${can} new ones like them`}</Button>}
          {!page && g.key && g.key !== 'clock' && !g.to && g.text && <Button look="ghost" onClick={() => ask(`I keep missing questions this way: ${g.name}. Ask me about one of them and help me find what to do differently.`)}>Work on it with the tutor</Button>}
          {g.to && <LinkButton to={g.to} look="ghost">Open topic</LinkButton>}
        </div>
        <Stuck n={prove.length - all} today={today.length} /><Told p={p} />
        {got.error !== undefined && <Problem error={got.error} retry={got.reload} />}
        <ul className="rv-list">{got.data?.map((m) => <Item key={m.id} m={m} r={r} />)}</ul>
        {rows.length > n && <Button look="ghost" onClick={() => setN(Math.min(100, rows.length))}>{n >= 100 ? `The first 100 of ${rows.length}` : `Show ${Math.min(100, rows.length) - n} more`}</Button>}
      </div>}
    </li>
  );
}
function Item({ m, r }: { m: NamedAnswer; r: RecordData }) {
  const act = useAct(), sid = typeOf(r.exam, m.scope)?.section ?? '', row = r.d.misses.find((x) => x.id === m.id), at = row && stationOf(row);
  const next = at === 'resting' && m.due_at ? `back ${when(m.due_at)}` : at === 'closed' && m.closed_at ? `fixed ${when(m.closed_at)}` : at === 'clock' ? 'right without the clock' : at === 'prove' ? (m.playable ? 'redone right' : 'on your prep site') : '';
  return (
    <li><i className={`sq ${at ? TONE[at] : ''}`} aria-hidden="true" />
      <Link href={`/review/${m.id}`} className="rv-row"><span className="rv-title">{m.playable ? titleOf(m) : placeOf(m)}</span><span className="row-meta">{[m.topic_name, m.logged && pickOf(m), `missed ${m.times > 1 ? `${m.times} times, last ` : ''}${when(m.missed_at)}`, next].filter(Boolean).join(' · ')}</span></Link>
      {!m.cause && <select className="input" aria-label="Why you missed it" value="" disabled={act.busy} onChange={(e) => act.run(async () => { await api.saveMiss(m.id, { cause: e.target.value }); r.reload(); })}><option value="">Why?</option>{r.exam.causes.filter((c) => c.sections.includes(sid)).map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}<option value="unsure">Cannot tell</option></select>}
      {act.error !== undefined && <Problem error={act.error} />}
    </li>
  );
}
/** "PrepTest 103, section 2, question 7". */
const placeOf = (m: Pick<Miss, 'logged' | 'topic_name'>): string => {
  const l = m.logged;
  const parts = [l?.test, l?.section && `section ${l.section.replace(/^section\s+/i, '')}`, l?.number && `question ${l.number.replace(/^(q(uestion)?)\s*#?/i, '')}`].filter(Boolean).join(', ');
  return parts ? parts.charAt(0).toUpperCase() + parts.slice(1) : l?.site ?? m.topic_name;
};
/** "You picked A, the answer is D, 1:48". */
const pickOf = (m: Pick<Miss, 'logged' | 'topic_name'>): string => [m.logged?.given && `you picked ${m.logged.given}`, m.logged?.key && `the answer is ${m.logged.key}`, m.logged?.seconds && clock(m.logged.seconds)].filter(Boolean).join(', ');

function One({ id }: { id: string }) {
  const data = useLoad(() => api.miss(id), id);
  return <Loaded of={data}>{(d) => <Shown d={d} reload={data.reload} />}</Loaded>;
}
function Shown({ d: { miss: m, page: p }, reload }: { d: Awaited<ReturnType<typeof api.miss>>; reload: () => void }) {
  const q0 = p.question;
  const s = useStart(), ask = useAsk(), [, go] = useLocation(), note = useAct(), prove = useProve(), { exam } = useApp().state, none = exam?.status === 'outline', toProve = !none && (m.state === 'prove' || (!m.playable && m.state !== 'closed')), slow = !none && m.state === 'clock', sect = exam?.sections.find((x) => x.id === q0.section);
  const [text, setText] = useState(m.note ?? '');
  const q = q0, given = p.history.find((h) => h.answer_id === m.id)?.given ?? null;
  useScreen({ line: `A missed question, ${q.topic_name}, ${p.reveal ? 'key shown' : 'key hidden until it is redone'}`, label: q.topic_name, question_id: q.id, checked: p.reveal ? 'wrong' : undefined });
  return (
    <Page title={m.playable ? q.topic_name : placeOf(m)} lede={<span className="num">{!m.playable && `${q.topic_name}. `}{m.logged && pickOf(m) && `${pickOf(m).replace(/^./, (c) => c.toUpperCase())}. `}Missed {m.times > 1 ? `${m.times} times, last ` : ''}{when(m.missed_at)}{m.state === 'resting' && m.due_at ? `. Back ${when(m.due_at)}` : m.state === 'closed' ? '. Fixed' : m.state === 'prove' ? '. Redone right. A new one like it closes it' : slow ? '. Right without the clock. A new one like it, right on the clock, closes it' : ''}.</span>}>
      <div className="actions near">
        {m.playable && m.state === 'due' && <Button look="primary" disabled={s.busy} onClick={() => s.set({ intent: 'pick', ids: [q.id] })}>Redo it now</Button>}
        {toProve && <Button look="primary" disabled={prove.busy} onClick={() => prove.prove([m.id], 1)}>Prove it on a new one</Button>}
        {slow && sect && <Button look="primary" disabled={s.busy} onClick={() => s.section({ section: sect.id })}>Timed {sect.name}</Button>}
        {none ? <LinkButton to="/sources" look="primary">{official(exam).get}</LinkButton> : <Button look={m.state === 'due' || toProve || slow ? 'quiet' : 'primary'} disabled={s.busy} onClick={() => s.like(q.id)}>One like this</Button>}
        {!m.playable && m.url && <LinkButton to={m.url}>Open it on the site</LinkButton>}
        <Button look="ghost" onClick={() => go('/review')}>All misses</Button>
      </div>
      <StartNote s={s} /><Told p={prove} />
      {m.playable && (
        <div className="rv-q">
          {q.passage && <details className="fold"><summary>Passage</summary><PassageView p={q.passage} marks={() => []} focus={q.focus} /></details>}
          <div className="prose"><Rich text={q.stem} slots={blankSlots(q, given)} /></div>
          {q.figure && <FigureView spec={q.figure} />}
          {p.reveal ? <Answer q={q} given={given} struck={[]} locked reveal={p.reveal} onGiven={() => {}} onStruck={() => {}} /> : <p className="muted">{p.hidden === 'redo_due' ? 'The answer and your old pick are hidden so the redo counts.' : 'The answer is hidden until you try it.'}</p>}
        </div>
      )}
      <div className="rv-two">
        <Why id={m.id} section={q.section} cause={m.cause} onSaved={reload} />
        <label className="field"><span>{m.playable ? 'What to do next time' : 'Your note'}</span><textarea className="input" rows={3} value={text} onChange={(e) => setText(e.target.value)} onBlur={() => { if (text.trim() !== (m.note ?? '')) void note.run(async () => { await api.saveMiss(m.id, { note: text.trim() || null }); reload(); }); }} />
          <small role="status">{note.busy ? 'Saving' : text.trim() && text.trim() === m.note ? 'Saved' : '\u00a0'}</small></label>
      </div>
      {note.error !== undefined && <Problem error={note.error} />}
      {m.playable && p.reveal && <Explain q={q} reveal={p.reveal} mine={given} onAsk={() => ask()} />}
      {m.playable && p.reveal && given !== null && <p className="muted small">You answered {say(q, given)}.</p>}
    </Page>
  );
}

/** One question already met, right or wrong: its text, the answer and when it was done. */
export function Question({ id }: { id: string }) {
  const data = useLoad(() => api.question(id), id), s = useStart(), ask = useAsk(), q = data.data?.question;
  useScreen({ line: q ? `A question they have done, ${q.topic_name}` : 'A question', label: q?.topic_name ?? 'Question', question_id: id, checked: data.data?.reveal ? (data.data.history.at(-1)?.correct ? 'right' : 'wrong') : undefined });
  return <Loaded of={data}>{({ question: q, reveal, history, hidden }) => {
    const last = history.at(-1), given = last?.given ?? null;
    return (
      <Page title={q.topic_name} lede={<span className="num">{history.map((h) => `${h.correct ? 'Right' : 'Missed'} ${when(h.at)}${h.seconds ? `, ${clock(h.seconds)}` : ''}${h.timed ? ', timed' : ''}`).join('. ')}</span>}>
        <div className="actions near"><Button look="primary" disabled={s.busy} onClick={() => s.like(q.id)}>One like this</Button><LinkButton to={`/practice/${q.type}`}>Open topic</LinkButton></div>
        <StartNote s={s} />
        <div className="rv-q">
          {q.passage && <details className="fold"><summary>Passage</summary><PassageView p={q.passage} marks={() => []} focus={q.focus} /></details>}
          <div className="prose"><Rich text={q.stem} slots={blankSlots(q, given)} /></div>
          {q.figure && <FigureView spec={q.figure} />}
          {reveal ? <Answer q={q} given={given} struck={[]} locked reveal={reveal} onGiven={() => {}} onStruck={() => {}} /> : <p className="muted">{hidden === 'redo_due' ? 'The answer is hidden until you redo it.' : 'The answer is hidden until you try it.'}</p>}
        </div>
        {reveal && <Explain q={q} reveal={reveal} mine={given} onAsk={() => ask()} />}
      </Page>
    );
  }}</Loaded>;
}
