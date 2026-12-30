/* The charts Today, Progress and Review share, drawn by hand. Every mark says its numbers on hover or focus, and a click opens the questions behind it.
   Pencil or blue is right, red is a miss, a pale rule is what it is measured against. With few answers a mark is hollow or shows its likely range. Motion runs once, when a chart is first seen. */
import './charts.css';
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import type { Range } from '../api/types';
import { place, type Box } from '../pages/home/facts';

export interface Mark { title: string; lines?: string[]; ids?: string[] }
type Open = (m: Mark) => void;

/** The width a chart really has, so its words keep their size on a phone. */
export function useWidth<T extends Element>(start = 460): [React.RefObject<T | null>, number] {
  const box = useRef<T>(null), [w, setW] = useState(start);
  useLayoutEffect(() => {
    if (!box.current) return;
    setW(Math.max(200, box.current.getBoundingClientRect().width));
    const o = new ResizeObserver(([e]) => setW(Math.max(200, e!.contentRect.width)));
    o.observe(box.current);
    return () => o.disconnect();
  }, []);
  return [box, w];
}
/** True from the first time it is on screen. */
function useSeen<T extends Element>(): [React.RefObject<T | null>, boolean] {
  const box = useRef<T>(null), [seen, set] = useState(false);
  useEffect(() => {
    if (!box.current) return;
    const o = new IntersectionObserver(([e]) => { if (e!.isIntersecting) { set(true); o.disconnect(); } }, { threshold: .15 });
    o.observe(box.current);
    return () => o.disconnect();
  }, []);
  return [box, seen];
}
const still = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
/** A number that counts to its new value, so a change is seen. */
export function Count({ value, show = String }: { value: number; show?: (n: number) => string }) {
  const [at, set] = useState(value), from = useRef(value);
  useEffect(() => {
    if (from.current === value || still()) { set(value); from.current = value; return; }
    const a = from.current, t0 = performance.now();
    let id = 0;
    const step = (t: number) => { const k = Math.min(1, (t - t0) / 500), e = 1 - (1 - k) ** 3; from.current = a + (value - a) * e; set(k < 1 ? from.current : value); if (k < 1) id = requestAnimationFrame(step); else from.current = value; };
    id = requestAnimationFrame(step);
    return () => cancelAnimationFrame(id);
  }, [value]);
  return <>{show(at)}</>;
}

interface Tip { x: number; y: number; m: Mark }
/** A chart's box: holds the tip, says when it is first seen, and gives its marks their handlers. */
export function Plot({ className = '', label, children, onOpen }: { className?: string; label: string; onOpen?: Open; children: (mark: (m: Mark) => Record<string, unknown>, /** Only the card, for a mark inside a row that is a button already. */ hover: (m: Mark) => Record<string, unknown>) => ReactNode }) {
  const [box, seen] = useSeen<HTMLDivElement>(), [tip, setTip] = useState<Tip>(), el = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {      // kept inside the chart, whatever its words come to
    const t = el.current, b = box.current;
    if (!t || !b || !tip) return;
    const w = t.offsetWidth, W = b.clientWidth;
    t.style.left = `${Math.max(0, Math.min(W - w, tip.x - w / 2))}px`;
    t.style.top = `${tip.y - t.offsetHeight - 8 < -110 ? tip.y + 22 : tip.y - t.offsetHeight - 8}px`;
  }, [tip, box]);
  const at = (m: Mark) => (e: { currentTarget: Element }) => { const a = e.currentTarget.getBoundingClientRect(), b = box.current!.getBoundingClientRect(); setTip({ x: a.left + a.width / 2 - b.left, y: a.top - b.top, m }); };
  const off = () => setTip(undefined);
  const mark = (m: Mark) => {
    const opens = !!(onOpen && m.ids?.length), go = () => { off(); onOpen!(m); };
    return {
      role: opens ? 'button' : 'img', tabIndex: 0, 'aria-label': [m.title, ...(m.lines ?? [])].join('. '), 'data-opens': opens || undefined,
      onPointerEnter: at(m), onPointerLeave: off, onFocus: at(m), onBlur: off,
      ...(opens ? { onClick: go, onKeyDown: (e: React.KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } } } : { onClick: at(m) }),
    };
  };
  return (
    <div ref={box} className={`viz num ${className}${seen ? ' seen' : ''}`} role="group" aria-label={label}>
      {children(mark, (m) => ({ onPointerEnter: at(m), onPointerLeave: off }))}
      {tip && <div ref={el} className="viz-tip" aria-hidden="true"><strong>{tip.m.title}</strong>{tip.m.lines?.map((l) => <span key={l}>{l}</span>)}{onOpen && tip.m.ids?.length ? <em>Click to see the questions</em> : null}</div>}
    </div>
  );
}

/** Words that would touch the one before them are left out; the last always shows. */
export function clear(at: number[], width: number): boolean[] {
  const out = at.map(() => false);
  let next = Infinity;
  for (let i = at.length - 1; i >= 0; i--) if (at[i]! + width <= next) { out[i] = true; next = at[i]!; }
  return out;
}

/** A figure whose digits are wheels: they roll in when it is first seen, and roll on to the new number whenever it changes. */
export function Roll({ text }: { text: string }) {
  const [box, seen] = useSeen<HTMLDataElement>(), quiet = still(), parts = text.match(/\d|[^\d]+/g) ?? [text];
  return <data ref={box} value={text} className="roll" role="text" aria-label={text}>{parts.map((c, i) => { const key = parts.length - i; return /\d/.test(c)
    ? <var key={`d${key}`} className="roll-w" aria-hidden="true"><var>{c}</var><var className="roll-s" style={{ transform: `translateY(${-(seen || quiet ? Number(c) : 0) * 10}%)`, transitionDelay: `${i * 60}ms` }}>{[...'0123456789'].map((x) => <var key={x}>{x}</var>)}</var></var>
    : <var key={`s${key}`} aria-hidden="true">{c}</var>; })}</data>;      // no span or b: the pages style those inside their own figures
}

/** Right out of tried, on one pale track. `line` is a share to hold it against, such as their own average. */
export const Meter = ({ right, of, line, tone = 'good', ...rest }: { right: number; of: number; line?: number; tone?: 'good' | 'left' } & Record<string, unknown>) => (
  <span className={`meter ${tone}`} aria-hidden="true" {...rest}><i style={{ width: `${of ? (100 * right) / of : 0}%` }} />{line !== undefined && <u style={{ left: `${100 * line}%` }} />}</span>
);

export interface Col { key: string; label: string; right: number; n: number; mark: Mark; now?: boolean }
/** One rounded column a day or a week: its height is how many, the solid part how many were right. */
export function Columns({ cols, label, height = 110, onOpen }: { cols: Col[]; label: string; height?: number; onOpen?: Open }) {
  const most = Math.max(...cols.map((c) => c.n)), across = most > 20 ? 3 : most > 9 ? 2 : 1, each = most <= 36 && cols.length <= 8, tall = Math.min(10, height / Math.ceil(Math.max(1, most) / across) - 2.5);      // a bubble an answer while they fit, a bar once they do not
  const top = Math.max(1, ...cols.map((c) => c.n)), px = (n: number) => (n ? Math.max(6, (n / top) * height) : 0);
  const [box, w] = useWidth<HTMLDivElement>(300), shown = clear(cols.map((_, i) => (i * w) / Math.max(1, cols.length)), Math.max(...cols.map((c) => c.label.length)) * 6.6 + 8);
  return (
    <div ref={box}><Plot className="cols" label={label} onOpen={onOpen}>{(mark) => cols.map((c, i) => (
      <div key={c.key} className={`col${c.now ? ' now' : ''}`} style={{ '--i': i } as CSSProperties}>
        <div className="col-hit" style={{ height: height + 24 }} {...mark(c.mark)}><b>{c.n || ''}</b>{each && c.n ? <span className="col-b" aria-hidden="true" style={{ gridTemplateColumns: `repeat(${across}, ${across > 1 ? 13 : 20}px)`, gridAutoRows: `${tall}px` }}>{Array.from({ length: Math.ceil(c.n / across) * across }, (_, k) => { const at = Math.ceil(c.n / across) * across - 1 - k; return at < c.n ? <i key={k} className={`bub ${at < c.right ? 'r' : 'w'}`} /> : <i key={k} />; })}</span> : <span className="col-tube" style={{ height: px(c.n) || 4 }}><i style={{ height: `${c.n ? (100 * c.right) / c.n : 0}%` }} /></span>}</div>
        <small aria-hidden="true">{shown[i] ? c.label : '\u00a0'}</small>
      </div>))}</Plot></div>
  );
}

export interface Level { key: string; label: string; n: number; mark: Mark }
/** How many are left at the end of each week. Down is good. */
export function Pile({ pts, label, onOpen, height = 190 }: { pts: Level[]; label: string; onOpen?: Open; height?: number }) {
  const [box, w] = useWidth<HTMLDivElement>(700), top = Math.max(1, ...pts.map((p) => p.n)) * 1.18, L = 14, R = 26, T = 22, B = height - 30;
  const x = (i: number) => L + (pts.length > 1 ? (i * (w - L - R)) / (pts.length - 1) : 0), y = (n: number) => B - (n / top) * (B - T);
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(p.n).toFixed(1)}`).join(''), shown = clear(pts.map((_, i) => x(i)), 56);
  return (
    <div ref={box}><Plot label={label} onOpen={onOpen}>{(mark) => (
      <svg className="pile" width={w} height={height}>
        <line className="base" x1={0} x2={w} y1={B} y2={B} /><path className="area" d={`${line}L${x(pts.length - 1)} ${B}L${x(0)} ${B}Z`} /><path className="line" pathLength={1} d={line} />
        {pts.map((p, i) => <g key={p.key} {...mark(p.mark)}><rect x={x(i) - 22} y={y(p.n) - 24} width={44} height={40} /><circle cx={x(i)} cy={y(p.n)} r={5} /><text x={x(i)} y={y(p.n) - 12}>{p.n}</text></g>)}
        {pts.map((p, i) => shown[i] && <text key={p.key} className="when" x={x(i)} y={height - 8}>{p.label}</text>)}
      </svg>)}</Plot></div>
  );
}

export interface Point { key: string; label: string; right: number; n: number; low: number; high: number; mark: Mark }
/** Share right over time. The band is the likely range; a hollow dot has too few answers to lean on, and the line skips it. */
export function TrendLine({ pts, enough, onOpen, height = 210 }: { pts: Point[]; enough: number; onOpen: Open; height?: number }) {
  const [box, W] = useWidth<HTMLDivElement>(720), L = 40, B = 24, T = 12, R = 10;
  const x = (i: number) => L + ((i + .5) * (W - L - R)) / Math.max(1, pts.length);      // the middle of its week, so columns can sit under it
  const full = pts.map((p, i) => ({ ...p, i })).filter((p) => p.n >= enough), seen = pts.filter((p) => p.n);
  const lo = Math.max(0, Math.floor((Math.min(.5, ...seen.map((p) => p.right / p.n), ...full.map((p) => p.low)) - .02) * 5) / 5), y = (v: number) => T + (1 - (v - lo) / (1 - lo)) * (height - T - B);
  const ticks = [0, .2, .4, .6, .8, 1].filter((t) => t >= lo - .001), shown = clear(pts.map((_, i) => x(i)), 58);
  const line = full.map((p) => `${x(p.i)},${y(p.right / p.n)}`), band = [...full.map((p) => `${x(p.i)},${y(p.high)}`), ...[...full].reverse().map((p) => `${x(p.i)},${y(p.low)}`)];
  return (
    <div ref={box}>
      <Plot className="viz-trend" label="Share right by week" onOpen={onOpen}>{(mark) => (
        <svg width={W} height={height} viewBox={`0 0 ${W} ${height}`}>
          {ticks.map((t) => <g key={t}><line className="viz-grid" x1={L} x2={W - R} y1={y(t)} y2={y(t)} /><text className="viz-ax" x={L - 8} y={y(t) + 4} textAnchor="end">{Math.round(t * 100)}%</text></g>)}
          {full.length > 1 && <><polygon className="viz-band" points={band.join(' ')} /><polyline className="viz-line" pathLength={1} points={line.join(' ')} /></>}
          {pts.map((p, i) => <g key={p.key}>
            {shown[i] && <text className="viz-ax" x={x(i)} y={height - 4} textAnchor="middle">{p.label}</text>}
            {p.n > 0 && <g className={`viz-dot${p.n < enough ? ' few' : ''}`} style={{ transform: `translate(${x(i)}px, ${y(p.right / p.n)}px)`, '--i': i } as CSSProperties} {...mark(p.mark)}><circle r="14" className="viz-hit" /><circle r="5" /></g>}
          </g>)}
        </svg>)}</Plot>
    </div>
  );
}

export interface Dot { key: string; name: string; tone: number; x: number; y: number; size: number; few: boolean; mark: Mark }
let pen: CanvasRenderingContext2D | null | undefined;
const wide = (s: string): number => { if (pen === undefined) { pen = document.createElement('canvas').getContext?.('2d') ?? null; if (pen) pen.font = '540 13px "Schibsted Grotesk", sans-serif'; } return Math.ceil(pen?.measureText(s).width ?? s.length * 7) + 2; };
/** Topics by time and share right. x is time over the section's average for a question; `avg` is the student's own share right. Labels never touch: one with no room is on hover and in the list below. */
export function TimeMap({ dots, avg, onOpen }: { dots: Dot[]; avg: number; onOpen: Open }) {
  const [box, W] = useWidth<HTMLDivElement>(620), H = W < 480 ? 320 : 380, L = 40, R = 8, T = 8, B = 40;
  const most = Math.max(1.5, ...dots.map((d) => d.x)) + .1, least = Math.min(.6, ...dots.map((d) => d.x)) - .1, floor = Math.max(0, Math.floor((Math.min(.5, ...dots.map((d) => d.y)) - .06) * 5) / 5);
  const x = (v: number) => L + ((v - least) / (most - least)) * (W - L - R), y = (v: number) => T + 34 + (1 - (v - floor) / (1 - floor)) * (H - T - B - 68);      // the corner words have a strip of their own
  const r = (d: Dot) => 5 + 1.6 * Math.sqrt(Math.max(0, d.size)) * 2;
  const words: { t: string; b: Box; end?: boolean }[] = [['Shorter, more right', x(least), T], ['Shorter, fewer right', x(least), H - B], ['Longer, more right', x(most), T], ['Longer, fewer right', x(most), H - B]].map(([t, px, py], i) => { const w = wide(t as string), end = i > 1; return { t: t as string, end, b: { x: end ? (px as number) - w - 6 : (px as number) + 6, y: i % 2 ? (py as number) - 21 : (py as number) + 5, w, h: 16 } }; });
  const spots = place(dots.map((d) => ({ x: x(d.x), y: y(d.y), r: r(d), w: wide(d.name) })), { x: L + 2, y: T, w: W - L - R - 2, h: H - T - B }, words.map((w) => w.b));
  return (
    <div ref={box}>
      <Plot className="viz-map" label="Topics by time and share right" onOpen={onOpen}>{(mark) => (
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect className="viz-field" x={L} y={T} width={W - L - R} height={H - T - B} rx="6" />
          <line className="viz-ref" x1={x(1)} x2={x(1)} y1={T} y2={H - B} /><line className="viz-ref" x1={L} x2={W - R} y1={y(avg)} y2={y(avg)} />
          {[floor, avg, 1].filter((t, i, a) => i !== 1 || (t - a[0]! > .08 && a[2]! - t > .08)).map((t) => <text key={t} className="viz-ax" x={L - 6} y={y(t) + 4} textAnchor="end">{Math.round(t * 100)}%</text>)}
          <text className="viz-ax" x={x(1)} y={H - B + 17} textAnchor="middle">section average</text>
          {x(1) - L > 100 && <text className="viz-ax" x={L} y={H - B + 17}>shorter</text>}{W - R - x(1) > 100 && <text className="viz-ax" x={W - R} y={H - B + 17} textAnchor="end">longer</text>}
          {words.map((w) => <text key={w.t} className="viz-corner" x={w.b.x} y={w.b.y + 12}>{w.t}</text>)}
          {dots.map((d, i) => <g key={d.key} className={`viz-dot tone-${d.tone}${d.few ? ' few' : ''}`} style={{ transform: `translate(${x(d.x)}px, ${y(d.y)}px)`, '--i': i } as CSSProperties} {...mark(d.mark)}><circle r={Math.max(14, r(d))} className="viz-hit" /><circle r={r(d)} /></g>)}
          {dots.map((d, i) => spots[i] && <text key={d.key} className="viz-name" x={spots[i]!.x} y={spots[i]!.y + 12}>{d.name}</text>)}
        </svg>)}</Plot>
    </div>
  );
}

/** An estimate and how sure it is: the dot is the middle, the line is the likely range. */
export function Likely({ r, max }: { r: Range; max: number }) {
  const x = (v: number) => `${(100 * Math.min(v, max)) / max}%`;
  return <span className="likely" aria-hidden="true"><i style={{ left: x(r.low), right: `calc(100% - ${x(r.high)})` }} /><b style={{ left: x(r.mid) }} /></span>;
}

export interface Official { id: string; day: number; total: number; mark: Mark }
/** Official scores against the goal, on a line that ends on test day. The dotted part is the climb that is left, not a forecast. */
export function ScorePath({ scores, goal, end, today, words }: { scores: Official[]; goal: number | null; /** Days, on the same count as `day`. */ end: number | null; today: number; words: { start: string; end: string } }) {
  const [box, W] = useWidth<HTMLDivElement>(560), H = 190, L = 14, R = 14, T = 34, B = 26;
  if (!scores.length) return null;
  const a = scores[0]!, z = scores.at(-1)!, t0 = a.day, t1 = Math.max(end ?? 0, today, z.day, t0 + 1), vals = [...scores.map((s) => s.total), ...(goal !== null ? [goal] : [])], lo = Math.min(...vals), hi = Math.max(...vals);
  const x = (d: number) => L + 16 + ((d - t0) / (t1 - t0)) * (W - L - R - 32), y = (v: number) => H - B - 8 - ((v - lo) / Math.max(1, hi - lo)) * (H - B - T - 8);
  const name = scores.map((s, i) => i === scores.length - 1 || (x(z.day) - x(s.day) > 44 && scores.slice(i + 1, -1).every((o) => x(o.day) - x(s.day) > 40)));
  const beside = goal !== null && x(t1) - x(z.day) < 90 && Math.abs(y(goal) - y(z.total)) < 22;
  return (
    <div ref={box}>
      <Plot className="viz-path" label="Official scores">{(mark) => (
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <line className="viz-grid" x1={L} x2={W - R} y1={H - B} y2={H - B} />
          {today > t0 && today < t1 && <line className="viz-ref" x1={x(today)} x2={x(today)} y1={T - 8} y2={H - B} />}
          {goal !== null && end !== null && end > z.day && goal > z.total && <line className="viz-left" x1={x(z.day)} y1={y(z.total)} x2={x(end)} y2={y(goal)} />}
          {goal !== null && !beside && <><line className="viz-goal" x1={x(t1) - 14} x2={x(t1) + 14} y1={y(goal)} y2={y(goal)} /><text className="viz-v goal" x={W - 2} y={y(goal) - 10} textAnchor="end">Goal {goal}</text></>}
          {scores.length > 1 && <polyline className="viz-line" pathLength={1} points={scores.map((s) => `${x(s.day)},${y(s.total)}`).join(' ')} />}
          {scores.map((s, i) => <g key={s.id} className="viz-dot" style={{ transform: `translate(${x(s.day)}px, ${y(s.total)}px)`, '--i': i } as CSSProperties} {...mark(s.mark)}><circle r="14" className="viz-hit" /><circle r="5.5" />{name[i] && <text className="viz-v" y={goal !== null && s.total === hi && i ? 24 : -13} textAnchor="middle">{s.total}</text>}</g>)}
          <text className="viz-ax" x={L} y={H - 6}>{words.start}</text><text className="viz-ax" x={W - R} y={H - 6} textAnchor="end">{words.end}</text>
          {today > t0 && today < t1 && x(today) - L > 90 && W - R - x(today) > 110 && <text className="viz-ax" x={x(today)} y={H - 6} textAnchor="middle">Today</text>}
        </svg>)}</Plot>
    </div>
  );
}
/** One tick a day to the test, weekends darker. More than ten weeks: a tick a week. */
export function Runway({ days, from }: { days: number; /** Weekday of today, Sunday 0. */ from: number }) {
  const weekly = days > 70, n = Math.min(60, weekly ? Math.ceil(days / 7) : days);
  return <div className="runway" aria-hidden="true">{Array.from({ length: n + 1 }, (_, i) => <i key={i} className={i === 0 ? 'now' : i === n ? 'end' : !weekly && [0, 6].includes((from + i) % 7) ? 'free' : undefined} />)}</div>;
}
