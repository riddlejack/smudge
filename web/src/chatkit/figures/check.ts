/* Says what is wrong with a figure, in words. No DOM, so a server can run it before sending a figure on. */
import type { Figure, GeometryFigure } from '../types';
import { condition, curve } from './expr';
import { disagreements, FigureError, radiusOf, segment, solve } from './solve';

const KINDS = ['mermaid', 'geometry', 'plot', 'chart', 'table', 'numberline', 'venn', 'argument', 'steps', 'question', 'svg', 'html'];

/** The same figure with its common short forms written out: names as Venn sets, column objects. */
export function tidy(spec: unknown): unknown {
  if (!spec || typeof spec !== 'object') return spec;
  const f = spec as { kind?: string; sets?: unknown; columns?: unknown };
  const name = (o: unknown, keys: string[]) => { if (!o || typeof o !== 'object') return o; const k = keys.find((x) => plain((o as Record<string, unknown>)[x])); return k ? (o as Record<string, unknown>)[k] : o; };
  if (f.kind === 'venn' && Array.isArray(f.sets)) return { ...f, sets: f.sets.map((s) => (plain(s) ? { label: String(s) } : s && typeof s === 'object' && !('label' in s) ? { ...s, label: name(s, ['name', 'title']) } : s)) };
  if (f.kind === 'table' && Array.isArray(f.columns)) return { ...f, columns: f.columns.map((c) => name(c, ['label', 'name', 'title', 'header'])) };
  return spec;
}

/** The problem, or null when the figure is good. For geometry this includes labels that disagree with the drawing; set to_scale false when that is meant. */
export function checkFigure(raw: unknown): string | null {
  const spec = tidy(raw);
  const p = problem(spec);
  if (p) return p;
  const f = spec as Figure;
  if (f.kind === 'geometry' && f.to_scale !== false) {
    const d = disagreements(f, solve(f));
    if (d.length) return `${d.join(' ')} Fix the points, or set to_scale to false.`;
  }
  return null;
}

/** Only what stops the figure from being drawn. */
export function problem(spec: unknown): string | null {
  try { check(tidy(spec)); return null; } catch (e) { return e instanceof FigureError ? e.message : 'The figure is not in a shape the page can read.'; }
}

const need = (ok: unknown, message: string): void => { if (!ok) throw new FigureError(message); };
const text = (v: unknown): v is string => typeof v === 'string' && v.trim() !== '';
const plain = (v: unknown): v is string | number => text(v) || num(v);
const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

function check(raw: unknown): void {
  need(raw && typeof raw === 'object' && !Array.isArray(raw), 'It is not an object.');
  const f = raw as Figure;
  need(text(f.kind), 'It has no kind.');
  if (f.kind.startsWith('x-')) return;
  need(KINDS.includes(f.kind), `The kind "${f.kind}" is not known. Use ${KINDS.join(', ')}.`);
  need(!('caption' in f) || f.caption == null || typeof f.caption === 'string', 'The caption must be text.');
  switch (f.kind) {
    case 'mermaid': case 'svg': case 'html': need(text(f.source), 'It has no source.'); return;
    case 'geometry': geometry(f); return;
    case 'plot':
      need(f.functions?.length || f.points?.length || f.regions?.length, 'The plot has nothing to draw.');
      for (const g of f.functions ?? []) curve(g.expr);
      for (const p of f.points ?? []) need(num(p.x) && num(p.y), 'A point on the plot needs an x and a y.');
      for (const r of f.regions ?? []) { if ('where' in r) condition(r.where); else { need(Array.isArray(r.between) && r.between.length === 2, 'A region needs "where", or "between" with two curves.'); r.between.forEach(curve); } }
      for (const [n, a] of [['x', f.x], ['y', f.y]] as const) {
        if (!a) continue;
        const [lo, hi] = Array.isArray(a) ? a : [a.min, a.max];
        need(lo === undefined || hi === undefined || (num(lo) && num(hi) && hi > lo), `The ${n} axis must end after it starts.`);
      }
      return;
    case 'chart': {
      need(['bar', 'line', 'scatter', 'box'].includes(f.type), `The chart type "${f.type}" is not known. Use bar, line, scatter or box.`);
      need(Array.isArray(f.series) && f.series.length && f.series.every((s) => Array.isArray(s?.data) && s.data.length), 'The chart has no data.');
      for (const s of f.series) for (const d of s.data) {
        if (f.type === 'scatter') need(Array.isArray(d) && d.length === 2 && d.every(num), 'A scatter chart needs [x, y] pairs.');
        else if (f.type === 'box') need(d && typeof d === 'object' && !Array.isArray(d) && [d.min, d.q1, d.median, d.q3, d.max].every(num) && d.min <= d.q1 && d.q1 <= d.median && d.median <= d.q3 && d.q3 <= d.max, 'A box needs min, q1, median, q3 and max in order.');
        else need(d === null || num(d), `A ${f.type} chart needs plain numbers.`);
      }
      need(f.series.some((s) => s.data.some((d) => d !== null)), 'The chart has no data.');
      need(!f.categories || (Array.isArray(f.categories) && f.categories.every(plain)), 'The categories must be names or numbers.');
      if (f.categories && f.type !== 'scatter') for (const s of f.series) need(s.data.length <= f.categories.length, `There are ${s.data.length} values for ${f.categories.length} names.`);
      return;
    }
    case 'table':
      need(Array.isArray(f.columns) && f.columns.length && Array.isArray(f.rows), 'The table needs columns and rows.');
      need(f.rows.every((r) => Array.isArray(r) && r.length <= f.columns.length), 'A row has more cells than there are columns.');
      need(f.columns.every((c) => typeof c === 'string' || num(c)), 'Every column needs a name in plain text.');
      need(f.rows.every((r) => r.every((c) => c == null || typeof c !== 'object')), 'A table cell must be text or a number.');
      return;
    case 'numberline':
      need(num(f.min) && num(f.max) && f.max > f.min, 'A number line needs a max larger than its min.');
      for (const p of f.points ?? []) need(num(p.at) && p.at >= f.min && p.at <= f.max, `The point at ${p.at} is off the line.`);
      for (const i of f.intervals ?? []) need(i.from === undefined || i.to === undefined || i.to > i.from, 'An interval must end after it starts.');
      return;
    case 'venn': {
      need(Array.isArray(f.sets) && (f.sets.length === 2 || f.sets.length === 3), 'A Venn diagram needs two or three sets.');
      need(f.sets.every((s) => text(s?.label)), 'Every set needs a label.');
      need(Object.values(f.regions ?? {}).every((v) => typeof v === 'string' || num(v)), 'A region holds text or a number.');
      const keys = f.sets.length === 2 ? ['0', '1', '01', 'none'] : ['0', '1', '2', '01', '02', '12', '012', 'none'];
      for (const k of [...Object.keys(f.regions ?? {}), ...(f.shade ?? [])]) need(keys.includes(k), `There is no region "${k}". Use ${keys.join(', ')}.`);
      return;
    }
    case 'argument': need(Array.isArray(f.premises) && f.premises.length && f.premises.every(text) && text(f.conclusion), 'An argument needs premises and a conclusion.'); return;
    case 'steps': need(Array.isArray(f.items) && f.items.length && f.items.every((i) => text(typeof i === 'string' ? i : i?.title)), 'It has no steps.'); return;
    case 'question': need(f.question_id || (f.question && text(f.question.stem)), 'The question has no text.'); if (f.question?.figure) check(f.question.figure); return;
  }
}

function geometry(f: GeometryFigure): void {
  const at = solve(f);
  const has = (n: string, what: string) => need(at.has(n), `${what} uses ${n}, which is not a point in the figure.`);
  for (const raw of f.segments ?? []) { const s = segment(raw); need(Array.isArray(s?.ends) && s.ends.length === 2, 'A segment needs two ends.'); s.ends.forEach((n) => has(n, `Segment ${s.ends.join('')}`)); }
  for (const c of f.circles ?? []) radiusOf(c, at);
  for (const p of f.polygons ?? []) { need(Array.isArray(p.points) && p.points.length > 2, 'A polygon needs three points or more.'); p.points.forEach((n) => has(n, 'A polygon')); }
  for (const a of f.angles ?? []) [a.at, a.from, a.to].forEach((n) => has(n, `Angle ${a.from}${a.at}${a.to}`));
  for (const m of f.marks ?? []) has(m.point, 'A mark');
  for (const l of f.labels ?? []) if (typeof l.at === 'string') has(l.at, 'A label');
  const all = [...at.values()];
  need(f.view || f.circles?.length || new Set(all.map(String)).size > 1, 'All the points are in the same place.');
}
