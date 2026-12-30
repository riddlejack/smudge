import type { ChartFigure } from '../types';
import { catColour, Legend, show, Sized, T, ticks, widthOf } from './parts';
import { plainText, wrap } from './text';

type Five = { min: number; q1: number; median: number; q3: number; max: number; outliers?: number[] };
const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

export function Chart({ spec, large }: { spec: ChartFigure; large?: boolean }) {
  const many = spec.series.length > 1 && !named(spec);
  return (
    <>
      {many ? <Legend items={spec.series.map((s, i) => ({ name: s.name ?? `Series ${i + 1}`, colour: catColour(i) }))} /> : null}
      <Sized max={large ? 680 : 460}>{(w) => <Drawing spec={spec} width={w} height={large ? Math.min(400, w * 0.6) : Math.min(270, w * 0.68)} />}</Sized>
    </>
  );
}

/** Told apart without colour too. */
const DASH = [undefined, '7 4', '2 4', '10 4 2 4'];
/** Few lines carry their own names. */
const named = (s: ChartFigure) => s.type === 'line' && s.series.length > 1 && s.series.length <= 4 && s.series.every((x) => x.name && x.data.some(isNum));

function Drawing({ spec, width, height: tall }: { spec: ChartFigure; width: number; height: number }) {
  const { type, series, unit = '' } = spec;
  const cats = (spec.categories ?? Array.from({ length: Math.max(...series.map((s) => s.data.length)) }, (_, i) => i + 1)).map(String);
  const n = cats.length;
  const say = (v: number) => `${show(v)}${unit}`;

  // Long names read better on their own lines.
  const longest = Math.max(...cats.map((c) => widthOf(c, 12)));
  const flat = type === 'bar' && (spec.horizontal ?? longest > Math.max(64, ((width - 50) / n) * 1.9));
  if (flat) return <Bars spec={spec} cats={cats} width={width} say={say} />;

  const values: number[] = [];
  for (const s of series) for (const d of s.data) {
    if (isNum(d)) values.push(d);
    else if (Array.isArray(d)) values.push(d[1]);
    else if (d && typeof d === 'object') values.push(d.min, d.max, ...((d as Five).outliers ?? []));
  }
  if (spec.stacked) for (let i = 0; i < n; i++) values.push(series.reduce((t, s) => t + (isNum(s.data[i]) ? (s.data[i] as number) : 0), 0));
  let lo = spec.y?.min ?? (type === 'bar' ? Math.min(0, ...values) : Math.min(...values)), hi = spec.y?.max ?? Math.max(...values, type === 'bar' ? 0 : -Infinity);
  if (type !== 'bar' && spec.y?.min === undefined) lo = lo >= 0 && lo < (hi - lo) * 1.2 ? 0 : lo - (hi - lo || 1) * 0.1;
  if (hi === lo) hi = lo + 1;
  const count = Math.max(3, Math.round(tall / 62));
  let ty = ticks(lo, hi, count, spec.y?.step);
  if (spec.y?.max === undefined && ty.length > 1) { const step = ty[1]! - ty[0]!; hi = Math.ceil(hi / step - 1e-9) * step; if (spec.y?.min === undefined) lo = Math.floor(lo / step + 1e-9) * step; ty = ticks(lo, hi, count, step); }

  const pairs = type === 'scatter' ? series.flatMap((s) => s.data as [number, number][]) : [];
  const xs = pairs.map((p) => p[0]);
  let x0 = spec.x?.min ?? Math.min(...xs), x1 = spec.x?.max ?? Math.max(...xs);
  const span = x1 - x0 || 1;
  if (spec.x?.min === undefined) x0 = x0 >= 0 && x0 < span * 0.4 ? 0 : x0 - span * 0.06;
  if (spec.x?.max === undefined) x1 += span * 0.06;

  const group0 = (slot: number) => Math.min(slot * 0.72, spec.stacked || series.length === 1 ? 44 : series.length * 34);
  // Bars that carry their values need no scale beside them.
  const direct = type === 'bar' && !spec.stacked && (group0((width - 12) / n) - 2 * (series.length - 1)) / series.length >= Math.max(...values.map((v) => widthOf(say(v), 11))) - 4;
  const tags = named(spec) ? series.map((s) => { const v = s.data.findLast(isNum) as number; return { text: `${s.name} ${say(v)}`, v }; }) : [];
  const pad = { l: direct ? 4 : Math.max(...ty.map((t) => widthOf(say(t), 11))) + 10, r: tags.length ? Math.min(width * 0.36, Math.max(...tags.map((t) => widthOf(t.text, 11.5, 580))) + 10) : direct ? 4 : 8, t: (spec.y?.label ? 26 : 14) + (direct ? 12 : 0), b: 0 };
  const w = width - pad.l - pad.r, slot = w / n;
  const lines = type === 'scatter' ? [] : cats.map((c) => wrap(c, 11.5, Math.max(38, slot - 6)));
  const every = type === 'line' ? Math.max(1, Math.ceil((longest + 12) / slot)) : 1;
  const rows = type === 'scatter' || every > 1 ? 1 : Math.min(3, Math.max(...lines.map((l) => l.length)));
  pad.b = 12 + rows * 14 + (spec.x?.label ? 18 : 0);
  const h = tall - pad.t - pad.b;
  const Y = (v: number) => pad.t + ((hi - v) / (hi - lo)) * h;
  const cx = (i: number) => pad.l + slot * (i + 0.5);
  const X = (v: number) => pad.l + ((v - x0) / (x1 - x0)) * w;
  const colour = (i: number) => (series.length > 1 ? catColour(i) : 'var(--accent)');
  const base = Y(Math.max(lo, Math.min(hi, 0)));

  const group = group0(slot);
  const each = spec.stacked ? group : (group - 2 * (series.length - 1)) / series.length;
  // Names at the ends of the lines, 15 apart at least.
  const ends = tags.map((t, i) => ({ i, text: t.text, y: Y(t.v) })).sort((a, b) => a.y - b.y);
  ends.forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1]!.y + 15); });
  const over = ends.length ? Math.max(0, ends.at(-1)!.y - (pad.t + h - 4)) : 0;
  if (over) ends.forEach((e, i) => { e.y = Math.min(e.y, pad.t + h - 4 - (ends.length - 1 - i) * 15); });

  return (
    <svg className="ck-draw" viewBox={`0 0 ${width} ${tall}`} width={width} height={tall} role="img" aria-label={describe(spec, cats, say)}>
      {direct ? null : ty.map((t) => <g key={t}><line className="ck-grid" x1={pad.l} x2={width - pad.r} y1={Y(t)} y2={Y(t)} /><T maths={false} className="ck-tick" x={pad.l - 7} y={Y(t)} text={say(t)} size={11} anchor="end" /></g>)}
      {spec.y?.label ? <T maths={false} className="ck-axislabel" x={0} y={9} text={spec.y.label} size={12} anchor="start" /> : null}
      {type === 'scatter' ? ticks(x0, x1, w / 60, spec.x?.step).map((t) => <T maths={false} key={t} className="ck-tick" x={X(t)} y={pad.t + h + 13} text={show(t)} size={11} />)
        : lines.map((l, i) => (i % every === 0 ? l.slice(0, rows).map((line, j) => <T maths={false} key={`${i}-${j}`} className="ck-tick" x={cx(i)} y={pad.t + h + 13 + j * 14} text={line} size={11.5} />) : null))}
      {spec.x?.label ? <T maths={false} className="ck-axislabel" x={pad.l + w / 2} y={tall - 8} text={spec.x.label} size={12} /> : null}

      {type === 'bar' ? cats.map((c, i) => {
        let up = 0, down = 0;
        return series.map((s, j) => {
          const v = s.data[i];
          if (!isNum(v)) return null;
          const from = spec.stacked ? (v >= 0 ? up : down) : 0;
          if (v >= 0) up += v; else down += v;
          const a = Y(from), b = Y(from + v), x = cx(i) - group / 2 + (spec.stacked ? 0 : j * (each + 2));
          return (
            <g key={`${i}-${j}`} className="ck-bar">
              <title>{`${c}${s.name ? `, ${s.name}` : ''}: ${plainText(say(v))}`}</title>
              <path d={bar(x, Math.min(a, b) + (spec.stacked && j ? 0 : 0), each, Math.max(0, Math.abs(a - b) - (spec.stacked && j < series.length - 1 ? 1.5 : 0)), v >= 0, spec.stacked && j < series.length - 1 ? 0 : 3)} fill={colour(j)} />
              {direct ? <T maths={false} className="ck-value" x={x + each / 2} y={v >= 0 ? b - 9 : b + 9} text={say(v)} size={11.5} /> : null}
            </g>
          );
        });
      }) : null}

      {type === 'line' ? series.map((s, j) => {
        const p = s.data.map((v, i) => (isNum(v) ? { x: cx(i), y: Y(v), v, i } : null));
        let d = '', pen = false;
        for (const q of p) { if (!q) { pen = false; continue; } d += `${pen ? 'L' : 'M'}${q.x} ${q.y}`; pen = true; }
        const last = [...p].reverse().find((q) => q);
        return (
          <g key={j}>
            <path d={d} className="ck-curve" style={{ stroke: colour(j) }} strokeDasharray={DASH[j]} />
            {p.map((q) => (q ? <g key={q.i} className="ck-hit"><title>{`${cats[q.i]}${s.name ? `, ${s.name}` : ''}: ${say(q.v)}`}</title><circle cx={q.x} cy={q.y} r={Math.min(12, slot / 2)} fill="transparent" />{n <= 16 || q === last ? <circle cx={q.x} cy={q.y} r={3} fill={colour(j)} className="ck-ring" /> : null}</g> : null))}
            {last && series.length === 1 ? <T maths={false} className="ck-value" x={Math.min(last.x, width - widthOf(say(last.v), 11.5) / 2 - 2)} y={last.y - 12} text={say(last.v)} size={11.5} /> : null}
          </g>
        );
      }) : null}

      {ends.map((e) => <T maths={false} key={`n${e.i}`} className="ck-value" x={width - pad.r + 2} y={e.y} text={e.text} size={11.5} anchor="start" style={{ fill: `color-mix(in srgb, ${colour(e.i)} 80%, var(--ink))` }} />)}

      {type === 'scatter' ? series.map((s, j) => (s.data as [number, number][]).map((p, i) => <circle key={`${j}-${i}`} cx={X(p[0])} cy={Y(p[1])} r={4} fill={colour(j)} className="ck-ring"><title>{`${s.name ? `${s.name}: ` : ''}${show(p[0])}, ${say(p[1])}`}</title></circle>)) : null}

      {type === 'box' ? series.map((s, j) => (s.data as Five[]).map((b, i) => {
        const bw = Math.min(46, (slot * 0.62) / series.length), x = cx(i) + (j - (series.length - 1) / 2) * (bw + 4);
        return (
          <g key={`${j}-${i}`} className="ck-box5" style={{ '--c': colour(j) } as React.CSSProperties}>
            <title>{`${cats[i]}: from ${say(b.min)} to ${say(b.max)}, middle half ${say(b.q1)} to ${say(b.q3)}, median ${say(b.median)}`}</title>
            <path d={`M${x} ${Y(b.min)}V${Y(b.q1)}M${x} ${Y(b.q3)}V${Y(b.max)}M${x - bw / 4} ${Y(b.min)}h${bw / 2}M${x - bw / 4} ${Y(b.max)}h${bw / 2}`} />
            <rect x={x - bw / 2} y={Y(b.q3)} width={bw} height={Math.max(1, Y(b.q1) - Y(b.q3))} rx={3} />
            <path className="ck-median" d={`M${x - bw / 2} ${Y(b.median)}h${bw}`} />
            {(b.outliers ?? []).map((o, k) => <circle key={k} cx={x} cy={Y(o)} r={2.5} />)}
          </g>
        );
      })) : null}
      {type === 'bar' || lo <= 0 ? <line className="ck-axis" x1={pad.l} x2={width - pad.r} y1={base} y2={base} /> : null}
    </svg>
  );
}

const bar = (x: number, y: number, w: number, h: number, up: boolean, round: number) => {
  const r = Math.min(round, h, w / 2);
  return up ? `M${x} ${y + h}V${y + r}Q${x} ${y} ${x + r} ${y}H${x + w - r}Q${x + w} ${y} ${x + w} ${y + r}V${y + h}Z` : `M${x} ${y}V${y + h - r}Q${x} ${y + h} ${x + r} ${y + h}H${x + w - r}Q${x + w} ${y + h} ${x + w} ${y + h - r}V${y}Z`;
};

/** Sideways bars, drawn as rows so names wrap like any other text. */
function Bars({ spec, cats, width, say }: { spec: ChartFigure; cats: string[]; width: number; say: (v: number) => string }) {
  const values = spec.series.flatMap((s) => s.data.filter(isNum));
  const total = (i: number) => spec.series.reduce((t, s) => t + (isNum(s.data[i]) ? (s.data[i] as number) : 0), 0);
  const top = spec.x?.max ?? spec.y?.max ?? Math.max(...(spec.stacked ? cats.map((_, i) => total(i)) : values), 0);
  const colour = (i: number) => (spec.series.length > 1 ? catColour(i) : 'var(--accent)');
  return (
    <div className="ck-rows" role="img" aria-label={describe(spec, cats, say)} style={{ width }}>
      {cats.map((c, i) => (
        <div key={i} className="ck-row">
          <span className="ck-rowname">{c}</span>
          <span className="ck-rowbars">
            {spec.stacked ? <span className="ck-rowbar"><span className="ck-stack">{spec.series.map((s, j) => (isNum(s.data[i]) ? <i key={j} title={`${s.name ?? ''} ${say(s.data[i] as number)}`} style={{ width: `${((s.data[i] as number) / top) * 100}%`, background: colour(j) }} /> : null))}</span><b>{say(total(i))}</b></span>
              : spec.series.map((s, j) => (isNum(s.data[i]) ? <span key={j} className="ck-rowbar"><i style={{ width: `calc((100% - 52px) * ${Math.max(0, s.data[i] as number) / (top || 1)})`, background: colour(j) }} /><b>{say(s.data[i] as number)}</b></span> : null))}
          </span>
        </div>
      ))}
    </div>
  );
}

function describe(spec: ChartFigure, cats: string[], say: (v: number) => string): string {
  const kind = { bar: 'Bar chart', line: 'Line chart', scatter: 'Scatter plot', box: 'Box plot' }[spec.type];
  const rows = spec.type === 'scatter' ? [] : spec.series.slice(0, 4).map((s) => `${s.name ? `${s.name}: ` : ''}${s.data.slice(0, 24).map((v, i) => `${cats[i]} ${isNum(v) ? say(v) : v && !Array.isArray(v) ? `median ${say((v as Five).median)}` : 'no value'}`).join(', ')}`);
  return [spec.caption ?? kind, ...rows].join('. ');
}
