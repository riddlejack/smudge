import type { NumberLineFigure, VennFigure } from '../types';
import { FigureError } from './solve';
import { show, Sized, T, ticks, widthOf } from './parts';
import { wrap } from './text';

export function NumberLine({ spec, large }: { spec: NumberLineFigure; large?: boolean }) {
  if (!(spec.max > spec.min)) throw new FigureError('A number line needs a max larger than its min.');
  return (
    <Sized max={large ? 660 : 460}>{(width) => {
      const pad = 26, w = width - pad * 2, X = (v: number) => pad + ((v - spec.min) / (spec.max - spec.min)) * w;
      const list = ticks(spec.min, spec.max, w / 44, spec.step);
      const room = Math.max(...list.map((t) => widthOf(show(t), 12))) + 8, every = Math.max(1, Math.ceil((list.length * room) / w));
      const ends = [...new Set([...(spec.intervals ?? []).flatMap((s) => [s.from, s.to]), ...(spec.points ?? []).map((p) => p.at)].filter((v): v is number => v !== undefined && v >= spec.min && v <= spec.max))].sort((a, b) => a - b);
      const rest = list.filter((t, i) => i % every === 0 && !ends.some((e) => Math.abs(X(e) - X(t)) < room));
      const open = { l: spec.intervals?.some((s) => s.from === undefined), r: spec.intervals?.some((s) => s.to === undefined) };
      // Labels stack upward until none touch.
      const rows: { from: number; to: number }[][] = [];
      const seat = (x: number, text: string) => { const half = widthOf(text, 13) / 2 + 5; let r = 0; while (rows[r]?.some((s) => x - half < s.to && x + half > s.from)) r++; (rows[r] ??= []).push({ from: x - half, to: x + half }); return r; };
      const pts = (spec.points ?? []).map((p) => ({ p, r: p.label ? seat(X(p.at), p.label) : 0 }));
      const spans = (spec.intervals ?? []).map((s) => { const a = s.from === undefined ? 8 : X(s.from), b = s.to === undefined ? width - 8 : X(s.to); return { s, a, b, r: s.label ? seat((a + b) / 2, s.label) : 0 }; });
      const y = 22 + Math.max(0, rows.length) * 18, h = y + 32 + (ends.some((t, i) => i % 2 && X(t) - X(ends[i - 1]!) < room - 4) ? 13 : 0);
      const end = (x: number, open: boolean | undefined, k: string) => <circle key={k} cx={x} cy={y} r={5} className={open ? 'ck-ptopen' : 'ck-pt'} style={{ '--c': 'var(--accent)' } as React.CSSProperties} />;
      return (
        <svg className="ck-draw" viewBox={`0 0 ${width} ${h}`} width={width} height={h} role="img" aria-label={spec.caption ?? describe(spec)}>
          <line className="ck-axis" x1={6} x2={width - 6} y1={y} y2={y} />
          <path className="ck-axis" fill="none" d={`${open.l ? '' : `M11 ${y - 4}L6 ${y}L11 ${y + 4}`}${open.r ? '' : `M${width - 11} ${y - 4}L${width - 6} ${y}L${width - 11} ${y + 4}`}` || 'M0 0'} />
          {list.map((t) => <line key={t} className="ck-axis" x1={X(t)} x2={X(t)} y1={y - 4} y2={y + 4} />)}
          {rest.map((t) => <T key={t} className="ck-tick" x={X(t)} y={y + 17} text={show(t)} size={12} />)}
          {ends.map((t, i) => <T key={`e${t}`} className="ck-endnum" x={X(t)} y={y + 17 + (i % 2 && X(t) - X(ends[i - 1]!) < room - 4 ? 13 : 0)} text={show(t)} size={12} />)}
          {spans.map(({ s, a, b, r }, i) => (
            <g key={i}>
              <line className="ck-span" x1={a} x2={b} y1={y} y2={y} />
              {s.from === undefined ? <path className="ck-spanhead" d={`M${a + 7} ${y - 5}L${a - 2} ${y}L${a + 7} ${y + 5}Z`} /> : end(a, s.open_from, 'a')}
              {s.to === undefined ? <path className="ck-spanhead" d={`M${b - 7} ${y - 5}L${b + 2} ${y}L${b - 7} ${y + 5}Z`} /> : end(b, s.open_to, 'b')}
              {s.label ? <T className="ck-g-label" x={(a + b) / 2} y={y - 17 - r * 18} text={s.label} size={13} /> : null}
            </g>
          ))}
          {pts.map(({ p, r }, i) => <g key={i}>{end(X(p.at), p.open, 'p')}{p.label ? <T className="ck-g-label" x={X(p.at)} y={y - 17 - r * 18} text={p.label} size={13} /> : null}</g>)}
        </svg>
      );
    }}</Sized>
  );
}

function describe(s: NumberLineFigure): string {
  const spans = (s.intervals ?? []).map((i) => `${i.from === undefined ? 'everything below' : `from ${i.from}${i.open_from ? ' (not included)' : ''}`} ${i.to === undefined ? 'and up' : `${i.from === undefined ? '' : 'to '}${i.to}${i.open_to ? ' (not included)' : ''}`}`);
  return ['Number line', ...spans, ...(s.points ?? []).map((p) => `${p.label ?? 'a point'} at ${p.at}`)].join('. ');
}

export function Venn({ spec, large }: { spec: VennFigure; large?: boolean }) {
  const n = spec.sets?.length;
  if (n !== 2 && n !== 3) throw new FigureError('A Venn diagram needs two or three sets.');
  return (
    <Sized max={large ? 560 : 380}>{(width) => {
      const R = Math.min(width * 0.27, large ? 120 : 104), mid = width / 2, gap = R * 1.12, size = 13;
      const names = spec.sets.map((s) => wrap(s.label, size, n === 2 ? width / 2 - 14 : width * 0.44, 600));
      const top = 8 + (n === 2 ? Math.max(...names.map((l) => l.length)) : names[0]!.length) * 17;
      const c = n === 2 ? [{ x: mid - gap / 2, y: top + R }, { x: mid + gap / 2, y: top + R }] : [{ x: mid, y: top + R }, { x: mid - gap / 2, y: top + R + gap * 0.866 }, { x: mid + gap / 2, y: top + R + gap * 0.866 }];
      const bottom = Math.max(...c.map((o) => o.y)) + R;
      const low = n === 3 ? Math.max(names[1]!.length, names[2]!.length) * 17 + 6 : 4, h = bottom + low + (spec.regions?.none !== undefined ? 22 : 0);
      const inside = (x: number, y: number) => c.map((o, i) => (Math.hypot(x - o.x, y - o.y) < R ? String(i) : '')).join('');
      // The middle of each region, found by looking.
      const sum = new Map<string, { x: number; y: number; k: number }>();
      for (let x = mid - 2 * R; x <= mid + 2 * R; x += 3) for (let y = top; y <= bottom; y += 3) { const k = inside(x, y); if (!k) continue; const s = sum.get(k) ?? { x: 0, y: 0, k: 0 }; s.x += x; s.y += y; s.k++; sum.set(k, s); }
      const keys = new Set([...sum.keys(), 'none']);
      for (const k of [...Object.keys(spec.regions ?? {}), ...(spec.shade ?? [])]) if (!keys.has(k)) throw new FigureError(`There is no region "${k}". Use ${[...keys].join(', ')}.`);
      const shade = (key: string) => { // the region itself, traced on the same grid as clips: inside these, outside those
        const id = `ck-v-${n}-${key}-${Math.round(width)}`, on = [...key].map(Number), off = c.map((_, i) => i).filter((i) => !on.includes(i));
        return (
          <g key={key}>
            <mask id={id} maskUnits="userSpaceOnUse" x={0} y={0} width={width} height={h}>
              <circle cx={c[on[0]!]!.x} cy={c[on[0]!]!.y} r={R} fill="#fff" />
              {off.map((i) => <circle key={i} cx={c[i]!.x} cy={c[i]!.y} r={R} fill="#000" />)}
            </mask>
            {on.slice(1).reduce<React.ReactNode>((kids, i) => <g clipPath={`url(#${id}-${i})`}>{kids}</g>, <rect x={0} y={0} width={width} height={h} mask={`url(#${id})`} className="ck-shade" />)}
            {on.slice(1).map((i) => <clipPath key={i} id={`${id}-${i}`}><circle cx={c[i]!.x} cy={c[i]!.y} r={R} /></clipPath>)}
          </g>
        );
      };
      return (
        <svg className="ck-draw" viewBox={`0 0 ${width} ${h}`} width={width} height={h} role="img" aria-label={[spec.caption ?? `Venn diagram of ${spec.sets.map((s) => s.label).join(', ')}`, ...Object.entries(spec.regions ?? {}).map(([k, v]) => `${k === 'none' ? 'outside' : [...k].map((i) => spec.sets[Number(i)]?.label).join(' and ')}: ${v}`)].join('. ')}>
          {c.map((o, i) => <circle key={i} cx={o.x} cy={o.y} r={R} className="ck-vennfill" />)}
          {(spec.shade ?? []).filter((k) => k !== 'none').map(shade)}
          {c.map((o, i) => <circle key={i} cx={o.x} cy={o.y} r={R} className="ck-venn" />)}
          {names.map((ls, i) => ls.map((l, j) => {
            const x = n === 2 ? (i ? Math.max(c[1]!.x + R * 0.3, mid + 7 + widthOf(l, size, 600) / 2) : Math.min(c[0]!.x - R * 0.3, mid - 7 - widthOf(l, size, 600) / 2)) : i === 0 ? mid : c[i]!.x + (i === 1 ? -R * 0.3 : R * 0.3);
            const y = n === 2 || i === 0 ? top - 14 - (ls.length - 1 - j) * 17 + 2 : bottom + 14 + j * 17;
            return <T key={`${i}-${j}`} className="ck-g-name" x={Math.max(widthOf(l, size, 600) / 2 + 2, Math.min(width - widthOf(l, size, 600) / 2 - 2, x))} y={y} text={l} size={size} />;
          }))}
          {Object.entries(spec.regions ?? {}).map(([k, v]) => {
            if (k === 'none') return <T key={k} className="ck-tick" x={mid} y={h - 9} text={typeof v === 'number' ? `${v} in none` : v} size={13} />;
            const s = sum.get(k)!, room = k.length === 1 ? R * 0.95 : k.length === n ? R * (n === 2 ? 0.8 : 0.6) : R * 0.5, long = typeof v === 'string' && v.length > 5, px = long ? 11.5 : 16, ls = wrap(String(v), px, room);
            return ls.map((l, j) => <T key={`${k}-${j}`} className={long ? 'ck-g-label' : 'ck-vennnum'} x={s.x / s.k} y={s.y / s.k + (j - (ls.length - 1) / 2) * 14} text={l} size={px} />);
          })}
        </svg>
      );
    }}</Sized>
  );
}
