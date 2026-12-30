/* What the Practice page and a topic's page share: the list of topics, and the ways to study one. */
import { page } from '../../here';
import { useState, type ReactNode } from 'react';
import { Link } from 'wouter';
import { Icon, type IconName } from '../../shell/icons';
import { Button } from '../../ui';
import { Meter } from '../../ui/charts';
import { count, shortDay } from '../../ui/format';
import type { Groups, Section, Topic, WayOffer, WholeTest } from '../../api/types';
import type { Start } from './start';

/** lr.weaken -> /practice/lr.weaken. lr.weaken.plan -> /practice/lr.weaken/plan */
export const pageOf = (scope: string): string => { const [a, b, ...c] = scope.split('.'); return `/practice/${b ? `${a}.${b}` : a}${c.length ? `/${c.join('.')}` : ''}`; };

/** A heading's own page: Assumptions and gaps in lr -> /practice/in/lr/assumptions-and-gaps */
export const slug = (name: string): string => name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
export const groupPage = (of: string, name: string): string => `/practice/in/${of}/${slug(name)}`;

export type Size = '5' | '10' | '20';
export const SIZES: { id: Size; name: string }[] = [{ id: '5', name: '5' }, { id: '10', name: '10' }, { id: '20', name: '20' }];
export function useSize(): [Size, (v: Size) => void] {
  const [size, set] = useState<Size>(() => { try { return (localStorage.getItem('practice.size') as Size | null) ?? '10'; } catch { return '10'; } });
  return [size, (v) => { set(v); try { localStorage.setItem('practice.size', v); } catch { /* lasts until the reload */ } }];
}

/** A long list under its headings. Whatever no heading names comes last, so nothing is ever left out. */
export function split(topics: Topic[], groups?: Groups[string]): [string, Topic[]][] {
  if (!groups) return [['', topics]];
  const rest = topics.filter((t) => !groups.some((g) => g.scopes.includes(t.scope)));
  return ([...groups.map((g) => [g.name, topics.filter((t) => g.scopes.includes(t.scope))]), ['Other', rest]] as [string, Topic[]][]).filter(([, l]) => l.length);
}

/** Every address that opens in this list, for Open all. */
export const folds = (topics: Topic[], groups: Groups = {}): string[] => topics.flatMap((t) => (t.children.length ? [t.scope, ...(groups[t.scope] ? split(t.children, groups[t.scope]).map(([g]) => `${t.scope}>${g}`) : [])] : []));
const sum = (l: Topic[]) => l.reduce((k, t) => ({ right: k.right + t.right, answered: k.answered + t.answered, fresh: k.fresh + t.new }), { right: 0, answered: 0, fresh: 0 });

/** Topics as nested menus: a group, its topics, the groups inside a topic, its kinds. A name opens its page, and practice starts there. An arrow opens the level below.
 *  `opened` holds what is open, except the top groups, which are open until shut. */
export function TopicRows({ topics, opened, onOpen, label, groups = {}, of }: { groups?: Groups; /** Whose topics these are. */ of?: string; topics: Topic[]; opened: Set<string>; onOpen: (key: string) => void; label: string }) {
  const rows = (list: Topic[], sub?: boolean) => <ul className="tp-list">{list.map((t) => { const open = opened.has(t.scope); return (
    <li key={t.scope}><TopicRow t={t} sub={sub} open={t.children.length ? open : undefined} onOpen={() => onOpen(t.scope)} />
      {open && t.children.length > 0 && <div className="tp-in">{groups[t.scope] ? split(t.children, groups[t.scope]).map(([g, kids]) => <Folder key={g} name={g} to={groupPage(t.scope, g)} list={kids} what="kind" inner open={opened.has(`${t.scope}>${g}`)} onOpen={() => onOpen(`${t.scope}>${g}`)}>{rows(kids, true)}</Folder>) : rows(t.children, true)}</div>}
    </li>); })}</ul>;
  const top = of ? groups[of] : undefined, inner = !!of?.includes('.');
  return <div className="tp num" role="group" aria-label={label}>{top ? split(topics, top).map(([g, list]) => { if (list.length === 1) return <div key={g}>{rows(list, inner)}</div>; const key = `${inner ? '' : 'shut:'}${of}>${g}`; return <Folder key={g} name={g} to={groupPage(of!, g)} list={list} what={inner ? 'kind' : 'topic'} open={inner ? opened.has(key) : !opened.has(key)} onOpen={() => onOpen(key)}>{rows(list, inner)}</Folder>; }) : rows(topics)}</div>;
}

function Folder({ name, to, list, what, inner, open, onOpen, children }: { name: string; to: string; list: Topic[]; what: string; inner?: boolean; open: boolean; onOpen: () => void; children: ReactNode }) {
  const s = sum(list);
  return (
    <div className={`tp-box${inner ? ' inner' : ''}`}>
      <div className="tp-row tp-folder">
        <button type="button" className="tp-turn" aria-expanded={open} aria-label={`${open ? 'Hide' : 'Show'} what is in ${name}`} onClick={onOpen}><Icon name="down" /></button>
        <span className="tp-head"><Link className="tp-name" href={to}>{name}</Link><small>{count(list.length, what)}</small></span>
        <Record right={s.right} answered={s.answered} /><span className="tp-new">{s.fresh ? `${s.fresh} new` : ''}</span><span className="tp-go" aria-hidden="true">Open<Icon name="down" /></span>
      </div>
      {open && children}
    </div>
  );
}
const Record = ({ right, answered }: { right: number; answered: number }) => <span className="tp-rec">{answered ? <><Meter right={right} of={answered} /><span>{right} of {answered}</span></> : <span>Not tried</span>}</span>;

/** Answers brought in from another site say the topic but not the kind, so the kinds do not add up without this line. */
export function Unsorted({ t }: { t: Topic }) {
  const answered = t.answered - t.children.reduce((k, c) => k + c.answered, 0), right = t.right - t.children.reduce((k, c) => k + c.right, 0);
  if (answered <= 0) return null;
  return <p className="muted small num">Another {answered} came from other sites, which do not say the kind: {right} right.</p>;
}

function TopicRow({ t, sub, open, onOpen }: { t: Topic; sub?: boolean; open?: boolean; onOpen: () => void }) {
  return (
    <div className={`tp-row${sub ? ' tp-sub' : ''}`}>
      {open !== undefined ? <button type="button" className="tp-turn" aria-expanded={open} aria-label={`${open ? 'Hide' : 'Show'} the kinds of ${t.name}`} onClick={onOpen}><Icon name="down" /></button> : <i className="tp-turn" />}
      <Link className="tp-name" href={pageOf(t.scope)}>{t.name}</Link>
      <Record right={t.right} answered={t.answered} />
      <span className="tp-new">{t.new ? `${t.new} new` : t.redo ? `${t.redo} to redo` : 'none new'}</span>
      <span className="tp-go" aria-hidden="true">{sub ? '' : 'Open'}<Icon name="down" /></span>
    </div>
  );
}

const NAMES: { [k in WayOffer['way']]: { icon: IconName; name: string } } = {
  lesson: { icon: 'sources', name: 'Guided lesson' }, cards: { icon: 'words', name: 'Cards' }, spot: { icon: 'today', name: 'Quick round' }, tutor: { icon: 'chat', name: 'Talk it through' }, timed: { icon: 'progress', name: 'Against the clock' },
};
/** On a topic, a way may open one of its sub-topics': say which. */
const inside = (w: WayOffer, scope: string): boolean => !!w.of && !!w.scope?.startsWith(`${scope}.`);
export function about(w: WayOffer, scope: string): string {
  if (w.way === 'lesson' && inside(w, scope)) return w.done_at ? `All done. ${w.of} was longest ago` : `Next: ${w.of}`;
  if (w.way === 'spot' && inside(w, scope)) return `${w.of}. ${w.best ? `Best: ${w.best.right} of ${w.best.of}` : '12 short ones'}`;
  if (w.way === 'lesson') return w.done_at ? `Done ${shortDay(w.done_at)}. Take it again` : `${w.of ? `The method for ${w.of}. ` : ''}Watch one, share two, then alone`;
  if (w.way === 'cards' && w.cards) return w.cards.due ? `${w.cards.due} due, ${w.cards.new} new` : w.cards.new ? `${w.cards.new} new, ${w.cards.known} known` : `${count(w.cards.total, 'card')}, none due`;
  if (w.way === 'spot') return w.best ? `Best: ${w.best.right} of ${w.best.of}, ${(w.best.ms / 1000).toFixed(1)}s each` : 'Tell the kinds apart, 12 short ones';
  if (w.way === 'tutor') return 'The tutor asks, you explain';
  return 'New ones at the pace of the test';
}

/** A score, and the scale it is on. `low` and `high` are the ends of the scale, never how sure the score is. */
export const scoreOf = (s: NonNullable<WholeTest['score']>): string => `Score ${s.total} on a scale of ${s.low} to ${s.high}`;

/** The real section, and how this one differs from it. Said before the clock starts, so nobody takes a short one for the whole thing. */
export function realOf(r: NonNullable<Section['real']>, n: number): string[] {
  const real = `${count(r.questions, 'question')} in ${r.minutes} minutes${r.says ? `. ${r.says}` : ''}.`;
  return [r.full ? `Like the real one: ${real}${n === r.questions ? '' : ` This has ${n}, because whole passages do not add up to the same number.`}` : n < r.questions - 1 ? `This is shorter than the real one, which has ${real} The new ones left here do not add up to a full section with every passage whole, so this has ${n} at the same pace.` : `This is not quite the real shape. The real one has ${real} Too few of the right kinds or lengths are left here, so the mix differs. This has ${n} at the same pace.`, ...r.unlike];
}
/** A full test without the section that did not count. */
export function countedOf(t: WholeTest): { right: number; of: number; extra: string | null } {
  const on = t.sections.filter((x) => !x.unscored);
  return { right: on.reduce((k, x) => k + (x.right ?? 0), 0), of: on.reduce((k, x) => k + x.questions, 0), extra: t.sections.find((x) => x.unscored)?.name ?? null };
}

export const percent = (x: number): string => `${Math.round(100 * x)}%`;
/** Shares of the credit from 0 to 1 for multiple choice and for simulations, and both together when the makers say how they weigh. Null for a test without simulations. */
export function halvesOf(t: WholeTest): { choice: number; sims: number; both: number | null } | null {
  const on = t.sections.filter((x) => !x.unscored), forms = on.filter((x) => x.sims), rest = on.filter((x) => !x.sims);
  if (!forms.length || !rest.length) return null;
  const choice = rest.reduce((k, x) => k + (x.right ?? 0), 0) / rest.reduce((k, x) => k + x.questions, 0), sims = forms.reduce((k, x) => k + x.sims!.credit, 0) / forms.reduce((k, x) => k + x.sims!.n, 0);
  return { choice, sims, both: t.sims_share ? sims * t.sims_share + choice * (1 - t.sims_share) : null };
}

/** Which to point at first: a lesson before there is a record, what is due, then the clock once it goes well. */
export function firstWay(t: Topic): WayOffer['way'] | undefined {
  const has = (w: WayOffer['way']) => t.ways.find((x) => x.way === w && !x.also);
  if (has('cards')?.cards?.due) return 'cards';
  if (t.answered < 5 && has('lesson') && !has('lesson')!.done_at) return 'lesson';
  if (t.answered >= 10 && t.right / t.answered >= .8 && has('timed')) return 'timed';
  if (t.answered >= 5 && t.right / t.answered < .7) return has('lesson') && !has('lesson')!.done_at ? 'lesson' : has('spot') ? 'spot' : undefined;
  return undefined;
}

/** A way with something behind it now: no clock without new questions, no talk without one to talk about. */
const open = (t: Topic) => (w: WayOffer): boolean => !(page && w.way === 'tutor') && !!(w.way === 'timed' ? t.new : t.new || t.again || w.way !== 'tutor');
export const hasWays = (t: Topic): boolean => t.ways.some(open(t));

export function Ways({ t, n, s }: { t: Topic; n: number; s: Start }) {
  const first = firstWay(t), at = (w: WayOffer['way']) => t.ways.find((x) => x.way === w)?.scope ?? t.scope;
  const go: Record<WayOffer['way'], string | (() => void)> = {
    cards: `/study/cards?scope=${encodeURIComponent(t.scope)}`, spot: `/study/spot/${encodeURIComponent(at('spot'))}`, lesson: () => s.lesson(at('lesson')),
    timed: () => s.build({ scopes: [t.scope], levels: [], intent: 'new', n, timed: true }), tutor: () => s.talk(t.scope),
  };
  const list = first ? [...t.ways].sort((a, b) => Number(b.way === first) - Number(a.way === first)) : t.ways;
  const can = list.filter(open(t)), also = can.filter((w) => w.also);
  return (<>
    <div className="ways">{can.filter((w) => !w.also).map((w) => {
      const to = go[w.way], body = <><Icon name={NAMES[w.way].icon} /><span><b>{NAMES[w.way].name}</b>{w.way === first && <em>Best next</em>}</span><small className="num">{about(w, t.scope)}</small></>;
      return typeof to === 'string' ? <Link key={w.way} className="way" href={to}>{body}</Link> : <button key={w.way} type="button" className="way" disabled={s.busy} onClick={to}>{body}</button>;
    })}</div>
    {also.length > 0 && <div className="actions ways-also"><span className="muted small">Also here</span>{also.map((w) => { const to = go[w.way]; return typeof to === 'string' ? <Link key={w.way} className="btn ghost" href={to}>{NAMES[w.way].name}</Link> : <Button key={w.way} look="ghost" disabled={s.busy} onClick={to}>{NAMES[w.way].name}</Button>; })}</div>}
  </>);
}
