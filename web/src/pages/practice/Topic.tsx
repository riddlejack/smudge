/* One topic, sub-topic or section: where you stand, every way to study it, and every question in it. */
import './practice.css';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'wouter';
import { api } from '../../api/client';
import type { QuestionState, TopicPage as Data } from '../../api/types';
import { useApp, useScreen } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Button, Fold, LinkButton, Loaded, Segmented, Sheet, useLoad } from '../../ui';
import { clock, count, shortDay } from '../../ui/format';
import { Rich } from '../../ui/Rich';
import { official } from '../home/facts';
import { QuestionLook } from './Look';
import { groupPage, pageOf, SIZES, slug, split, TopicRows, Unsorted, useSize, Ways, hasWays } from './parts';
import { StartNote, useStart, type Start } from './start';

export function TopicPage({ scope }: { scope: string }) {
  const data = useLoad(() => api.topic(scope), scope);
  return <Loaded of={data}>{(d) => <Ready d={d} />}</Loaded>;
}

/** A heading from the menus, such as Assumptions and gaps: where you stand across its topics, sets that mix them, and every question. */
export function GroupPage({ of, name }: { of: string; name: string }) {
  const data = useLoad(() => api.topic(of), of);
  return <Loaded of={data}>{(d) => {
    const found = split(d.topic.children, d.groups?.[of]).find(([g]) => slug(g) === name);
    return found ? <Group d={d} name={found[0]} list={found[1]} /> : <Ready d={d} />;
  }}</Loaded>;
}

function Group({ d, name, list }: { d: Data; name: string; list: Data['topic'][] }) {
  const s = useStart(), [size, setSize] = useSize(), [opened, setOpened] = useState<Set<string>>(new Set()), up = d.topic, scopes = list.map((x) => x.scope), n = Number(size);
  const sum = (f: 'new' | 'redo' | 'right' | 'answered') => list.reduce((k, x) => k + x[f], 0), fresh = sum('new'), redo = sum('redo'), right = sum('right'), answered = sum('answered'), what = up.scope === up.section ? 'topic' : 'kind';
  const start = (intent: 'new' | 'redo') => s.build({ scopes, levels: [], intent, n: Math.min(n, intent === 'new' ? fresh : redo), timed: false });
  useScreen({ line: `${name}: ${answered ? `${right} of ${answered} right the first time` : 'not tried yet'}, ${fresh} new`, label: name });
  useEffect(() => { document.title = name; }, [name]);
  return (
    <div className="page">
      <header className="page-head"><nav className="crumbs" aria-label="Where this is"><Link href="/practice">Practice</Link>{up.scope !== up.section && <Link href={pageOf(up.section)}>{d.section_name}</Link>}<Link href={pageOf(up.scope)}>{up.scope === up.section ? d.section_name : up.name}</Link></nav>
        <h1>{name}</h1><p className="tk-lede">{list.map((x) => x.name).join(', ')}. A set here mixes them, as the test does.</p></header>
      <div className="tk"><div className="pr-head">
        <div className="actions">
          {fresh > 0 && <Button look="primary" disabled={s.busy} onClick={() => start('new')}>Start {Math.min(n, fresh)} new, mixed</Button>}
          {redo > 0 && <Button disabled={s.busy} onClick={() => start('redo')}>Redo {redo > n ? `${n} of ${redo} misses` : count(redo, 'miss', 'misses')}</Button>}
        </div>
        <div className="actions"><span className="muted small">Questions in a set</span><Segmented label="Questions in a set" value={size} options={SIZES} onChange={setSize} /></div>
      </div><StartNote s={s} /></div>
      <section className="tk-stand" aria-label="Where you stand">
        <div className="tk-fig num"><strong>{answered ? `${Math.round((100 * right) / answered)}%` : 'New'}</strong><span>{answered ? `right the first time, ${right} of ${answered}` : 'Nothing answered here yet'}</span></div>
        <dl className="tk-facts num"><div><dt>New left</dt><dd>{fresh}</dd></div><div><dt>Misses to redo</dt><dd>{redo}</dd></div></dl>
      </section>
      <section aria-labelledby="k-subs"><div className="pr-sec"><h2 id="k-subs">{what === 'topic' ? 'Topics' : 'Kinds'}</h2></div><TopicRows topics={list} groups={d.groups} label={name} opened={opened} onOpen={(x) => setOpened((o) => { const v = new Set(o); v.has(x) ? v.delete(x) : v.add(x); return v; })} /></section>
      <Questions d={{ ...d, topic: { ...up, name, children: list }, questions: d.questions.filter((q) => scopes.some((x) => q.scope === x || q.scope.startsWith(`${x}.`))) }} busy={s.busy} onPick={(ids) => s.set({ intent: 'pick', ids, scope: up.scope })} />
    </div>
  );
}

type Q = Data['questions'][number];
type Show = 'all' | 'new' | 'missed' | 'right' | 'rest';
const SHOWN: Record<QuestionState, Show> = { new: 'new', open: 'rest', saved: 'rest', timed: 'rest', seen: 'rest', due: 'missed', missed: 'missed', right: 'right' };
const LEVELS = ['', 'Easy', 'Medium', 'Hard', 'Hardest'];
const SAID: Record<QuestionState, string> = { new: 'New', open: 'In an open set', saved: 'In a saved test', timed: 'Kept for a timed section', seen: 'Seen, not answered', due: 'Missed, ready to redo', missed: 'Missed, resting', right: 'Right' };
const PAGE = 25;

function Ready({ d }: { d: Data }) {
  const { topic: t } = d, s = useStart(), { exam } = useApp().state;
  const [size, setSize] = useSize(), n = Number(size), deal = Math.min(n, t.new);
  const [opened, setOpened] = useState<Set<string>>(new Set());
  const pct = t.answered ? Math.round((100 * t.right) / t.answered) : null;
  useScreen({ line: `${t.name}: ${t.answered ? `${t.right} of ${t.answered} right the first time` : 'not tried yet'}, ${t.new} new`, label: t.name });
  useEffect(() => { document.title = t.name; }, [t.name]);
  const isSection = t.scope === t.section, over = d.parent?.scope ?? t.section, group = isSection ? undefined : d.groups?.[over]?.find((g) => g.scopes.includes(t.scope));
  const top = (
    <nav className="crumbs" aria-label="Where this is"><Link href="/practice">Practice</Link>{!isSection && <Link href={pageOf(t.section)}>{d.section_name}</Link>}{d.parent && <Link href={pageOf(d.parent.scope)}>{d.parent.name}</Link>}{group && <Link href={groupPage(over, group.name)}>{group.name}</Link>}</nav>
  );
  return (
    <div className="page">
      <header className="page-head">{top}<h1>{t.name}</h1>{d.about && <div className="tk-lede"><Rich text={d.about} /></div>}</header>
      <div className="tk">
        <div className="pr-head">
          <div className="actions">
            {deal ? <Button look="primary" disabled={s.busy} onClick={() => s.set({ intent: 'new', scope: t.scope, n: deal })}>Start {deal} new</Button> : t.variant ? <Button look="primary" disabled={s.busy} onClick={() => s.set({ intent: 'variant', scope: t.scope, n: Math.min(n, t.variant) })}>{Math.min(n, t.variant)} with new numbers</Button> : t.make ? <Button look="primary" disabled={s.busy} onClick={() => s.make(t.scope, 5)}>Make 5 new ones</Button> : <LinkButton look="primary" to="/sources">{official(exam).get}</LinkButton>}
            {t.redo > 0 && <Button disabled={s.busy} onClick={() => s.set({ intent: 'redo', scope: t.scope, n: Math.min(n, t.redo) })}>Redo {t.redo > n ? `${n} of ${t.redo} misses` : count(t.redo, 'miss', 'misses')}</Button>}
            {isSection && (t.new > 0 || !!t.open) && <Button disabled={s.busy} onClick={() => s.section({ section: t.section })}>Timed section</Button>}
            {d.questions.length > 0 && <LinkButton to={`/practice/build?scope=${encodeURIComponent(t.scope)}`}>Build a set</LinkButton>}
          </div>
          {(d.questions.length > 0 || t.variant > 0) && <div className="actions"><span className="muted small">Questions in a set</span><Segmented label="Questions in a set" value={size} options={SIZES} onChange={setSize} /></div>}
        </div>
        <StartNote s={s} />
      </div>

      <section className="tk-stand" aria-label="Where you stand">
        <div className="tk-fig num"><strong>{pct === null ? 'New' : `${pct}%`}</strong><span>{pct === null ? 'Nothing answered here yet' : `right the first time, ${t.right} of ${t.answered}`}</span></div>
        <Trend looks={d.looks} />
        <dl className="tk-facts num">
          <div><dt>New left</dt><dd>{t.new}</dd></div>
          <div><dt>Misses to redo</dt><dd>{t.redo}</dd></div>
          <div><dt>Your pace</dt><dd>{d.pace ? <>{clock(d.pace.yours)} <small>section average {clock(d.pace.test)}</small></> : <small>After 5 answers</small>}</dd></div>
        </dl>
      </section>

      {hasWays(t) && <section aria-labelledby="k-ways"><div className="pr-sec"><h2 id="k-ways">Ways to study it</h2></div><Ways t={t} n={n} s={s} />{d.method.length > 0 && <Fold title="The method in short"><ol className="tk-method">{d.method.map((m) => <li key={m}>{m}</li>)}</ol></Fold>}</section>}

      {d.lessons.length > 0 && <Lessons d={d} s={s} />}

      {t.children.length > 0 && <section aria-labelledby="k-subs"><div className="pr-sec"><h2 id="k-subs">{isSection ? 'Topics' : 'Kinds'}</h2></div><TopicRows topics={t.children} groups={d.groups} of={t.scope} label={`Kinds of ${t.name}`} opened={opened} onOpen={(x) => setOpened((v) => { const w = new Set(v); if (!w.delete(x)) w.add(x); return w; })} />{!isSection && <Unsorted t={t} />}</section>}
      {d.siblings.length > 1 && <nav className="tk-sibs" aria-label={`Other kinds of ${d.parent!.name}`}>{d.siblings.map((x) => <Link key={x.scope} href={pageOf(x.scope)} aria-current={x.scope === t.scope ? 'page' : undefined}>{x.name}</Link>)}</nav>}

      {(d.traps.length > 0 || d.trap_cards.length > 0) && <section aria-labelledby="k-traps"><div className="pr-sec"><h2 id="k-traps">{d.traps.length ? 'What catches you here' : 'Traps to know'}</h2></div>
        {d.traps.length > 0 ? <ul className="tk-traps">{d.traps.map((x) => <li key={x.cause}><span>{x.label}</span><i style={{ width: `${(100 * x.n) / Math.max(5, d.traps[0]!.n)}%` }} /><b className="num">{x.n}</b></li>)}</ul>
          : <ul className="rows">{d.trap_cards.map((x) => <li key={x.front} className="tk-trap"><Rich text={x.front} /><Rich text={x.back} /></li>)}</ul>}
      </section>}

      {d.questions.length > 0 && <Questions d={d} busy={s.busy} onPick={(ids) => s.set({ intent: 'pick', ids, scope: t.scope })} />}
    </div>
  );
}

/** Every lesson in a topic: which are done, which is part way, and the one to take now. */
function Lessons({ d, s }: { d: Data; s: Start }) {
  const done = d.lessons.filter((x) => x.done_at).length;
  return (
    <section aria-labelledby="k-lessons"><div className="pr-sec"><h2 id="k-lessons">Lessons</h2><span className="muted small num">{done} of {d.lessons.length} done</span></div>
      <ul className="rows ls">{d.lessons.map((x) => (
        <li key={x.scope}><div className="row" data-done={!!x.done_at || undefined}>
          <i className="ls-tick" aria-hidden="true">{x.done_at && <Icon name="check" />}</i>
          <div className="row-main"><div className="row-title">{x.scope === d.topic.scope ? `${x.name}, the whole topic` : <Link href={pageOf(x.scope)}>{x.name}</Link>}{x.next && !x.done_at && <em>Next</em>}</div>
            <div className="row-meta num">{x.open ? `Part way, ${x.open.left} of ${x.open.total} left` : x.done_at ? `Done ${shortDay(x.done_at)}` : 'Not started'}</div></div>
          <Button look={x.done_at && !x.open ? 'ghost' : 'quiet'} disabled={s.busy} aria-label={`${x.open ? 'Continue' : x.done_at ? 'Take again' : 'Start'} the lesson on ${x.name}`} onClick={() => s.lesson(x.scope)}>{x.open ? 'Continue' : x.done_at ? 'Again' : 'Start'}</Button>
        </div></li>
      ))}</ul>
    </section>
  );
}

/** How often right over the last ten, answer by answer. */
function Trend({ looks }: { looks: Data['looks'] }) {
  const pts = useMemo(() => looks.map((_, i) => { const w = looks.slice(Math.max(0, i - 9), i + 1); return w.filter((x) => x.correct).length / w.length; }).slice(Math.min(9, Math.max(0, looks.length - 2))), [looks]);
  if (looks.length < 12) return <p className="tk-few muted small">{looks.length ? `Your trend shows here after ${12 - looks.length} more.` : 'Your trend shows here after 12 answers.'}</p>;
  const W = 520, H = 120, x = (i: number) => (i / (pts.length - 1)) * W, y = (v: number) => 8 + (1 - v) * (H - 16);
  const line = pts.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(''), end = pts[pts.length - 1]!, pct = Math.round(end * 100);
  return (
    <figure className="tk-trend"><svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={`Right over the last ten answers, from ${Math.round(pts[0]! * 100)}% to ${pct}%`}>
      {[0, .5, 1].map((v) => <line key={v} x1="0" x2={W} y1={y(v)} y2={y(v)} />)}
      <path className="area" d={`${line}L${W} ${H - 8}L0 ${H - 8}Z`} /><path className="line" d={line} />
    </svg><i style={{ top: y(end) }} /><figcaption className="num"><span>{shortDay(looks[0]!.at)}</span><span>Last 10: <b>{pct}%</b></span></figcaption></figure>
  );
}

const SORTS = { state: 'What to do next', recent: 'Newest answer', level: 'Easiest first', slow: 'Slowest first' } as const;
const RANK: Record<QuestionState, number> = { due: 0, missed: 1, seen: 2, new: 3, timed: 4, open: 5, saved: 6, right: 7 };
function Questions({ d, busy, onPick }: { d: Data; busy: boolean; onPick: (ids: string[]) => void }) {
  const [show, setShow] = useState<Show>('all'), [kind, setKind] = useState(''), [level, setLevel] = useState(0), [sort, setSort] = useState<keyof typeof SORTS>('state');
  const [size, setSize] = useState(PAGE), [look, setLook] = useState<Q | null>(null);
  const by = (f: Show) => d.questions.filter((q) => (f === 'all' || SHOWN[q.state] === f) && (!kind || q.scope === kind || q.scope.startsWith(`${kind}.`)) && (!level || q.level === level));
  const list = by(show).sort((a, b) => (sort === 'level' ? a.level - b.level : sort === 'recent' ? (b.at ?? '').localeCompare(a.at ?? '') : sort === 'slow' ? (b.seconds ?? 0) - (a.seconds ?? 0) : RANK[a.state] - RANK[b.state]) || a.id.localeCompare(b.id));
  const can = list.filter((q) => !['open', 'saved'].includes(q.state)).slice(0, 20), kinds = d.topic.children;
  const shows: { id: Show; name: string }[] = (([['all', 'All'], ['new', 'New'], ['missed', 'Missed'], ['right', 'Right'], ['rest', 'Set aside']] as const).map(([id, name]) => ({ id, name: `${name} ${by(id).length}` }))).filter((_, i) => i < 4 || d.questions.some((q) => SHOWN[q.state] === 'rest'));
  const pick = <T,>(f: (v: T) => void) => (v: T) => { f(v); setSize(PAGE); };
  return (
    <section aria-labelledby="k-all">
      <div className="pr-sec"><h2 id="k-all">Every question</h2>{can.length > 0 && <Button disabled={busy} onClick={() => onPick(can.map((q) => q.id))}>Do {can.length === 1 ? 'this one' : `the first ${can.length}`}</Button>}</div>
      <div className="tk-filter"><Segmented label="Show" value={show} options={shows} onChange={pick(setShow)} />
        {kinds.length > 0 && <select className="input" aria-label="Kind" value={kind} onChange={(e) => pick(setKind)(e.target.value)}><option value="">Every kind</option>{kinds.map((k) => <option key={k.scope} value={k.scope}>{k.name}</option>)}</select>}
        <select className="input" aria-label="Level" value={level} onChange={(e) => pick(setLevel)(Number(e.target.value))}><option value={0}>Every level</option>{[1, 2, 3, 4].map((l) => <option key={l} value={l}>{LEVELS[l]}</option>)}</select>
        <select className="input" aria-label="Sort" value={sort} onChange={(e) => setSort(e.target.value as keyof typeof SORTS)}>{Object.entries(SORTS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
      </div>
      {!list.length ? <p className="muted">None like that here.</p> : <ul className="qs">{list.slice(0, size).map((q) => (
        <li key={q.id}><button type="button" onClick={() => (q.title ? setLook(q) : q.state === 'new' || q.state === 'timed' ? onPick([q.id]) : undefined)} disabled={busy || (!q.title && !['new', 'timed'].includes(q.state))}>
          <i data-st={SHOWN[q.state]} aria-hidden="true" />
          <span className="qs-main">{q.title ? <Rich text={q.title} /> : <b>{kinds.length ? q.name : `${LEVELS[q.level]} one`}</b>}<small>{kinds.length && q.title ? `${q.name}, ${LEVELS[q.level]!.toLowerCase()}` : kinds.length || q.title ? LEVELS[q.level] : ''}{q.official ? ', official' : ''}</small></span>
          <span className="qs-state num">{SAID[q.state]}{q.helped ? ', with help' : ''}<small>{q.at ? `${shortDay(q.at)}${q.seconds ? `, ${clock(q.seconds)}` : ''}${q.timed ? ', timed' : ''}` : q.state === 'new' ? 'Hidden until you start it' : ''}</small></span>
        </button></li>
      ))}</ul>}
      {list.length > size && <div className="actions tk-more"><Button onClick={() => setSize(size + 50)}>Show {Math.min(50, list.length - size)} more</Button><span className="muted small num">{size} of {list.length}</span></div>}
      {look && <Sheet title={look.name} wide onClose={() => setLook(null)}><QuestionLook id={look.id} onRedo={() => onPick([look.id])} /></Sheet>}
    </section>
  );
}
