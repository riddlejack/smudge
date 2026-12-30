import type { AxisSpec, PlotFigure, Tone } from '../types';
import { compile, condition, curve, type Curve } from './expr';
import { crosses, inside, overlap, place, type Line, type Spot } from './place';
import { FigureError } from './solve';
import { catColour, show, Sized, T, ticks, widthOf } from './parts';

const tone = (t: Tone | undefined, i: number) => (t === 'second' ? 'var(--cat-3)' : t === 'missed' ? 'var(--missed)' : t === 'quiet' ? 'var(--ink-muted)' : t === 'accent' ? 'var(--accent)' : catColour(i));
export const axis = (a: AxisSpec | [number, number] | undefined): AxisSpec => (Array.isArray(a) ? { min: a[0], max: a[1] } : (a ?? {}));

export function Plot({ spec, large }: { spec: PlotFigure; large?: boolean }) {
  return <Sized max={large ? 660 : 440}>{(w) => <Drawing spec={spec} width={w} height={large ? Math.min(410, w * 0.72) : Math.min(320, w * 0.76)} />}</Sized>;
}

function Drawing({ spec, width, height }: { spec: PlotFigure; width: number; height: number }) {
  const curves = (spec.functions ?? []).map((f) => ({ f, c: curve(f.expr) }));
  const pts = spec.points ?? [];
  if (!curves.length && !pts.length && !spec.regions?.length) throw new FigureError('The plot has nothing to draw.');
  for (const p of pts) if (!Number.isFinite(p.x) || !Number.isFinite(p.y)) throw new FigureError('A point on the plot needs an x and a y.');
  const ax = axis(spec.x), ay = axis(spec.y);

  let [x0, x1] = range(ax, [...pts.map((p) => p.x), ...curves.flatMap(({ f, c }) => (c.type === 'x' ? [c.at] : (f.domain ?? [])))], [-6, 6]);
  const N = Math.max(160, Math.round(width));
  const seen: number[] = [];
  if (ay.min === undefined || ay.max === undefined) for (const { f, c } of curves) if (c.type === 'y') for (let i = 0; i <= 80; i++) { const x = x0 + ((x1 - x0) * i) / 80; if (!f.domain || (x >= f.domain[0] && x <= f.domain[1])) { const y = c.f(x); if (Number.isFinite(y)) seen.push(y); } }
  seen.sort((a, b) => a - b);
  // A steep curve should not flatten the rest: ignore the outer few per cent when it runs off.
  const lo = seen[Math.floor(seen.length * 0.04)], hi = seen[Math.floor(seen.length * 0.96)];
  let [y0, y1] = range(ay, [...pts.map((p) => p.y), ...(lo !== undefined && hi !== undefined ? [lo, hi, ...(lo > 0 && lo < (hi - lo) ? [0] : [])] : [])], [-6, 6]);

  const pad = { l: 12, r: 14, t: 16, b: 12 };
  if (y0 >= 0 || y0 > -(y1 - y0) * 0.04) pad.b = 26;
  if (x0 >= 0 || x0 > -(x1 - x0) * 0.04) pad.l = 34;
  if (ay.label) pad.t = 26;
  if (ax.label) pad.r = Math.min(80, widthOf(ax.label, 12) + 14);
  const w = width - pad.l - pad.r, h = height - pad.t - pad.b;
  if (spec.equal) {
    const kx = w / (x1 - x0), ky = h / (y1 - y0);
    if (kx > ky) { const extra = (w / ky - (x1 - x0)) / 2; x0 -= extra; x1 += extra; } else { const extra = (h / kx - (y1 - y0)) / 2; y0 -= extra; y1 += extra; }
  }
  const X = (x: number) => pad.l + ((x - x0) / (x1 - x0)) * w, Y = (y: number) => pad.t + ((y1 - y) / (y1 - y0)) * h;
  const ox = X(Math.min(x1, Math.max(x0, 0))), oy = Y(Math.min(y1, Math.max(y0, 0)));
  const tx = ticks(x0, x1, w / 52, ax.step), ty = ticks(y0, y1, h / 38, ay.step);
  const thin = <A,>(list: A[], room: number) => { const every = Math.ceil((list.length * room) / 1); return every > 1 ? list.filter((_, i) => i % every === 0) : list; };
  const lx = thin(tx, Math.max(...tx.map((t) => widthOf(show(t), 11))) / w + 10 / w), ly = thin(ty, 15 / h);

  const drawn = curves.map(({ f, c }) => (c.type === 'x' ? [[{ x: X(c.at), y: pad.t }, { x: X(c.at), y: pad.t + h }]] : trace(c, f.domain)));
  function trace(c: Extract<Curve, { type: 'y' }>, domain?: [number, number]) {
    const a = Math.max(x0, domain?.[0] ?? x0), b = Math.min(x1, domain?.[1] ?? x1);
    const runs: { x: number; y: number }[][] = [];
    let run: { x: number; y: number }[] = [], was: number | null = null;
    for (let i = 0; i <= N; i++) {
      const x = a + ((b - a) * i) / N, y = c.f(x);
      const jump = was !== null && Number.isFinite(y) && Math.abs(y - was) > (y1 - y0) && jumps(c, a + ((b - a) * (i - 1)) / N, x);
      if (!Number.isFinite(y) || jump) { if (run.length > 1) runs.push(run); run = []; }
      if (Number.isFinite(y)) run.push({ x: X(x), y: Math.max(-2000, Math.min(4000, Y(y))) });
      was = Number.isFinite(y) ? y : null;
    }
    if (run.length > 1) runs.push(run);
    return runs;
  }
  function jumps(c: Extract<Curve, { type: 'y' }>, a: number, b: number) { // a real break stays a break however closely one looks
    let l = a, r = b;
    for (let i = 0; i < 30; i++) { const m = (l + r) / 2, yl = c.f(l), ym = c.f(m), yr = c.f(r); if (!Number.isFinite(ym)) return true; if (Math.abs(ym - yl) > Math.abs(yr - ym)) r = m; else l = m; }
    return Math.abs(c.f(r) - c.f(l)) > (y1 - y0) / 4;
  }

  const regions = (spec.regions ?? []).map((r) => {
    if ('where' in r) return { r, d: strip(condition(r.where).map((b) => ({ ...b }))) };
    if (!Array.isArray(r.between) || r.between.length !== 2) throw new FigureError('A region needs "where", or "between" with two curves.');
    const f = compileY(r.between[0]), g = compileY(r.between[1]);
    return { r, d: ribbon((x) => (r.domain && (x < r.domain[0] || x > r.domain[1]) ? null : [Math.min(f(x), g(x)), Math.max(f(x), g(x))])) };
  });
  function compileY(s: string) { const c = curve(s); return c.type === 'y' ? c.f : compile(s); }
  function strip(bounds: ReturnType<typeof condition>) {
    return ribbon((x) => {
      let a = y0, b = y1;
      for (const c of bounds) {
        const v = c.f(x);
        if (c.axis === 'x') { if (c.op === '>' ? x < v : x > v) return null; }
        else if (!Number.isFinite(v)) return null;
        else if (c.op === '>') a = Math.max(a, v); else b = Math.min(b, v);
      }
      return a < b ? [a, b] : null;
    });
  }
  function ribbon(at: (x: number) => [number, number] | null) {
    let d = '', top: string[] = [], bottom: string[] = [], area = 0, cx = 0, cy = 0;
    const flush = () => { if (top.length > 1) d += `M${top.join('L')}L${bottom.reverse().join('L')}Z`; top = []; bottom = []; };
    for (let i = 0; i <= N; i++) {
      const x = x0 + ((x1 - x0) * i) / N, s = at(x);
      if (!s || !s.every(Number.isFinite)) { flush(); continue; }
      const a = Math.max(y0, Math.min(y1, s[0])), b = Math.max(y0, Math.min(y1, s[1]));
      top.push(`${X(x).toFixed(1)} ${Y(b).toFixed(1)}`); bottom.push(`${X(x).toFixed(1)} ${Y(a).toFixed(1)}`);
      area += b - a; cx += X(x) * (b - a); cy += Y((a + b) / 2) * (b - a);
    }
    flush();
    return { d, x: area ? cx / area : X((x0 + x1) / 2), y: area ? cy / area : Y((y0 + y1) / 2) };
  }

  // Labels keep off every curve and axis.
  const lines: Line[] = [{ x1: pad.l, y1: oy, x2: pad.l + w, y2: oy }, { x1: ox, y1: pad.t, x2: ox, y2: pad.t + h }];
  for (const runs of drawn) for (const r of runs) for (let i = 0; i < r.length - 1; i += 4) { const a = r[i]!, b = r[Math.min(r.length - 1, i + 4)]!; lines.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y }); }
  const labels: { text: string; w: number; h: number; spots: Spot[]; fill?: string }[] = [];
  pts.forEach((p, i) => {
    if (!p.label) return;
    const wide = widthOf(p.label, 12) + 6, x = X(p.x), y = Y(p.y);
    const spots: Spot[] = [];
    for (let j = 0; j < 16; j++) { const t = -Math.PI / 4 + (j * Math.PI) / 8, c = Math.cos(t), s = Math.sin(t); for (const far of [4, 8, 12, 18]) {
      // The box touches a ring of `far` around the dot. Behind a line it would seem to name something else.
      const reach = far + Math.min(wide / 2 / Math.max(1e-6, Math.abs(c)), 8 / Math.max(1e-6, Math.abs(s))), to = { x: x + c * reach, y: y + s * reach };
      const cut = lines.some((l) => crosses({ x1: x + c * 4, y1: y + s * 4, x2: to.x, y2: to.y }, l));
      spots.push({ ...to, cost: Math.min(j, 16 - j) + far / 2 + (cut ? 200 : 0) });
    } }
    labels.push({ text: p.label, w: wide, h: 16, spots, ...(p.tone ? { fill: tone(p.tone, i) } : {}) });
  });
  curves.forEach(({ f }, i) => {
    if (!f.label) return;
    const wide = widthOf(f.label, 12, 600) + 6, spots: Spot[] = [];
    const inView = drawn[i]!.flat().filter((p) => p.y > pad.t + 6 && p.y < pad.t + h - 6);
    for (let j = 0; j < 14; j++) { const p = inView[Math.floor(inView.length * (0.97 - j * 0.07))]; if (p) for (const [dx, dy, c] of [[0, -14, 0], [wide / 2 + 9, 0, 0], [-wide / 2 - 9, 0, 0], [0, 14, 1], [wide / 2 + 4, -12, 1], [-wide / 2 - 4, -12, 1], [wide / 2 + 4, 13, 2], [-wide / 2 - 4, 13, 2]] as const) spots.push({ x: p.x + dx, y: p.y + dy, cost: j * 2 + c }); }
    labels.push({ text: f.label, w: wide, h: 16, spots: spots.length ? spots : [{ x: pad.l + w - wide / 2, y: pad.t + 10, cost: 0 }], fill: tone(f.tone, i) });
  });
  regions.forEach(({ r, d }) => { if (r.label) labels.push({ text: r.label, w: widthOf(r.label, 12) + 6, h: 16, spots: [0, 1, 2, 3, 4].flatMap((ring) => Array.from({ length: ring ? 12 : 1 }, (_, i) => ({ x: d.x + Math.cos(i * Math.PI / 6) * ring * 11, y: d.y + Math.sin(i * Math.PI / 6) * ring * 9, cost: ring * 5 }))) }); });
  const put = place(labels, { lines, dots: pts.map((p) => ({ x: X(p.x), y: Y(p.y), r: 4 })), bounds: { x: 0, y: 0, w: width, h: height } });
  // Axis numbers give way to labels and curves: a little along, across the axis, or not at all.
  const near: Line[] = drawn.flat().flatMap((r) => r.slice(1).map((q, i) => ({ x1: r[i]!.x, y1: r[i]!.y, x2: q.x, y2: q.y }))), taken = put.map((q) => q.box);
  const numbers = [
    ...lx.filter((t) => !(Math.abs(t) < 1e-12 && y0 < 0 && x0 < 0)).map((t) => { const tw = widthOf(show(t), 11), x = X(t), j = tw / 2 + 6; return { t, tw, spots: [[x, oy + 12], [x - j, oy + 12], [x + j, oy + 12], [x, oy - 11], [x - j, oy - 11], [x + j, oy - 11]] }; }),
    ...ly.filter((t) => !(Math.abs(t) < 1e-12 && (x0 < 0 || y0 >= 0))).map((t) => { const tw = widthOf(show(t), 11), y = Y(t), l = ox - 7 - tw / 2, r = ox + 7 + tw / 2; return { t, tw, spots: [[l, y], [l, y - 10], [l, y + 10], [r, y], [r, y - 10], [r, y + 10]] }; }),
  ].flatMap(({ t, tw, spots }) => {
    for (const [x, y] of spots as [number, number][]) {
      const b = { x: x - tw / 2 - 1, y: y - 7, w: tw + 2, h: 14 };
      if (b.x < 0 || b.y < 0 || b.x + b.w > width || b.y + b.h > height || near.some((l) => inside(l, b) > 0) || taken.some((o) => overlap(o, b) > 0)) continue;
      taken.push(b);
      return [{ t, x, y }];
    }
    return [];
  });

  return (
    <svg className="ck-draw ck-plot" viewBox={`0 0 ${width} ${height}`} width={width} height={height} role="img" aria-label={spec.caption ?? `Graph of ${[...curves.map((c) => c.f.label ?? c.f.expr), ...pts.map((p) => `the point ${show(p.x)}, ${show(p.y)}`)].join(', ')}`}>
      {tx.map((t) => <line key={`x${t}`} className="ck-grid" x1={X(t)} x2={X(t)} y1={pad.t} y2={pad.t + h} />)}
      {ty.map((t) => <line key={`y${t}`} className="ck-grid" x1={pad.l} x2={pad.l + w} y1={Y(t)} y2={Y(t)} />)}
      {regions.map(({ d }, i) => <path key={i} d={d.d} className="ck-region" />)}
      <line className="ck-axis" x1={pad.l} x2={pad.l + w} y1={oy} y2={oy} />
      <line className="ck-axis" x1={ox} x2={ox} y1={pad.t} y2={pad.t + h} />
      <svg x={pad.l} y={pad.t} width={w} height={h} viewBox={`${pad.l} ${pad.t} ${w} ${h}`}>
        {drawn.map((runs, i) => runs.map((r, j) => <polyline key={`${i}-${j}`} className="ck-curve" points={straighten(r).map((p) => `${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(' ')} style={{ stroke: tone(curves[i]!.f.tone, i) }} strokeDasharray={curves[i]!.f.dash ? '6 4' : undefined} />))}
      </svg>
      {numbers.map((l, i) => <T key={`n${i}`} className="ck-tick" x={l.x} y={l.y} text={show(l.t)} size={11} />)}
      {ax.label ? <T className="ck-axislabel" x={pad.l + w + 7} y={oy} text={ax.label} size={12} anchor="start" /> : null}
      {ay.label ? <T className="ck-axislabel" x={Math.max(ox, widthOf(ay.label, 12) / 2 + 2)} y={pad.t - 12} text={ay.label} size={12} /> : null}
      {pts.map((p, i) => <circle key={i} cx={X(p.x)} cy={Y(p.y)} r={4} className={p.open ? 'ck-ptopen' : 'ck-pt'} style={{ '--c': tone(p.tone ?? 'accent', i) } as React.CSSProperties} />)}
      {labels.map((l, i) => <T key={i} className="ck-g-label" x={put[i]!.box.x + l.w / 2} y={put[i]!.box.y + l.h / 2} text={l.text} size={12} style={l.fill ? { fill: l.fill } : undefined} />)}
    </svg>
  );
}

/** Points that lie on the line between their neighbours only blur it. */
function straighten(r: { x: number; y: number }[]) {
  const out = [r[0]!];
  for (let i = 1; i < r.length - 1; i++) {
    const a = out.at(-1)!, b = r[i]!, c = r[i + 1]!;
    if (Math.abs((c.x - a.x) * (b.y - a.y) - (b.x - a.x) * (c.y - a.y)) > 0.02 * Math.hypot(c.x - a.x, c.y - a.y)) out.push(b);
  }
  return [...out, r.at(-1)!];
}

function range(a: AxisSpec, values: number[], fallback: [number, number]): [number, number] {
  let lo = a.min ?? (values.length ? Math.min(...values) : fallback[0]), hi = a.max ?? (values.length ? Math.max(...values) : fallback[1]);
  if (a.min === undefined && a.max === undefined && values.length && lo === hi) { lo -= 5; hi += 5; }
  const extra = (hi - lo) * 0.12;
  if (a.min === undefined && values.length) lo = lo >= 0 && lo - extra < 0 ? 0 : lo - extra;
  if (a.max === undefined && values.length) hi += extra;
  if (!(hi > lo) || !Number.isFinite(hi - lo)) throw new FigureError(`An axis runs from ${lo} to ${hi}. The end must be larger than the start.`);
  return [lo, hi];
}
