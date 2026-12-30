/* A small calculator for "2x^2 - 1", "sqrt(x)", "|x-3|". No eval. */
import { FigureError } from './solve';

export type Fn = (x: number, y?: number) => number;

const FUNCS: Record<string, (n: number) => number> = {
  sin: Math.sin, cos: Math.cos, tan: Math.tan, sqrt: Math.sqrt, abs: Math.abs, ln: Math.log, log: Math.log10, exp: Math.exp, floor: Math.floor, ceil: Math.ceil,
  asin: Math.asin, acos: Math.acos, atan: Math.atan, cbrt: Math.cbrt, sign: Math.sign,
};

export function compile(source: string): Fn {
  if (typeof source !== 'string' || !source.trim() || source.length > 300) throw new FigureError('A function needs an expression in x.');
  const s = source.replace(/\$|\\left|\\right/g, '').replace(/−|–/g, '-').replace(/·|×|\\cdot|\\times/g, '*').replace(/÷/g, '/').replace(/\\frac\{([^{}]*)\}\{([^{}]*)\}/g, '(($1)/($2))')
    .replace(/\\?sqrt\{([^{}]*)\}/g, 'sqrt($1)').replace(/√\(/g, 'sqrt(').replace(/√(\w+)/g, 'sqrt($1)').replace(/π|\\pi/g, 'pi').replace(/²/g, '^2').replace(/³/g, '^3').replace(/\*\*/g, '^').replace(/[{]/g, '(').replace(/[}]/g, ')').replace(/\\/g, '');
  const toks = s.match(/\d+(?:\.\d+)?|\.\d+|[a-zA-Z]+|[-+*/^()|,]|\S/g) ?? [];
  const list = toks.flatMap((t) => (/^[a-zA-Z]+$/.test(t) && !(t in FUNCS) && t !== 'pi' ? split(t, source) : [t]));
  let i = 0;
  const peek = () => list[i];
  const fail = (): never => { throw new FigureError(`Cannot read "${source}"${peek() ? ` at "${peek()}"` : ''}.`); };
  const take = (t: string) => { if (list[i] !== t) fail(); i++; };

  const sum = (bar: boolean): Fn => {
    let a = product(bar);
    while (peek() === '+' || peek() === '-') { const op = list[i++], l = a, r = product(bar); a = op === '+' ? (x, y) => l(x, y) + r(x, y) : (x, y) => l(x, y) - r(x, y); }
    return a;
  };
  const product = (bar: boolean): Fn => {
    let a = unary(bar);
    for (;;) {
      const t = peek(), l = a;
      if (t === '*') { i++; const r = unary(bar); a = (x, y) => l(x, y) * r(x, y); }
      else if (t === '/') { i++; const r = unary(bar); a = (x, y) => l(x, y) / r(x, y); }
      else if (t !== undefined && (/^[\d.a-zA-Z(]/.test(t) || (t === '|' && !bar))) { const r = power(bar); a = (x, y) => l(x, y) * r(x, y); }
      else return a;
    }
  };
  const unary = (bar: boolean): Fn => {
    if (peek() === '-') { i++; const a = unary(bar); return (x, y) => -a(x, y); }
    if (peek() === '+') { i++; return unary(bar); }
    return power(bar);
  };
  const power = (bar: boolean): Fn => {
    const a = atom(bar);
    if (peek() !== '^') return a;
    i++;
    const r = unary(bar);
    return (x, y) => Math.pow(a(x, y), r(x, y));
  };
  const atom = (bar: boolean): Fn => {
    const t = peek();
    if (t === undefined) return fail();
    if (/^[\d.]/.test(t)) { i++; const n = Number(t); return () => n; }
    if (t === 'x') { i++; return (x) => x; }
    if (t === 'y') { i++; return (_, y) => y ?? NaN; }
    if (t === 'e') { i++; return () => Math.E; }
    if (t === 'pi') { i++; return () => Math.PI; }
    if (t in FUNCS) {
      i++;
      const f = FUNCS[t]!;
      let arg: Fn;
      if (peek() === '(') { i++; arg = sum(false); take(')'); } else arg = power(bar);
      return (x, y) => f(arg(x, y));
    }
    if (t === '(') { i++; const a = sum(false); take(')'); return a; }
    if (t === '|' && !bar) { i++; const a = sum(true); take('|'); return (x, y) => Math.abs(a(x, y)); }
    return fail();
  };
  const f = sum(false);
  if (i < list.length) fail();
  return f;
}

function split(word: string, source: string): string[] {
  const out: string[] = [];
  let w = word;
  while (w) {
    const f = Object.keys(FUNCS).filter((k) => w.startsWith(k)).sort((a, b) => b.length - a.length)[0] ?? (w.startsWith('pi') ? 'pi' : /^[xye]/.test(w) ? w[0]! : '');
    if (!f) throw new FigureError(`Cannot read "${word}" in "${source}". Use x.`);
    out.push(f);
    w = w.slice(f.length);
  }
  return out;
}

export type Curve = { type: 'y'; f: Fn } | { type: 'x'; at: number };

/** "x^2", "y = x^2", "f(x) = x^2" or the vertical line "x = 3". */
export function curve(source: string): Curve {
  const m = /^\s*x\s*=\s*(.+)$/.exec(String(source));
  if (m) return { type: 'x', at: compile(m[1]!)(0) };
  return { type: 'y', f: compile(String(source).replace(/^\s*(?:y|[a-zA-Z]\s*\(\s*x\s*\))\s*=\s*/, '')) };
}

export interface Bound { axis: 'x' | 'y'; op: '<' | '>' ; strict: boolean; f: Fn }

/** "y > 2x - 1 and x <= 3" */
export function condition(source: string): Bound[] {
  return String(source).replace(/≤|\\leq?/g, '<=').replace(/≥|\\geq?/g, '>=').split(/\s+and\s+|,|&&?/).flatMap((part) => {
    const bits = part.split(/(<=|>=|<|>)/).map((b) => b.trim());
    if (bits.length !== 3 && bits.length !== 5) throw new FigureError(`Cannot read the region "${source}". Write it like "y > 2x - 1".`);
    const out: Bound[] = [];
    for (let i = 0; i + 2 < bits.length; i += 2) {
      let [l, op, r] = [bits[i]!, bits[i + 1]!, bits[i + 2]!];
      if (r === 'x' || r === 'y') { if (!(l === 'y')) { [l, r] = [r, l]; op = op.includes('<') ? op.replace('<', '>') : op.replace('>', '<'); } }
      if (l !== 'x' && l !== 'y') throw new FigureError(`Cannot read the region "${source}". Put x or y alone on one side.`);
      out.push({ axis: l, op: op[0] as '<' | '>', strict: op.length === 1, f: compile(r) });
    }
    return out;
  });
}
