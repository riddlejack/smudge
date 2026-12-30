/* Puts labels where nothing is in the way. Every label brings its possible spots, best first; the cheapest clear one wins. */
export interface Box { x: number; y: number; w: number; h: number }
/** The label's centre. A spot away from its thing says where to draw a thin line back to. */
export interface Spot { x: number; y: number; cost: number; lead?: { x: number; y: number } }
export interface Line { x1: number; y1: number; x2: number; y2: number }
export interface Ring { x: number; y: number; r: number }
export interface Obstacles { lines: Line[]; rings?: Ring[]; dots?: { x: number; y: number; r: number }[]; bounds?: Box }

export const boxAt = (s: { x: number; y: number }, w: number, h: number): Box => ({ x: s.x - w / 2, y: s.y - h / 2, w, h });

/** Whether two lines cross, ends excluded. */
export function crosses(a: Line, b: Line): boolean {
  const side = (l: Line, x: number, y: number) => (l.x2 - l.x1) * (y - l.y1) - (l.y2 - l.y1) * (x - l.x1);
  return side(a, b.x1, b.y1) * side(a, b.x2, b.y2) < -1e-6 && side(b, a.x1, a.y1) * side(b, a.x2, a.y2) < -1e-6;
}

/** How far a point is from a line. */
export function away(l: Line, x: number, y: number): number {
  const dx = l.x2 - l.x1, dy = l.y2 - l.y1, t = Math.max(0, Math.min(1, ((x - l.x1) * dx + (y - l.y1) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(x - l.x1 - t * dx, y - l.y1 - t * dy);
}

export const overlap = (a: Box, b: Box, gap = 0) =>
  Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) + gap) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y) + gap);

/** Length of the line inside the box (Liang-Barsky). */
export function inside(l: Line, b: Box): number {
  const dx = l.x2 - l.x1, dy = l.y2 - l.y1;
  let t0 = 0, t1 = 1;
  for (const [p, q] of [[-dx, l.x1 - b.x], [dx, b.x + b.w - l.x1], [-dy, l.y1 - b.y], [dy, b.y + b.h - l.y1]] as const) {
    if (p === 0) { if (q < 0) return 0; continue; }
    const r = q / p;
    if (p < 0) t0 = Math.max(t0, r); else t1 = Math.min(t1, r);
    if (t0 >= t1) return 0;
  }
  return Math.hypot(dx, dy) * (t1 - t0);
}

function ringHits(r: Ring, b: Box): boolean {
  const cx = Math.max(b.x, Math.min(r.x, b.x + b.w)), cy = Math.max(b.y, Math.min(r.y, b.y + b.h));
  const near = Math.hypot(cx - r.x, cy - r.y);
  const far = Math.max(...[[b.x, b.y], [b.x + b.w, b.y], [b.x, b.y + b.h], [b.x + b.w, b.y + b.h]].map(([x, y]) => Math.hypot(x! - r.x, y! - r.y)));
  return near < r.r && far > r.r;
}

export function price(b: Box, o: Obstacles, others: Box[]): number {
  let c = 0;
  for (const l of o.lines) { const n = inside(l, b); if (n > 0) c += 60 + n * 3; }
  for (const r of o.rings ?? []) if (ringHits(r, b)) c += 80;
  for (const d of o.dots ?? []) if (overlap(b, { x: d.x - d.r, y: d.y - d.r, w: d.r * 2, h: d.r * 2 }) > 0) c += 120;
  for (const x of others) { const n = overlap(b, x, 3); if (n > 0) c += 400 + n; }
  if (o.bounds) {
    const B = o.bounds, out = Math.max(0, B.x - b.x) + Math.max(0, B.y - b.y) + Math.max(0, b.x + b.w - B.x - B.w) + Math.max(0, b.y + b.h - B.y - B.h);
    if (out > 0) c += 300 + out * 10;
  }
  return c;
}

export function place(labels: { w: number; h: number; spots: Spot[] }[], o: Obstacles, taken: Box[] = []): { box: Box; cost: number; lead?: { x: number; y: number } | undefined }[] {
  const at: ({ box: Box; cost: number; lead?: Spot['lead'] } | null)[] = labels.map(() => null);
  for (let pass = 0; pass < 3; pass++) {
    let moved = false;
    labels.forEach((l, i) => {
      const others = [...taken, ...at.flatMap((a, j) => (a && j !== i ? [a.box] : []))];
      let best: { box: Box; cost: number; lead?: Spot['lead'] } | null = null;
      for (const s of l.spots) {
        const box = boxAt(s, l.w, l.h), cost = s.cost + price(box, o, others);
        if (!best || cost < best.cost - 1e-6) best = { box, cost, lead: s.lead };
      }
      if (best && (!at[i] || best.box.x !== at[i]!.box.x || best.box.y !== at[i]!.box.y)) { at[i] = best; moved = true; }
    });
    if (!moved) break;
  }
  return at.map((a, i) => a ?? { box: boxAt({ x: 0, y: 0 }, labels[i]!.w, labels[i]!.h), cost: 1e9 });
}
