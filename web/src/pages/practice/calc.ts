/* A small calculator language: + - * / ^ ! ( ) sqrt abs sin cos tan ln log pi e x. No eval. `compile` gives a function of x. */
export type Fn = (x: number) => number;
const FNS: Record<string, Fn> = { sqrt: Math.sqrt, abs: Math.abs, sin: Math.sin, cos: Math.cos, tan: Math.tan, ln: Math.log, log: Math.log10 };

export function compile(src: string): Fn {
  const s = src.toLowerCase().replaceAll('×', '*').replaceAll('÷', '/').replace(/[−–]/g, '-').replaceAll('√', 'sqrt').replaceAll('π', 'pi').replaceAll('²', '^2').replace(/(\d),(?=\d{3})/g, '$1');
  const toks = s.match(/\d+\.?\d*|\.\d+|sqrt|abs|sin|cos|tan|ln|log|pi|[a-z]|\S/g) ?? [];
  if (!toks.length) throw new Error('Nothing to work out yet.');
  let i = 0;
  const eat = (t: string) => (toks[i] === t ? (i++, true) : false);
  const sum = (): Fn => {
    let a = product();
    for (;;) {
      const l = a;
      if (eat('+')) { const r = product(); a = (x) => l(x) + r(x); } else if (eat('-')) { const r = product(); a = (x) => l(x) - r(x); } else return a;
    }
  };
  const product = (): Fn => {
    let a = signed();
    for (;;) {
      const l = a;
      if (eat('*')) { const r = signed(); a = (x) => l(x) * r(x); } else if (eat('/')) { const r = signed(); a = (x) => l(x) / r(x); }
      else if (toks[i] !== undefined && /^[a-z(\d.]/.test(toks[i]!)) { const r = power(); a = (x) => l(x) * r(x); }      // 2x, 3(4 + 1)
      else return a;
    }
  };
  const signed = (): Fn => { if (eat('-')) { const a = signed(); return (x) => -a(x); } eat('+'); return power(); };
  const power = (): Fn => {
    let a = atom();
    while (eat('!')) { const l = a; a = (x) => { const n = l(x); if (n < 0 || n > 170 || n % 1) return NaN; let p = 1; for (let k = 2; k <= n; k++) p *= k; return p; }; }
    if (eat('%')) { const l = a; a = (x) => l(x) / 100; }
    if (!eat('^')) return a;
    const r = signed(), l = a;
    return (x) => l(x) ** r(x);
  };
  const atom = (): Fn => {
    const t = toks[i++];
    if (t === undefined) throw new Error('Something is missing at the end.');
    if (/^[\d.]/.test(t)) { const n = Number(t); return () => n; }
    if (t === '(') { const a = sum(); if (!eat(')') && i < toks.length) throw new Error('A bracket is not closed.'); return a; }
    if (t === 'x') return (x) => x;
    if (t === 'pi') return () => Math.PI;
    if (t === 'e') return () => Math.E;
    const f = FNS[t];
    if (f) { const a = power(); return (x) => f(a(x)); }
    throw new Error(`"${t}" is not something it knows.`);
  };
  const out = sum();
  if (i < toks.length) throw new Error(`"${toks[i]}" does not fit there.`);
  return out;
}
/** Ten digits, no floating point dust: 0.1 + 0.2 is 0.3. */
export function show(n: number): string {
  if (!Number.isFinite(n)) return 'No answer';
  const r = Number(n.toPrecision(10));
  return Math.abs(r) >= 1e12 || (r !== 0 && Math.abs(r) < 1e-7) ? r.toExponential(6).replace(/\.?0+e/, 'e') : String(r);
}
