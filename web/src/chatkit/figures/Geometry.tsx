import type { GeometryFigure } from '../types';
import { away, crosses, place, type Box, type Line, type Obstacles, type Ring, type Spot } from './place';
import { angleAt, disagreements, FigureError, radiusOf, segment, solve, type XY } from './solve';
import { Sized, T, widthOf } from './parts';

const NAME = 14, SIDE = 13, H = 17;

export function Geometry({ spec, large }: { spec: GeometryFigure; large?: boolean }) {
  return <Sized max={large ? 640 : 380}>{(w) => <Drawing spec={spec} width={w} height={large ? 400 : Math.min(300, w * 0.8)} />}</Sized>;
}

function Drawing({ spec, width, height }: { spec: GeometryFigure; width: number; height: number }) {
  const at = solve(spec);
  const get = (n: string): XY => { const p = at.get(n); if (!p) throw new FigureError(`${n} is not a point in the figure.`); return p; };
  const circles = (spec.circles ?? []).map((c) => ({ c, o: get(c.center), r: radiusOf(c, at) }));

  // What has to fit, in the figure's own units.
  const xs: number[] = [], ys: number[] = [];
  const see = (x: number, y: number) => { xs.push(x); ys.push(y); };
  if (spec.view) { see(spec.view[0], spec.view[1]); see(spec.view[2], spec.view[3]); }
  else { for (const p of at.values()) see(p[0], p[1]); for (const { o, r } of circles) { see(o[0] - r, o[1] - r); see(o[0] + r, o[1] + r); } }
  const x0 = Math.min(...xs), y1 = Math.max(...ys), dx = Math.max(...xs) - x0, dy = y1 - Math.min(...ys);
  const k = Math.min((width - 64) / (dx || 1), (height - 56) / (dy || 1));
  if (!Number.isFinite(k) || k <= 0) throw new FigureError('The figure has no size.');
  const X = (x: number) => (x - x0) * k, Y = (y: number) => (y1 - y) * k;
  const px = (n: string) => { const p = get(n); return { x: X(p[0]), y: Y(p[1]) }; };

  // Lines first: everything else keeps clear of them.
  const obstacles: Obstacles = { lines: [], rings: [], dots: [] };
  const lines = obstacles.lines, rings = obstacles.rings as Ring[];
  const segs = (spec.segments ?? []).map((raw) => {
    const s = segment(raw), a = px(s.ends[0]), b = px(s.ends[1]), len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    const more = s.extend ? Math.min(34, len * 0.35) : 0, ux = (b.x - a.x) / len, uy = (b.y - a.y) / len;
    const p = s.extend === 'both' || s.extend === 'start' ? { x: a.x - ux * more, y: a.y - uy * more } : a;
    const q = s.extend === 'both' || s.extend === 'end' ? { x: b.x + ux * more, y: b.y + uy * more } : b;
    lines.push({ x1: p.x, y1: p.y, x2: q.x, y2: q.y });
    return { s, a, b, p, q, len, ux, uy };
  });
  const polys = (spec.polygons ?? []).map((g) => {
    const ps = g.points.map(px);
    if (ps.length < 3) throw new FigureError('A polygon needs three points or more.');
    ps.forEach((a, i) => { const b = ps[(i + 1) % ps.length]!; if (!lines.some((l) => same(l, a, b))) lines.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y }); });
    return { g, ps };
  });
  for (const { o, r } of circles) rings.push({ x: X(o[0]), y: Y(o[1]), r: r * k });

  const names = [...at.keys()];
  const mid = { x: names.reduce((s, n) => s + px(n).x, 0) / names.length, y: names.reduce((s, n) => s + px(n).y, 0) / names.length };
  const marks = new Map((spec.marks ?? []).map((m) => [m.point, m]));
  for (const m of marks.keys()) get(m);
  const dots = names.filter((n) => marks.get(n)?.dot || (!marks.has(n) && lonely(n))).map((n) => ({ ...px(n), r: 2.6 }));
  function lonely(n: string) { // a point nothing touches would be invisible without a dot
    return !(spec.segments ?? []).some((s) => segment(s).ends.includes(n)) && !(spec.polygons ?? []).some((g) => g.points.includes(n));
  }
  obstacles.dots = dots;

  const labels: { w: number; h: number; spots: Spot[]; text: string; size: number; kind: 'name' | 'side' | 'angle' | 'free'; of?: string | undefined }[] = [];
  const add = (text: string, size: number, kind: (typeof labels)[number]['kind'], spots: Spot[], of?: string) => labels.push({ text, size, kind, of, w: widthOf(text, size, kind === 'name' ? 600 : 500) + 4, h: H - 1, spots });

  const sides = [...lines]; // before the arcs
  const seenAt = new Map<string, number>();
  const angles = (spec.angles ?? []).map((a) => {
    const o = px(a.at), p = px(a.from), q = px(a.to);
    const t1 = Math.atan2(p.y - o.y, p.x - o.x), t2 = Math.atan2(q.y - o.y, q.x - o.x);
    let sweep = t2 - t1;
    while (sweep <= -Math.PI) sweep += 2 * Math.PI;
    while (sweep > Math.PI) sweep -= 2 * Math.PI;
    if (a.reflex) sweep = sweep > 0 ? sweep - 2 * Math.PI : sweep + 2 * Math.PI;
    const wide = Math.abs(sweep), room = Math.min(Math.hypot(p.x - o.x, p.y - o.y), Math.hypot(q.x - o.x, q.y - o.y));
    const nth = seenAt.get(a.at) ?? 0;
    seenAt.set(a.at, nth + 1);
    const right = a.right ?? false;
    const r = right ? Math.min(12, room * 0.3) : Math.min(room * 0.45, (wide < 0.6 ? 34 : wide < 1 ? 26 : 20) + nth * 5);
    if (a.label) {
      const m = t1 + sweep / 2, w = widthOf(a.label, SIDE) + 4;
      const spots: Spot[] = [];
      for (const [turn, more] of [[0, 0], [0.18, 2], [-0.18, 2]] as const) {
        const dir = m + turn * sweep;
        const reach = (Math.abs(Math.cos(dir)) * w + Math.abs(Math.sin(dir)) * (H - 2)) / 2;
        for (let step = 0; step < 8; step++) {
          const x = o.x + Math.cos(dir) * (r + 4 + reach + step * 6), y = o.y + Math.sin(dir) * (r + 4 + reach + step * 6);
          // Past another line it would name the wrong angle.
          const hidden = lines.some((l) => crosses({ x1: o.x + Math.cos(dir) * 2, y1: o.y + Math.sin(dir) * 2, x2: x, y2: y }, l));
          spots.push({ x, y, cost: more + step * 4 + (hidden ? 150 : 0) });
        }
      }
      // No room inside: outside, with a thin line back to the arc.
      const arcMid = { x: o.x + Math.cos(m) * r, y: o.y + Math.sin(m) * r };
      for (let i = 0; i < 16; i++) for (const far of [30, 42, 56]) { const dir = (i * Math.PI) / 8; spots.push({ x: arcMid.x + Math.cos(dir) * (far + w / 4), y: arcMid.y + Math.sin(dir) * far, cost: 48 + far / 4, lead: arcMid }); }
      add(a.label, SIDE, 'angle', spots);
    }
    return { a, o, t1, sweep, r, right };
  });

  for (const { o, t1, sweep, r } of angles) for (let i = 0; i < 4; i++) { // labels keep off the arcs too
    const p = t1 + (sweep * i) / 4, q = t1 + (sweep * (i + 1)) / 4;
    lines.push({ x1: o.x + Math.cos(p) * r, y1: o.y + Math.sin(p) * r, x2: o.x + Math.cos(q) * r, y2: o.y + Math.sin(q) * r });
  }

  for (const { s, a, b, p, q, len, ux, uy } of segs) {
    if (!s.label) continue;
    const w = widthOf(s.label, SIDE) + 4, reach = (Math.abs(uy) * w + Math.abs(ux) * (H - 2)) / 2 + 5 + (s.ticks || s.arrows ? 4 : 0);
    // Outside of the figure first.
    const cx = (a.x + b.x) / 2, cy = (a.y + b.y) / 2, side = (cx + uy - mid.x) ** 2 + (cy - ux - mid.y) ** 2 >= (cx - uy - mid.x) ** 2 + (cy + ux - mid.y) ** 2 ? 1 : -1;
    // Nearly as close to another line, it would name the wrong side.
    const own = sides.find((l) => same(l, p, q))!, doubtful = (x: number, y: number) => { const d = away(own, x, y) + 8; return sides.some((l) => l !== own && away(l, x, y) < d); };
    const spots: Spot[] = [];
    for (const [dir, c0] of [[side, 0], [-side, 9]] as const) for (const [t, c1] of [[0.5, 0], [0.42, 2], [0.58, 2], [0.34, 5], [0.66, 5], [0.25, 9], [0.75, 9]] as const) for (const far of [0, 5, 12]) {
      spots.push({ x: a.x + ux * len * t + uy * dir * (reach + far), y: a.y + uy * len * t - ux * dir * (reach + far), cost: c0 + c1 + far + (doubtful(a.x + ux * len * t + uy * dir * (reach + far), a.y + uy * len * t - ux * dir * (reach + far)) ? 60 : 0) });
    }
    for (let i = 0; i < 16; i++) for (const far of [34, 48, 62]) { const t = (i * Math.PI) / 8; spots.push({ x: cx + Math.cos(t) * (far + w / 4), y: cy + Math.sin(t) * far, cost: 48 + far / 4, lead: { x: cx, y: cy } }); }
    add(s.label, SIDE, 'side', spots, s.ends.join(''));
  }
  for (const { c, o, r } of circles) if (c.label) {
    const R = r * k, w = widthOf(c.label, SIDE) + 4;
    add(c.label, SIDE, 'side', [45, 135, 225, 315, 0, 90, 180, 270].flatMap((d, i) => [1, -1].map((s) => ({ x: X(o[0]) + Math.cos(d * Math.PI / 180) * (R + s * (w / 2 + 6)), y: Y(o[1]) - Math.sin(d * Math.PI / 180) * (R + s * 13), cost: i + (s < 0 ? 12 : 0) }))));
  }
  for (const { g, ps } of polys) if (g.label) {
    const c = { x: ps.reduce((s, p) => s + p.x, 0) / ps.length, y: ps.reduce((s, p) => s + p.y, 0) / ps.length };
    add(g.label, SIDE, 'free', [[0, 0], [0, 14], [0, -14], [16, 0], [-16, 0], [0, 28], [0, -28]].map(([x, y], i) => ({ x: c.x + x!, y: c.y + y!, cost: i * 3 })));
  }
  for (const n of names) {
    const m = marks.get(n), text = m?.label === false ? '' : (m?.label ?? n);
    if (!text) continue;
    const p = px(n), w = widthOf(text, NAME, 600) + 4;
    const rays = lines.flatMap((l) => [[l.x1, l.y1, l.x2, l.y2], [l.x2, l.y2, l.x1, l.y1]].filter(([x, y]) => Math.hypot(x! - p.x, y! - p.y) < 0.5).map(([x, y, u, v]) => Math.atan2(v! - y!, u! - x!)));
    const from = rays.length ? rays : [Math.atan2(mid.y - p.y, mid.x - p.x)];
    const spots: Spot[] = [];
    for (let i = 0; i < 24; i++) {
      const t = (i / 24) * 2 * Math.PI, clear = Math.min(...from.map((r) => Math.abs(Math.atan2(Math.sin(t - r), Math.cos(t - r)))));
      const reach = 1 / Math.max(Math.abs(Math.cos(t)) / (w / 2 + 3), Math.abs(Math.sin(t)) / (H / 2 + 1));
      for (const far of [2, 7]) spots.push({ x: p.x + Math.cos(t) * (reach + far), y: p.y + Math.sin(t) * (reach + far), cost: (Math.PI - clear) * 9 + far });
    }
    add(text, NAME, 'name', spots);
  }
  for (const l of spec.labels ?? []) {
    const p = typeof l.at === 'string' ? px(l.at) : { x: X(l.at[0]), y: Y(l.at[1]) };
    add(l.text, SIDE, 'free', typeof l.at === 'string' ? [[0, -18], [0, 18], [20, 0], [-20, 0]].map(([x, y], i) => ({ x: p.x + x! + Math.sign(x!) * widthOf(l.text, SIDE) / 2, y: p.y + y!, cost: i })) : [[0, 0], [0, -10], [0, 10], [10, 0], [-10, 0]].map(([x, y], i) => ({ x: p.x + x!, y: p.y + y!, cost: i * 4 })));
  }

  const put = place(labels, obstacles);

  // The picture is exactly as big as what is in it.
  const all: Box[] = [...put.map((p) => p.box), ...lines.map((l) => ({ x: Math.min(l.x1, l.x2), y: Math.min(l.y1, l.y2), w: Math.abs(l.x2 - l.x1), h: Math.abs(l.y2 - l.y1) })), ...rings.map((r) => ({ x: r.x - r.r, y: r.y - r.r, w: 2 * r.r, h: 2 * r.r })), ...dots.map((d) => ({ x: d.x - d.r, y: d.y - d.r, w: 2 * d.r, h: 2 * d.r }))];
  const L = Math.min(...all.map((b) => b.x)) - 4, Top = Math.min(...all.map((b) => b.y)) - 4;
  const W = Math.max(...all.map((b) => b.x + b.w)) + 4 - L, HH = Math.max(...all.map((b) => b.y + b.h)) + 4 - Top;
  const off = spec.to_scale === false || (spec.to_scale === undefined && disagreements(spec, at).length > 0);

  return (
    <>
      <svg className="ck-draw" viewBox={`${L} ${Top} ${W} ${HH}`} width={W} height={HH} role="img" aria-label={describe(spec, at)}>
        {polys.map(({ g, ps }, i) => <polygon key={i} points={ps.map((p) => `${p.x},${p.y}`).join(' ')} className={g.fill === 'quiet' ? 'ck-g-quiet' : g.fill ? 'ck-g-fill' : 'ck-g-none'} />)}
        {circles.map(({ c }, i) => <circle key={i} cx={rings[i]!.x} cy={rings[i]!.y} r={rings[i]!.r} className={c.fill ? 'ck-g-fill' : 'ck-g-none'} strokeDasharray={c.dash ? '5 4' : undefined} />)}
        {angles.map(({ a, o, t1, sweep, r, right }, i) => (right ? <path key={i} className="ck-g-mark" d={corner(o, t1, sweep, r)} /> : Array.from({ length: Math.min(3, a.arcs ?? 1) }, (_, j) => <path key={`${i}-${j}`} className="ck-g-mark" d={arc(o, t1, sweep, r - j * 3.5)} />)))}
        {segs.map(({ s, a, b, p, q, ux, uy }, i) => (
          <g key={i}>
            <line x1={p.x} y1={p.y} x2={q.x} y2={q.y} className={s.strong ? 'ck-g-line ck-g-strong' : 'ck-g-line'} strokeDasharray={s.dash ? '5 4' : undefined} />
            {s.extend ? [s.extend !== 'end' ? [p, -1] as const : null, s.extend !== 'start' ? [q, 1] as const : null].map((e, j) => (e ? <path key={j} className="ck-g-head" d={head(e[0], ux * e[1], uy * e[1])} /> : null)) : null}
            {Array.from({ length: Math.min(4, s.ticks ?? 0) }, (_, j) => { const d = (j - (Math.min(4, s.ticks!) - 1) / 2) * 4, x = (a.x + b.x) / 2 + ux * d, y = (a.y + b.y) / 2 + uy * d; return <line key={j} className="ck-g-line" x1={x - uy * 5} y1={y + ux * 5} x2={x + uy * 5} y2={y - ux * 5} />; })}
            {Array.from({ length: Math.min(3, s.arrows ?? 0) }, (_, j) => { const d = (j - (Math.min(3, s.arrows!) - 1) / 2) * 5, x = (a.x + b.x) / 2 + ux * d, y = (a.y + b.y) / 2 + uy * d; return <path key={j} className="ck-g-none" d={`M${x - ux * 4 - uy * 4} ${y - uy * 4 + ux * 4}L${x + ux * 2} ${y + uy * 2}L${x - ux * 4 + uy * 4} ${y - uy * 4 - ux * 4}`} />; })}
          </g>
        ))}
        {dots.map((d, i) => <circle key={i} cx={d.x} cy={d.y} r={d.r} className="ck-g-dot" />)}
        {put.map((p, i) => { if (!p.lead) return null; const b = p.box, x = Math.max(b.x, Math.min(p.lead.x, b.x + b.w)), y = Math.max(b.y + 1, Math.min(p.lead.y, b.y + b.h - 1)); return <line key={i} className="ck-g-lead" x1={x} y1={y} x2={p.lead.x} y2={p.lead.y} />; })}
        {labels.map((l, i) => <T key={i} x={put[i]!.box.x + l.w / 2} y={put[i]!.box.y + l.h / 2} text={l.text} size={l.size} data-of={l.of} className={l.kind === 'name' ? 'ck-g-name' : 'ck-g-label'} />)}
      </svg>
      {off ? <p className="ck-fignote">Not drawn to scale</p> : null}
    </>
  );
}

const same = (l: Line, a: { x: number; y: number }, b: { x: number; y: number }) => {
  const n = (x: number, y: number, u: number, v: number) => Math.hypot(x - u, y - v) < 0.5;
  return (n(l.x1, l.y1, a.x, a.y) && n(l.x2, l.y2, b.x, b.y)) || (n(l.x1, l.y1, b.x, b.y) && n(l.x2, l.y2, a.x, a.y));
};
const arc = (o: { x: number; y: number }, t: number, sweep: number, r: number) => `M${o.x + r * Math.cos(t)} ${o.y + r * Math.sin(t)}A${r} ${r} 0 ${Math.abs(sweep) > Math.PI ? 1 : 0} ${sweep > 0 ? 1 : 0} ${o.x + r * Math.cos(t + sweep)} ${o.y + r * Math.sin(t + sweep)}`;
const corner = (o: { x: number; y: number }, t: number, sweep: number, r: number) => { const u = t + sweep; return `M${o.x + r * Math.cos(t)} ${o.y + r * Math.sin(t)}L${o.x + r * (Math.cos(t) + Math.cos(u))} ${o.y + r * (Math.sin(t) + Math.sin(u))}L${o.x + r * Math.cos(u)} ${o.y + r * Math.sin(u)}`; };
const head = (p: { x: number; y: number }, ux: number, uy: number) => `M${p.x} ${p.y}L${p.x - ux * 8 - uy * 3.4} ${p.y - uy * 8 + ux * 3.4}L${p.x - ux * 8 + uy * 3.4} ${p.y - uy * 8 - ux * 3.4}Z`;

function describe(spec: GeometryFigure, at: Map<string, XY>): string {
  const sides = (spec.segments ?? []).map(segment).filter((s) => s.label).map((s) => `${s.ends.join('')} is ${s.label}`);
  const corners = (spec.angles ?? []).map((a) => `angle ${a.from}${a.at}${a.to} is ${a.right ? 'a right angle' : (a.label ?? `${Math.round(angleAt(at.get(a.at)!, at.get(a.from)!, at.get(a.to)!))} degrees`)}`);
  return [spec.caption ?? `Figure with points ${[...at.keys()].join(', ')}`, ...sides, ...corners].join('. ');
}
