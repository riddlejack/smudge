/* Several answers in one question: each row is a typed number or a menu. For CPA simulations and anything like them. Owner: exams. */
import './form-answer.css';
import type { Given, Key, Question, Slot } from '../api/types';
import { Rich } from './Rich';

type RowKey = string | { value: string; accept?: string[]; tolerance?: number };
const num = (s: string) => { const t = s.replace(/[\s,$%]/g, '').replace('−', '-').replace(/^\(([^()+-]+)\)$/, '-$1'); return /^-?(\d+\.?\d*|\.\d+)$/.test(t) ? Number(t) : NaN; };
const picks = (g: Given | null | undefined): Record<string, string> => (g && typeof g === 'object' && !Array.isArray(g) ? g : {});
/** The same rule as items.grade, one row at a time. Only for the marks: the server has already graded it. */
export function rowRight(k: RowKey, given: string | undefined): boolean {
  if (!given) return false;
  if (typeof k === 'string') return given === k;
  const g = num(given);
  return Math.abs(g - num(k.value)) <= (k.tolerance ?? 0) + 1e-9 || (k.accept ?? []).some((a) => num(a) === g);
}
const shown = (s: Slot & Money, k: RowKey) => (typeof k === 'string' ? s.choices?.find((c) => c.id === k)?.text ?? k : `${s.before ?? ''}${Number.isNaN(num(k.value)) ? k.value : num(k.value).toLocaleString('en-US', { maximumFractionDigits: 6 })}${s.after ?? ''}`);
type Money = { before?: string; after?: string };

export function FormAnswer({ q, given, locked, answer, was, onGiven }: { q: Question; given: Given | null; locked: boolean; answer: Key | null; was?: Given | null; onGiven: (g: Given | null) => void }) {
  const rows = ('slots' in q.response ? q.response.slots : []) as (Slot & Money)[];
  const g = picks(given), old = picks(was), key = answer as Record<string, RowKey> | null;
  const set = (id: string, v: string) => { const { [id]: _, ...rest } = g; const next = v ? { ...rest, [id]: v } : rest; onGiven(Object.keys(next).length ? next : null); };
  const right = key ? rows.filter((s) => rowRight(key[s.id]!, g[s.id])).length : 0;
  return (
    <div className="fa">
      <ol className="fa-rows">{rows.map((s) => {
        const ok = key ? rowRight(key[s.id]!, g[s.id]) : null, label = `fa-${q.id}-${s.id}`;
        return (
          <li key={s.id} data-ok={ok === null ? undefined : ok}>
            <span id={label} className="fa-label"><Rich text={s.label ?? s.id} inline /></span>
            <span className="fa-in">
              {s.choices
                ? <select className="input" aria-labelledby={label} disabled={locked} value={g[s.id] ?? ''} onChange={(e) => set(s.id, e.target.value)}><option value="">Pick one</option>{s.choices.map((c) => <option key={c.id} value={c.id}>{c.text}</option>)}</select>
                : <>{s.before && <i>{s.before}</i>}<input className="input num" aria-labelledby={label} inputMode="decimal" autoComplete="off" readOnly={locked} value={g[s.id] ?? ''} onChange={(e) => set(s.id, e.target.value.replace(/[^\d.,()\-−]/g, ''))} />{s.after && <i>{s.after}</i>}</>}
            </span>
            {key && <span className="fa-mark">{ok ? 'Right' : <>Answer: <b>{shown(s, key[s.id]!)}</b></>}</span>}
            {!key && old[s.id] && <span className="fa-mark muted">On the clock: {s.choices?.find((c) => c.id === old[s.id])?.text ?? old[s.id]}</span>}
          </li>
        );
      })}</ol>
      {key && <p className="muted small num">{right} of {rows.length} rows right. It counts as right here only when all are; the real exam may give part credit.</p>}
    </div>
  );
}
