/* Works out where every point is from what must be true of it. No guessing: if it cannot be done, it says why. */
import type { GeometryFigure, PointSpec } from '../types';

export type XY = [number, number];
export class FigureError extends Error {}

const rad = (d: number) => (d * Math.PI) / 180;
export const distance = (a: XY, b: XY) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const num = (n: number) => String(Math.round(n * 100) / 100);
const isXY = (s: unknown): s is XY => Array.isArray(s) && s.length === 2 && s.every((n) => typeof n === 'number' && Number.isFinite(n));

export function solve(fig: GeometryFigure): Map<string, XY> {
  if (!fig.points || typeof fig.points !== 'object' || !Object.keys(fig.points).length) throw new FigureError('The figure has no points.');
  const at = new Map<string, XY>();
  const left = new Map(Object.entries(fig.points));
  let blocked = '';
  while (left.size) {
    let moved = false;
    for (const [name, spec] of left) {
      const needs = parents(name, spec, fig).filter((p) => !at.has(p));
      const ghost = needs.find((p) => !(p in fig.points));
      if (ghost) throw new FigureError(`Point ${name} depends on ${ghost}, which is not in the figure.`);
      if (needs.length) { blocked = `Point ${name} waits for ${needs.join(' and ')}, which waits for it.`; continue; }
      const p = locate(name, spec, at, fig);
      if (!p.every(Number.isFinite)) throw new FigureError(`Point ${name} cannot be placed.`);
      at.set(name, p);
      left.delete(name);
      moved = true;
    }
    if (!moved) throw new FigureError(blocked);
  }
  return at;
}

function parents(name: string, s: PointSpec, fig: GeometryFigure): string[] {
  if (isXY(s)) return [];
  if (!s || typeof s !== 'object' || Array.isArray(s)) throw new FigureError(`Point ${name} needs two numbers, or a rule such as { from, dist, angle }.`);
  if ('from' in s) return [s.from, ...(s.toward ? [s.toward] : [])];
  if ('dist' in s) return Object.keys(s.dist);
  if ('angles' in s) return Object.keys(s.angles);
  if ('foot' in s) return [s.foot, ...s.on];
  if ('on' in s) return [...s.on];
  if ('meet' in s) return s.meet.flat();
  if ('circle' in s) { const c = findCircle(name, s.circle, fig); return [c.center, ...(c.through ? [c.through] : [])]; }
  throw new FigureError(`Point ${name} has a rule the page does not know.`);
}

function findCircle(name: string, id: string, fig: GeometryFigure) {
  const c = fig.circles?.find((x) => x.id === id) ?? fig.circles?.find((x) => x.center === id);
  if (!c) throw new FigureError(`Point ${name} is on circle ${id}, which is not in the figure.`);
  return c;
}

export function radiusOf(c: NonNullable<GeometryFigure['circles']>[number], at: Map<string, XY>): number {
  const o = at.get(c.center);
  if (!o) throw new FigureError(`A circle is centred on ${c.center}, which is not in the figure.`);
  if (c.through) { const p = at.get(c.through); if (!p) throw new FigureError(`A circle goes through ${c.through}, which is not in the figure.`); return distance(o, p); }
  if (!(typeof c.radius === 'number' && c.radius > 0)) throw new FigureError(`The circle at ${c.center} needs a radius.`);
  return c.radius;
}

function locate(name: string, s: PointSpec, at: Map<string, XY>, fig: GeometryFigure): XY {
  const P = (n: string) => at.get(n)!;
  if (isXY(s)) return s;
  if ('from' in s) {
    const o = P(s.from);
    const base = s.toward ? Math.atan2(P(s.toward)[1] - o[1], P(s.toward)[0] - o[0]) : 0;
    const a = base + rad(s.angle);
    return [o[0] + s.dist * Math.cos(a), o[1] + s.dist * Math.sin(a)];
  }
  if ('dist' in s) {
    const [a, b] = pair(name, Object.keys(s.dist), 'distances from');
    const A = P(a), B = P(b), d = distance(A, B), ra = s.dist[a]!, rb = s.dist[b]!;
    if (!(d > 0) || ra + rb < d - 1e-9 || Math.abs(ra - rb) > d + 1e-9) throw new FigureError(`No point is ${num(ra)} from ${a} and ${num(rb)} from ${b}: they are ${num(d)} apart.`);
    const x = (d * d + ra * ra - rb * rb) / (2 * d), h = Math.sqrt(Math.max(0, ra * ra - x * x)) * (s.side === 'right' ? -1 : 1);
    return offset(A, B, d, x, h);
  }
  if ('angles' in s) {
    const [a, b] = pair(name, Object.keys(s.angles), 'angles at');
    const A = P(a), B = P(b), d = distance(A, B), α = s.angles[a]!, β = s.angles[b]!;
    if (!(d > 0) || α <= 0 || β <= 0 || α + β >= 180) throw new FigureError(`Angles of ${num(α)} at ${a} and ${num(β)} at ${b} do not make a triangle.`);
    const r = (d * Math.sin(rad(β))) / Math.sin(rad(180 - α - β));
    return offset(A, B, d, r * Math.cos(rad(α)), r * Math.sin(rad(α)) * (s.side === 'right' ? -1 : 1));
  }
  if ('foot' in s) {
    const A = P(s.on[0]), B = P(s.on[1]), F = P(s.foot), d = distance(A, B);
    if (!d) throw new FigureError(`${s.on.join('')} has no length.`);
    const t = ((F[0] - A[0]) * (B[0] - A[0]) + (F[1] - A[1]) * (B[1] - A[1])) / (d * d);
    return [A[0] + t * (B[0] - A[0]), A[1] + t * (B[1] - A[1])];
  }
  if ('on' in s) { const A = P(s.on[0]), B = P(s.on[1]), t = s.at ?? 0.5; return [A[0] + t * (B[0] - A[0]), A[1] + t * (B[1] - A[1])]; }
  if ('meet' in s) {
    const [[a, b], [c, e]] = s.meet, A = P(a), B = P(b), C = P(c), E = P(e);
    const den = (B[0] - A[0]) * (E[1] - C[1]) - (B[1] - A[1]) * (E[0] - C[0]);
    if (Math.abs(den) < 1e-9) throw new FigureError(`Lines ${a}${b} and ${c}${e} do not cross.`);
    const t = ((C[0] - A[0]) * (E[1] - C[1]) - (C[1] - A[1]) * (E[0] - C[0])) / den;
    return [A[0] + t * (B[0] - A[0]), A[1] + t * (B[1] - A[1])];
  }
  const c = findCircle(name, s.circle, fig), o = P(c.center), r = radiusOf(c, at);
  return [o[0] + r * Math.cos(rad(s.at)), o[1] + r * Math.sin(rad(s.at))];
}

function pair(name: string, keys: string[], what: string): [string, string] {
  if (keys.length !== 2) throw new FigureError(`Point ${name} needs ${what} exactly two points.`);
  return keys as [string, string];
}

/** x along AB, h to its left. */
const offset = (A: XY, B: XY, d: number, x: number, h: number): XY => {
  const ux = (B[0] - A[0]) / d, uy = (B[1] - A[1]) / d;
  return [A[0] + x * ux - h * uy, A[1] + x * uy + h * ux];
};

/** Interior angle in degrees at `at`, 0 to 180. */
export function angleAt(o: XY, a: XY, b: XY): number {
  const d = Math.abs(Math.atan2(a[1] - o[1], a[0] - o[0]) - Math.atan2(b[1] - o[1], b[0] - o[0])) * (180 / Math.PI);
  return d > 180 ? 360 - d : d;
}

/** "5", "5 cm", "5√2", "5\sqrt{2}" as a number, or null when it is a letter or an expression. */
export function readNumber(label: string | undefined): number | null {
  if (!label) return null;
  const s = label.replace(/\$|\s/g, '').replace(/\\sqrt\{?(\d+(?:\.\d+)?)\}?/g, '√$1').replace(/\^?\{?\\circ\}?|°/g, '').replace(/(cm|mm|km|m|in|ft|units?)$/i, '');
  const m = /^(\d+(?:\.\d+)?)?(?:√(\d+(?:\.\d+)?))?$/.exec(s);
  if (!m || (!m[1] && !m[2])) return null;
  return (m[1] ? Number(m[1]) : 1) * (m[2] ? Math.sqrt(Number(m[2])) : 1);
}

type Seg = Exclude<NonNullable<GeometryFigure['segments']>[number], [string, string]>;
export const segment = (s: NonNullable<GeometryFigure['segments']>[number]): Seg => (Array.isArray(s) ? { ends: s } : s);

/** What the labels claim that the drawing does not show. Empty means drawn to scale. */
export function disagreements(fig: GeometryFigure, at: Map<string, XY>): string[] {
  const out: string[] = [];
  const known: { name: string; k: number; says: number }[] = [];
  for (const raw of fig.segments ?? []) {
    const s = segment(raw), n = readNumber(s.label), a = at.get(s.ends[0]), b = at.get(s.ends[1]);
    if (n && a && b) known.push({ name: s.ends.join(''), k: distance(a, b) / n, says: n });
  }
  for (const c of fig.circles ?? []) { const n = readNumber(c.label); if (n) known.push({ name: `the radius at ${c.center}`, k: radiusOf(c, at) / n, says: n }); }
  const k = known[0]?.k;
  for (const x of known) if (k && Math.abs(x.k / k - 1) > 0.02) out.push(`${x.name} is labelled ${num(x.says)} but is drawn ${num((x.k * x.says) / k)} long next to ${known[0]!.name}.`);
  for (const a of fig.angles ?? []) {
    const o = at.get(a.at), p = at.get(a.from), q = at.get(a.to);
    if (!o || !p || !q) continue;
    const real = a.reflex ? 360 - angleAt(o, p, q) : angleAt(o, p, q), says = a.right ? 90 : readNumber(a.label);
    if (says !== null && Math.abs(says - real) > 1) out.push(`Angle ${a.from}${a.at}${a.to} is ${a.right ? 'marked as a right angle' : `labelled ${num(says)}`} but measures ${num(real)} degrees.`);
  }
  return out;
}
