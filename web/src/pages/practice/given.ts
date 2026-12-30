/* What an answer looks like for each response kind. Grading is the server's; this only knows what is missing and how to say it. */
import type { Given, Key, Question, Slot } from '../../api/types';
import { shortDay } from '../../ui/format';

export type Picks = Record<string, string>;
export const asPicks = (g: Given | null): Picks => (g && typeof g === 'object' && !Array.isArray(g) ? g : {});
export const asList = (g: Given | null): string[] => (Array.isArray(g) ? g : []);
export const asText = (g: Given | null): string => (typeof g === 'string' ? g : '');
export const slotsOf = (q: Question): Slot[] => ('slots' in q.response ? q.response.slots : []);
/** Every pick on screen as one flat list, so letters and number keys reach blanks as the test does: (i) A B C, (ii) D E F. */
export function targets(q: Question): { slot?: string; id: string; letter: string }[] {
  const { kind } = q.response;
  if (kind === 'one' || kind === 'many') return q.choices.map((c) => ({ id: c.id, letter: c.id }));
  if (kind !== 'blanks') return [];
  return slotsOf(q).flatMap((s) => (s.choices ?? []).map((c) => ({ slot: s.id, id: c.id }))).map((t, i) => ({ ...t, letter: String.fromCharCode(65 + i) }));
}
/** An answer or a key as the letters it fills in on an answer sheet. */
export const lettersIn = (q: Question, g: Key | Given | null | undefined): string[] => targets(q).filter((t) => inKey(g as Key, t.id, t.slot)).map((t) => t.letter);
export const strikeId = (id: string, slot?: string) => (slot ? `${slot}:${id}` : id);

/** Tapping a choice. `note` says so when a tap also undid something. */
export function pick(q: Question, g: Given | null, id: string, slot?: string): { given: Given | null; note?: string } {
  const r = q.response;
  if (slot) return { given: { ...asPicks(g), [slot]: id } };
  if (r.kind !== 'many') return { given: id };
  const had = asList(g);
  if (had.includes(id)) { const rest = had.filter((x) => x !== id); return { given: rest.length ? rest : null }; }
  if (r.pick && had.length >= r.pick) return { given: [...had.slice(1), id], note: `${words(r.pick)} only, so ${had[0]} is off.` };
  return { given: [...had, id] };
}
/** Striking out a picked choice drops the pick. */
export function drop(q: Question, g: Given | null, id: string, slot?: string): Given | null {
  if (slot) { const { [slot]: was, ...rest } = asPicks(g); return was === id ? (Object.keys(rest).length ? rest : null) : g; }
  if (q.response.kind === 'many') { const rest = asList(g).filter((x) => x !== id); return rest.length ? rest : null; }
  return g === id ? null : g;
}

const words = (n: number) => ['None', 'One', 'Two', 'Three', 'Four', 'Five'][n] ?? String(n);
/** Null when the answer can be checked, else what is still missing, in words. */
export function missing(q: Question, g: Given | null): string | null {
  const r = q.response;
  if (r.kind === 'one') return g ? null : 'Pick an answer first.';
  if (r.kind === 'many') {
    const n = asList(g).length;
    if (r.pick) return n === r.pick ? null : n ? `Pick ${words(r.pick - n).toLowerCase()} more.` : `Pick ${words(r.pick).toLowerCase()}.`;
    return n ? null : 'Pick at least one.';
  }
  if (r.kind === 'number') {
    const s = asText(g).trim();
    if (!s || s === '/') return 'Type a number first.';
    if (r.form === 'fraction' && !/^[^/]+\/[^/]+$/.test(s)) return 'Fill both boxes.';
    return /^[-−+]?[\d,]*\.?\d*(\s*\/\s*[-−+]?[\d,]*\.?\d*)?$/.test(s) && /\d/.test(s) ? null : 'That is not a number yet.';
  }
  if (r.kind === 'text') return asText(g).trim() ? null : 'Write something first.';
  const left = r.slots.filter((s) => !asPicks(g)[s.id]).length;
  return left ? (r.kind === 'blanks' ? `${words(left)} blank${left > 1 ? 's' : ''} to fill.` : `${words(left)} row${left > 1 ? 's' : ''} to answer.`) : null;
}

const plainKey = (k: Key): Given => (typeof k === 'object' && !Array.isArray(k) && 'value' in k && typeof k.value === 'string' ? k.value : (k as Given));
/** "B", "A and C", "3/4", "terse, economy". */
export function say(q: Question, k: Key | null): string {
  if (k === null) return 'nothing';
  const g = plainKey(k), r = q.response;
  if (typeof g === 'string') return r.kind === 'number' ? `${r.before ?? ''}${g}${r.after ?? ''}` : g;
  if (Array.isArray(g)) return g.length < 3 ? g.join(' and ') : `${g.slice(0, -1).join(', ')} and ${g.at(-1)}`;
  if (r.kind === 'blanks') { const t = targets(q); return r.slots.map((s) => t.find((x) => x.slot === s.id && x.id === g[s.id])?.letter ?? '?').join(', '); }
  if (r.kind === 'form') return r.slots.map((s) => { const v = (g as Record<string, unknown>)[s.id], t = v && typeof v === 'object' ? String((v as { value?: string }).value) : String(v ?? '?'); return `${s.label ?? s.id}: ${s.choices ? s.choices.find((c) => c.id === t)?.text ?? '?' : `${s.before ?? ''}${t}${s.after ?? ''}`}`; }).join(', ');
  return slotsOf(q).map((s) => `${s.label ?? s.id}: ${q.choices.find((c) => c.id === g[s.id])?.text ?? '?'}`).join(', ');
}
/** Is this choice part of the key? */
export const inKey = (k: Key | null | undefined, id: string, slot?: string): boolean => {
  if (!k) return false;
  const g = plainKey(k);
  return typeof g === 'string' ? g === id : Array.isArray(g) ? g.includes(id) : !!slot && g[slot] === id;
};
export const clock = (s: number): string => {
  const t = Math.max(0, Math.round(s)), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), ss = String(t % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`;
};
export const minutes = (s: number): string => (s < 60 ? `${Math.round(s)} s` : `${Math.round(s / 60)} min`);
export const when = (iso: string): string => {
  const days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(iso).setHours(0, 0, 0, 0)) / 864e5);
  return days === 0 ? 'today' : days === 1 ? 'yesterday' : days === -1 ? 'tomorrow' : shortDay(iso);
};
/** A table squeezed onto one line reads as words. Bars inside a formula are not a table's. */
const untable = (t: string): string => (!/\|\s*:?-{2,}/.test(t) ? t : t.split(/(\$[^$]*\$)/).map((x) => (x.startsWith('$') ? x : x
  .replace(/\|?\s*Quantity A\s*\|\s*Quantity B\s*\|/, ' Compare ').replace(/\|[\s:|-]*-[\s:|-]*(\||$)/g, ' ').replace(/\s*\|\s*$/, ' and ').replace(/\s*\|\s*/g, ' '))).join('').replace(/ and\s*$/, '').replace(/\s+/g, ' '));
/** The first words of a question, cut by the server anywhere: no half formula, no {{blank}} marks. */
export const tidy = (t: string): string => {
  let s = untable(t).replace(/!\[([^\]]*)\](\([^)]*\)?)?/g, '$1').replace(/\{\{\w*(\}\}|$)/g, '____').replace(/\[([^\]]*)\](\{#\w+\})?/g, '$1').trim();
  if ((s.replaceAll('\\$', '').match(/\$/g) ?? []).length % 2) s = s.slice(0, s.lastIndexOf('$')).trim();
  return /[.?!…]$/.test(s) ? s : `${s.replace(/[\s,;:]+\S*$/, '')}…`;
};
