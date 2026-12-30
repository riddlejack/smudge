/* The on-screen calculator, and a grapher where the real test has one. Drag it by its top edge. */
import { useMemo, useRef, useState, type PointerEvent } from 'react';
import { Segmented } from '../../ui';
import { Icon } from '../../shell/icons';
import { compile, show, type Fn } from './calc';

const KEYS = ['C', '(', ')', '⌫', '√', '^', '%', '÷', '7', '8', '9', '×', '4', '5', '6', '−', '1', '2', '3', '+', '0', '.', 'Ans', '='];
const SAY: Record<string, string> = { C: 'Clear', '⌫': 'Delete', '√': 'Square root', '^': 'To the power', '÷': 'Divide', '×': 'Times', '−': 'Minus', '+': 'Plus', '=': 'Equals', '%': 'Percent', Ans: 'Last answer' };

export function Calculator({ graphing, onClose, onUse }: { graphing: boolean; onClose: () => void; onUse?: (v: string) => void }) {
  const [tab, setTab] = useState<'calc' | 'graph'>('calc');
  const [at, setAt] = useState({ x: 0, y: 0 });
  const [src, setSrc] = useState('');
  const [out, setOut] = useState<{ text: string; bad?: boolean } | null>(null);
  const [lines, setLines] = useState(['', '', '']);
  const ans = useRef('0'), fresh = useRef(false), input = useRef<HTMLInputElement>(null), from = useRef<{ x: number; y: number } | null>(null);

  const equals = () => {
    try { const v = compile(src.replaceAll('Ans', `(${ans.current})`))(0), text = show(v); setOut({ text, bad: !Number.isFinite(v) }); if (Number.isFinite(v)) { ans.current = text; fresh.current = true; } }
    catch (e) { setOut({ text: (e as Error).message, bad: true }); }
  };
  const press = (k: string) => {
    if (k === '=') return equals();
    if (k === 'C') { setSrc(''); setOut(null); fresh.current = false; return; }
    if (k === '⌫') { setSrc((s) => s.replace(/(Ans|.)$/, '')); fresh.current = false; return; }
    const start = fresh.current ? (/[÷×−+^%]/.test(k) ? 'Ans' : '') : null;      // after =, an operator goes on from the answer
    fresh.current = false;
    setSrc((s) => (start ?? s) + (k === '√' ? '√(' : k));
  };
  const drag = {
    onPointerDown: (e: PointerEvent) => { if ((e.target as Element).closest('button')) return; e.currentTarget.setPointerCapture(e.pointerId); from.current = { x: e.clientX - at.x, y: e.clientY - at.y }; },
    onPointerMove: (e: PointerEvent) => { if (from.current) setAt({ x: Math.min(innerWidth - 120, Math.max(-24, e.clientX - from.current.x)), y: Math.min(24, Math.max(160 - innerHeight + 200, e.clientY - from.current.y)) }); },
    onPointerUp: () => { from.current = null; },
  };
  return (
    <section className="calc" aria-label="Calculator" style={{ translate: `${at.x}px ${at.y}px` }} onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onClose(); } }}>
      <header {...drag}>
        {graphing ? <Segmented label="Tool" value={tab} options={[{ id: 'calc', name: 'Calculator' }, { id: 'graph', name: 'Graph' }]} onChange={setTab} /> : <h2>Calculator</h2>}
        <button type="button" className="pl-tool" aria-label="Close the calculator" onClick={onClose}><Icon name="close" /></button>
      </header>
      {tab === 'graph' ? <Graph lines={lines} setLines={setLines} /> : (
        <>
          <input ref={input} className="calc-in num" aria-label="Sum" autoFocus value={src} autoComplete="off" spellCheck={false}
            onChange={(e) => { fresh.current = false; setSrc(e.target.value); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === '=') { e.preventDefault(); equals(); } }} />
          <output className="calc-out num" data-bad={out?.bad || undefined}>{out?.text ?? '\u00a0'}</output>
          <div className="calc-keys">{KEYS.map((k) => <button key={k} type="button" aria-label={SAY[k]} data-op={/^[^\d.]/.test(k) || undefined} data-eq={k === '=' || undefined} onClick={() => press(k)}>{k}</button>)}</div>
          {onUse && <button type="button" className="btn quiet calc-use" onClick={() => { if (out && !out.bad) onUse(out.text); else equals(); }}>{out && !out.bad ? `Use ${out.text} as the answer` : 'Work it out'}</button>}
        </>
      )}
    </section>
  );
}

const W = 320, H = 240;
function Graph({ lines, setLines }: { lines: string[]; setLines: (l: string[]) => void }) {
  const [half, setHalf] = useState(10);
  const [spot, setSpot] = useState<number | null>(null);
  const fns = useMemo(() => lines.map((s): Fn | string | null => { if (!s.trim()) return null; try { return compile(s.replace(/^\s*(y|f\(x\))\s*=/i, '')); } catch (e) { return (e as Error).message; } }), [lines]);
  const tall = (half * H) / W, X = (x: number) => ((x + half) / (2 * half)) * W, Y = (y: number) => H - ((y + tall) / (2 * tall)) * H;
  const step = [1, 2, 5, 10, 20, 50].find((s) => half / s <= 6) ?? 100;
  const ticks = (max: number) => Array.from({ length: 2 * Math.floor(max / step) + 1 }, (_, i) => (i - Math.floor(max / step)) * step);
  const path = (f: Fn) => {
    let d = '', up = true;
    for (let i = 0; i <= W; i++) {
      const y = f((i / W) * 2 * half - half);
      if (!Number.isFinite(y) || Math.abs(y) > tall * 8) { up = true; continue; }
      d += `${up ? 'M' : 'L'}${i} ${Y(y).toFixed(1)}`; up = false;
    }
    return d;
  };
  const x0 = spot === null ? null : Number(((spot / W) * 2 * half - half).toPrecision(3));
  return (
    <div className="graph">
      {lines.map((s, i) => {
        const f = fns[i];
        return <label key={i} data-n={i}><span>y =</span><input className="num" aria-label={`Line ${i + 1}`} placeholder={i ? '' : 'x^2 - 4'} value={s} spellCheck={false} autoComplete="off" onChange={(e) => setLines(lines.map((x, k) => (k === i ? e.target.value : x)))} />
          <b className="num">{typeof f === 'string' ? '?' : f && x0 !== null ? show(Number(f(x0).toPrecision(4))) : ''}</b></label>;
      })}
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Graph" onPointerMove={(e) => { const b = e.currentTarget.getBoundingClientRect(); setSpot(((e.clientX - b.left) / b.width) * W); }} onPointerLeave={() => setSpot(null)}>
        {ticks(half).map((t) => <g key={`x${t}`}><path className={t ? 'g-line' : 'g-axis'} d={`M${X(t)} 0V${H}`} />{t !== 0 && Math.abs(t) < half && <text x={X(t)} y={Y(0) + 11} textAnchor="middle">{t}</text>}</g>)}
        {ticks(tall).map((t) => <g key={`y${t}`}><path className={t ? 'g-line' : 'g-axis'} d={`M0 ${Y(t)}H${W}`} />{t !== 0 && Math.abs(t) < tall * .95 && <text x={X(0) - 4} y={Y(t) + 3} textAnchor="end">{t}</text>}</g>)}
        {fns.map((f, i) => typeof f === 'function' && <path key={i} className="g-fn" data-n={i} d={path(f)} />)}
        {spot !== null && <path className="g-spot" d={`M${spot} 0V${H}`} />}
      </svg>
      <div className="graph-foot"><span className="num">{x0 === null ? '\u00a0' : `x = ${x0}`}</span>
        <button type="button" className="pl-tool" aria-label="Zoom in" disabled={half <= 1.25} onClick={() => setHalf(half / 2)}>+</button><button type="button" className="pl-tool" aria-label="Zoom out" disabled={half >= 320} onClick={() => setHalf(half * 2)}>−</button></div>
    </div>
  );
}
