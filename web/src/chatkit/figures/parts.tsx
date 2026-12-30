import { useLayoutEffect, useRef, useState, type ReactNode, type SVGProps } from 'react';
import '../fonts/katex/katex.css';
import { runs, runWidth, SIGN, widthOf, type Run } from './text';

/** Words in an SVG, with raised and lowered runs. `y` is the middle of the line. */
export function T({ x, y, text, size = 13, anchor = 'middle', maths = true, ...rest }: { x: number; y: number; text: string; size?: number; anchor?: 'start' | 'middle' | 'end'; /** Off for units and names. */ maths?: boolean } & Omit<SVGProps<SVGTextElement>, 'x' | 'y' | 'textAnchor'>) {
  const all: Run[] = maths ? runs(text) : runs(text).map(({ italic: _, ...r }) => r);
  const weight = rest.className === 'ck-g-name' ? 600 : 500, rooted = all.some((r) => r.root);
  const base = y + size * 0.35, total = rooted ? widthOf(text, size, weight) : 0;
  let dy = 0, at = x - (anchor === 'middle' ? total / 2 : anchor === 'end' ? total : 0);
  const signs: string[] = [];
  const words = all.map((r, i) => {
    const want = r.shift === 1 ? -size * 0.36 : r.shift === -1 ? size * 0.2 : 0, move = want - dy, opens = r.root && !all[i - 1]?.root;
    dy = want;
    if (rooted) {
      if (opens) { const s = size, top = base - s * 0.92; signs.push(`M${at + s * 0.04} ${base - s * 0.34}l${s * 0.12} ${-s * 0.07}l${s * 0.17} ${s * 0.46}L${at + s * 0.54} ${top}`); at += s * SIGN; }
      at += runWidth(r, size, weight);
      if (r.root && !all[i + 1]?.root) signs.push(`H${at + size * 0.04}`);
    }
    return <tspan key={i} dx={opens ? size * SIGN : undefined} dy={move || undefined} fontSize={r.shift || r.italic ? size * (r.shift ? 0.72 : 1) * (r.italic ? 1.08 : 1) : undefined} className={r.italic ? 'ck-var' : undefined}>{r.text}</tspan>;
  });
  const line = <text x={x} y={base} fontSize={size} textAnchor={anchor} {...rest}>{words}</text>;
  return rooted ? <>{line}<path className="ck-root" d={signs.join('')} style={rest.style?.fill ? { stroke: rest.style.fill } : undefined} /></> : line;
}

/** Matches `zoom` on .ck-large .ck-draw. */
const ZOOM = 1.35;

/** Draws at the real width of its place, so words keep their size on a phone. */
export function Sized({ max, children }: { max: number; children: (w: number) => ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(0);
  const [, setFonts] = useState(false);
  useLayoutEffect(() => { // widths measured before the font arrived are wrong, so measure again
    const family = getComputedStyle(document.documentElement).getPropertyValue('--font-ui').trim();
    let on = true;
    try { if (family && !document.fonts.check(`500 13px ${family}`)) void document.fonts.load(`500 13px ${family}`).then(() => { if (on) setFonts(true); }, () => {}); } catch { /* no font loading here */ }
    return () => { on = false; };
  }, []);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const zoom = el.closest('.ck-large') ? ZOOM : 1; // the opened view is the same drawing with bigger words
    const read = () => setW(Math.min(max, Math.max(200, Math.floor((el.clientWidth || max) / zoom))));
    read();
    if (typeof ResizeObserver === 'undefined') return;
    const o = new ResizeObserver(read);
    o.observe(el);
    return () => o.disconnect();
  }, [max]);
  return <div ref={ref} className="ck-sized">{w ? children(w) : null}</div>;
}

/** Round steps for an axis. */
export function ticks(min: number, max: number, count: number, step?: number): number[] {
  const span = max - min;
  if (!(span > 0)) return [min];
  let s = step && step > 0 && span / step <= 60 ? step : 0;
  if (!s) {
    const raw = span / Math.max(1, count), p = 10 ** Math.floor(Math.log10(raw)), n = raw / p;
    s = (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p;
  }
  const out: number[] = [];
  for (let i = Math.ceil(min / s - 1e-9); i * s <= max + s * 1e-9; i++) out.push(Number((i * s).toPrecision(12)));
  return out;
}

export const show = (n: number): string => {
  const a = Math.abs(n);
  const s = a >= 1e6 ? `${+(a / 1e6).toPrecision(3)}M` : a >= 1e4 ? `${+(a / 1e3).toPrecision(3)}k` : a >= 1000 ? a.toLocaleString('en-US') : String(+a.toPrecision(4));
  return n < 0 && s !== '0' ? `−${s}` : s;
};

/** One order for every chart and plot, neighbours far apart in hue. */
const ORDER = ['--accent', '--cat-3', '--cat-6', '--cat-7', '--cat-5', '--cat-2', '--cat-4', '--cat-8'];
export const catColour = (i: number) => `var(${ORDER[i % ORDER.length]})`;

export function Legend({ items }: { items: { name: string; colour: string }[] }) {
  return <div className="ck-legend">{items.map((s, i) => <span key={i}><i style={{ background: s.colour }} />{s.name}</span>)}</div>;
}

export { widthOf };
