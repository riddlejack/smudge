/* Choosing an exam. The ones with questions are tiles, one for a family like the CPA; every other exam is found by typing or by field, and says it has no questions yet.
   Everything here follows the exam files: no list of exams is kept in this page. Used by first run and by the sheet that switches exams. */
import './exams.css';
import { useMemo, useState, type KeyboardEvent } from 'react';
import type { ExamRow } from '../../api/types';
import { Icon } from '../../shell/icons';
import { Button } from '../../ui';
import { count } from '../../ui/format';

const flat = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
/** Has questions we wrote, or the student's own exam does. An outline their AI has written for is still an outline. */
export const ours = (e: ExamRow) => e.questions > 0 && (e.own || e.status !== 'outline');

/** Best first: ones with questions, then the name itself, then how it starts, then a word inside. Every word typed must be found. */
export function find(all: ExamRow[], typed: string): ExamRow[] {
  const q = flat(typed);
  if (!q) return all;
  const words = q.split(' ');
  return all.map((e) => {
    const name = flat(e.name), hay = flat([e.name, e.full_name, e.family?.name ?? '', e.group, ...e.aliases].join(' ')), tight = [e.name, e.full_name, ...e.aliases].map((x) => flat(x).replaceAll(' ', ''));
    const hit = words.every((w) => ` ${hay}`.includes(` ${w}`)) || (q.length > 2 && tight.some((x) => x.startsWith(q.replaceAll(' ', ''))));
    const alias = e.aliases.some((a) => flat(a) === q);
    return { e, rank: !hit ? -1 : name === q || alias ? 4 : name.startsWith(q) ? 3 : ` ${name}`.includes(` ${q}`) ? 2 : 1 };
  }).filter((x) => x.rank > 0).sort((a, b) => Number(ours(b.e)) - Number(ours(a.e)) || b.rank - a.rank || (a.e.family?.order ?? 0) - (b.e.family?.order ?? 0) || a.e.name.localeCompare(b.e.name)).map((x) => x.e);
}

const COMMON = new Set(['exam', 'exams', 'test', 'part', 'level', 'step', 'series']);
/** Letters to change, add, drop or swap to turn one word into the other. */
function apart(a: string, b: string): number {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array<number>(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) d[0]![j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    d[i]![j] = Math.min(d[i - 1]![j]! + 1, d[i]![j - 1]! + 1, d[i - 1]![j - 1]! + (a[i - 1] === b[j - 1] ? 0 : 1));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i]![j] = Math.min(d[i]![j]!, d[i - 2]![j - 2]! + 1);
  }
  return d[a.length]![b.length]!;
}
/** For a slip of the finger, when nothing matches: at most three, by name. */
export function near(all: ExamRow[], typed: string): ExamRow[] {
  const words = flat(typed).split(' ').filter((w) => w.length > 2);
  if (!words.length) return [];
  // "MCAT 2027", "sat math": one of the words is the exam's own name
  const named = all.filter((e) => [e.name, ...e.aliases].some((a) => { const x = flat(a); return !COMMON.has(x) && words.includes(x); }) || words.some((w) => !COMMON.has(w) && w === flat(e.name).split(' ')[0]));
  if (named.length) return named.sort((a, b) => Number(ours(b)) - Number(ours(a))).slice(0, 3);
  return all.map((e) => {
    const names = flat([e.name, ...e.aliases].join(' ')).split(' ').filter((w) => w.length > 2);
    const off = words.map((w) => Math.min(9, ...names.map((x) => ([...w].sort().join() === [...x].sort().join() ? Math.min(1, apart(w, x)) : w.length < 4 ? 9 : apart(w, x)))));
    return { e, off: Math.max(...off), room: Math.max(...words.map((w) => w.length)) > 6 ? 2 : 1 };
  }).filter((x) => x.off <= x.room).sort((a, b) => a.off - b.off || Number(ours(b.e)) - Number(ours(a.e))).slice(0, 3).map((x) => x.e);
}

export type Choice = { kind: 'one'; e: ExamRow } | { kind: 'family'; id: string; name: string; parts: ExamRow[] };
/** One choice for a family with two or more in this list; an exam on its own otherwise. By name. */
export function choices(list: ExamRow[]): Choice[] {
  const out: Choice[] = [];
  for (const e of [...list].sort((a, b) => (a.family?.order ?? 0) - (b.family?.order ?? 0) || a.name.localeCompare(b.name))) {
    if (!e.family || list.filter((x) => x.family?.id === e.family!.id).length < 2) { out.push({ kind: 'one', e }); continue; }
    const f = out.find((x): x is Extract<Choice, { kind: 'family' }> => x.kind === 'family' && x.id === e.family!.id);
    if (f) f.parts.push(e); else out.push({ kind: 'family', id: e.family.id, name: e.family.name, parts: [e] });
  }
  const name = (c: Choice) => (c.kind === 'one' ? c.e.name : c.name);
  return out.sort((a, b) => name(a).localeCompare(name(b)));
}

/** The tiles, by what the exam is for: theirs, college, graduate school, then the ones a job asks for. How big a set is gets said on the next step, not here. */
export function tiles(all: ExamRow[]): { id: 'own' | 'college' | 'graduate' | 'work'; title: string; list: Choice[] }[] {
  const have = all.filter((e) => !e.own && ours(e)), rest = have.filter((e) => e.group !== 'College' && e.group !== 'Graduate school');
  return [{ id: 'own' as const, title: 'Added by you', list: choices(all.filter((e) => e.own)) }, { id: 'college' as const, title: 'College', list: choices(have.filter((e) => e.group === 'College')) },
    { id: 'graduate' as const, title: 'Graduate and law school', list: choices(have.filter((e) => e.group === 'Graduate school')) }, { id: 'work' as const, title: 'Professional exams', list: choices(rest) }].filter((g) => g.list.length);
}

/** Fields, the ones with most to practice first. */
export function fields(all: ExamRow[]): { group: string; exams: ExamRow[] }[] {
  const by = new Map<string, ExamRow[]>();
  for (const e of all) by.set(e.group, [...(by.get(e.group) ?? []), e]);
  const best = (l: ExamRow[]) => (l.some((e) => e.own) ? 3 : l.some((e) => ours(e) && e.status === 'ready') ? 2 : l.some(ours) ? 1 : 0);
  return [...by].map(([group, exams]) => ({ group, exams })).sort((a, b) => best(b.exams) - best(a.exams) || Number(a.group === 'Other') - Number(b.group === 'Other') || a.group.localeCompare(b.group));
}

/** Said in a row. An outline is under its own heading, so it only speaks up when their AI has added to it. */
export const stock = (e: Pick<ExamRow, 'questions' | 'status' | 'own'>) => (!e.questions ? '' : e.status === 'outline' ? `${e.questions} by your AI` : e.status === 'starter' && !e.own ? `Starting set, ${e.questions}` : count(e.questions, 'question'));
/** "AUD" for "CPA AUD", under a heading that already says CPA. */
const short = (part: ExamRow, family: string) => { const rest = part.name.replace(new RegExp(`^${family.split(' ')[0]}\\s+`), ''); return /^[a-z]/.test(rest) ? part.name : rest; };      // "Bar exam (UBE)" keeps its first word

/** What a family's tile says: its parts without the family's own name. "UBE, NextGen" under Bar exam. */
export const inFamily = (parts: ExamRow[], family: string) => parts.map((e) => /\(([^)]+)\)/.exec(e.name)?.[1] ?? (short(e, family).replace(new RegExp(family, 'i'), '').trim() || e.name)).join(', ');

/** Said wherever someone might take a small set for a course. Nothing for a full bank. */
export function smallSet(e: { status?: ExamRow['status']; own?: unknown }, questions?: number): string | null {
  if (e.own) return null;
  if (e.status === 'outline') return 'We have written no questions for this one yet.';
  return e.status === 'starter' ? `This is a small starting set${questions ? ` of ${count(questions, 'question')}` : ''}, not a full course. Use it alongside official practice.` : null;
}

/** Where in the picker someone is. The page around it owns this, so its title and its Back can follow. */
export type View = { k: 'tiles' } | { k: 'fields' } | { k: 'field'; group: string } | { k: 'family'; id: string };
export function titleOf(v: View, exams: ExamRow[]): { title: string; lede?: string } {
  if (v.k === 'family') return { title: exams.find((e) => e.family?.id === v.id)?.family?.name ?? 'Which one?', lede: 'Which one are you taking next? Each keeps its own date and record, so you can switch when you move on.' };
  return v.k === 'field' ? { title: v.group } : v.k === 'fields' ? { title: 'Every exam, by field' } : { title: 'What are you studying for?' };
}

export function ExamPicker({ exams, now, disabled, view, setView, onPick, onAdd }: {
  exams: ExamRow[]; now?: string; disabled?: boolean; view: View; setView: (v: View) => void; onPick: (id: string) => void; onAdd?: (name: string) => void;
}) {
  const [typed, setTyped] = useState('');
  const asked = typed.trim();
  const hits = useMemo(() => find(exams, typed), [exams, typed]), close = useMemo(() => (asked && !hits.length ? near(exams, typed) : []), [exams, typed, asked, hits]);
  /** Return takes the best match. When that is only the first of a family ("cpa"), it opens the family: which part is theirs to say. */
  const enter = () => { const e = hits[0]!, f = e.family?.id; if (f && flat(e.name) !== flat(asked) && hits.filter((x) => x.family?.id === f).length > 1) setView({ k: 'family', id: f }); else onPick(e.id); };
  const arrows = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const all = [...e.currentTarget.querySelectorAll<HTMLElement>('input[type=search], .ex-row, .ex-tile')], at = all.indexOf(document.activeElement as HTMLElement), to = all[at + (e.key === 'ArrowDown' ? 1 : -1)];
    if (at >= 0 && to) { e.preventDefault(); to.focus(); }
  };
  const row = (e: ExamRow) => (
    <li key={e.id}><button type="button" className="ex-row" disabled={disabled} aria-current={e.id === now || undefined} onClick={() => onPick(e.id)}>
      <span><strong>{e.name}</strong>{flat(e.full_name) !== flat(e.name) && <small>{e.full_name}</small>}</span>
      <em className="num">{e.id === now ? 'Studying now' : stock(e)}</em><Icon name={e.id === now ? 'check' : 'back'} />
    </button></li>
  );
  /** With questions first. The rest under a heading that says so. */
  const rows = (list: ExamRow[]) => {
    const have = list.filter((e) => ours(e) || e.own), none = list.filter((e) => !ours(e) && !e.own);
    return <>
      {have.length > 0 && <ul className="ex-list">{have.map(row)}</ul>}
      {none.length > 0 && <section aria-labelledby="ex-none" className="ex-none"><h3 id="ex-none">No questions yet</h3><p>An outline and official links. Log your work here, or have your own AI write questions.</p><ul className="ex-list">{none.map(row)}</ul></section>}
    </>;
  };
  const tile = (c: Choice) => {
    const parts = c.kind === 'one' ? [c.e] : c.parts, here = parts.some((e) => e.id === now);
    return (
      <li key={c.kind === 'one' ? c.e.id : `f-${c.id}`}><button type="button" className="ex-tile" disabled={disabled} aria-current={here || undefined} onClick={() => (c.kind === 'one' ? onPick(c.e.id) : setView({ k: 'family', id: c.id }))}>
        <strong>{c.kind === 'one' ? c.e.name : c.name}</strong>
        <small className="num">{here && c.kind === 'one' ? 'Studying now' : c.kind === 'one' ? stock(c.e) || count(c.e.questions, 'question') : inFamily(c.parts, c.name)}</small>
      </button></li>
    );
  };

  if (view.k === 'family') return <div className="ex" onKeyDown={arrows}>{rows(exams.filter((e) => e.family?.id === view.id).sort((a, b) => (a.family!.order ?? 0) - (b.family!.order ?? 0)))}</div>;
  if (view.k === 'field') return <div className="ex" onKeyDown={arrows}>{rows(exams.filter((e) => e.group === view.group).sort((a, b) => (a.family?.name ?? a.name).localeCompare(b.family?.name ?? b.name) || (a.family?.order ?? 0) - (b.family?.order ?? 0) || a.name.localeCompare(b.name)))}</div>;
  if (view.k === 'fields') return (
    <div className="ex" onKeyDown={arrows}><ul className="ex-list">{fields(exams).map((f) => (
      <li key={f.group}><button type="button" className="ex-row" disabled={disabled} onClick={() => setView({ k: 'field', group: f.group })}>
        <span><strong>{f.group}</strong><small className="ex-one">{choices(f.exams).map((c) => (c.kind === 'one' ? c.e.name : c.name)).join(', ')}</small></span><em className="num">{f.exams.length}</em><Icon name="back" />
      </button></li>
    ))}</ul></div>
  );
  const on = tiles(exams), whole = exams.length <= 12 && on.flatMap((g) => g.list).reduce((k, c) => k + (c.kind === 'one' ? 1 : c.parts.length), 0) === exams.length;      // all in sight: nothing to search
  return (
    <div className="ex" onKeyDown={arrows}>
      {!whole && <input className="input ex-find" type="search" placeholder={`Search ${exams.length} exams`} aria-label="Search exams" autoComplete="off" autoCorrect="off" spellCheck={false} value={typed} onChange={(e) => setTyped(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && asked && hits[0] && !disabled) { e.preventDefault(); enter(); } }} />}
      <p className="sr" role="status">{asked && (hits.length ? `${count(hits.length, 'exam')} found` : 'No exam found')}</p>
      {asked ? <>
        {hits.length > 0 && rows(hits)}
        {!hits.length && <p className="ex-miss">{close.length ? <>Nothing called "{asked}". Did you mean one of these?</> : <>We do not have "{asked}" yet.{onAdd && ' You can add it.'}</>}</p>}
        {close.length > 0 && <ul className="ex-list">{close.map(row)}</ul>}
        {onAdd && !hits.length && <div className="ex-add"><Button look={close.length ? 'quiet' : 'primary'} disabled={disabled} onClick={() => onAdd(asked)}>Add "{asked}"</Button><small>From its official outline: a link, a PDF or pasted text.</small></div>}
      </> : <>
        {on.map((g) => <section key={g.id} aria-labelledby={`ex-${g.id}`}><h3 id={`ex-${g.id}`}>{g.title}</h3><ul className="ex-tiles">{g.list.map(tile)}</ul></section>)}
      </>}
      <div className="ex-more">{!asked && !whole && <Button look="ghost" disabled={disabled} onClick={() => setView({ k: 'fields' })}>See all {exams.length}</Button>}
        {onAdd && !(asked && !hits.length) && <Button look="ghost" disabled={disabled} onClick={() => onAdd('')}>Add your own exam</Button>}</div>
    </div>
  );
}
