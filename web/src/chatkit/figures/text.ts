/* Short maths for SVG text: "$x^2$", "30^\circ", "5\sqrt{2}" become plain characters with raised and lowered runs. */
export interface Run { text: string; shift: 0 | 1 | -1; /** Under a root's bar. The sign itself is drawn, not written. */ root?: boolean; /** A variable, set like the formulas in the text. */ italic?: boolean }
/** Room for the root sign, in sizes. */
export const SIGN = 0.62;

const WORDS: Record<string, string> = {
  alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ', theta: 'θ', phi: 'φ', pi: 'π', sigma: 'σ', mu: 'μ', lambda: 'λ', omega: 'ω', Delta: 'Δ',
  circ: '°', degree: '°', angle: '∠', triangle: '△', times: '×', cdot: '·', div: '÷', pm: '±', le: '≤', leq: '≤', ge: '≥', geq: '≥', ne: '≠', neq: '≠',
  approx: '≈', infty: '∞', cong: '≅', sim: '∼', parallel: '∥', perp: '⊥', to: '→', cup: '∪', cap: '∩', ldots: '…', quad: ' ', left: '', right: '', displaystyle: '',
};

export function runs(source: string): Run[] {
  let s = String(source).replace(/\$|\\\(|\\\)/g, '').replace(/\*\*/g, '');
  for (let i = 0; i < 4; i++) {
    s = s.replace(/\\d?frac\{([^{}]*)\}\{([^{}]*)\}/g, (_, a, b) => `${paren(a)}/${paren(b)}`)
      .replace(/\\sqrt\{([^{}]*)\}/g, (_, a) => `\u0001${a}\u0002`)
      .replace(/\\(?:text|mathrm|mathbf|overline|textbf)\{([^{}]*)\}/g, '$1');
  }
  s = s.replace(/\^\{?\\circ\}?/g, '°').replace(/\\([a-zA-Z]+)\s?/g, (m, w) => WORDS[w] ?? m.slice(1)).replace(/\\([%$#&_{} ,;])/g, (_, c) => (c === ',' || c === ';' ? ' ' : c)).replace(/(^|[\s(=+])-(?=[\dA-Za-z√\u0001])/g, '$1−');
  // A lone small letter is a variable, unless the label is made of words or the letter is a unit, as in "5 m".
  const maths = !/[A-Za-z]{2,}/.test(s.replace(/\b(?:sin|cos|tan|log|ln|max|min|mod)\b/g, ''));
  const out: Run[] = [];
  let root = false;
  const add = (whole: string, shift: Run['shift']) => { if (!maths) { join(whole, shift); return; } for (const [i, bit] of whole.split(/(?<![A-Za-z])([a-z])(?![A-Za-z])/).entries()) join(bit, shift, i % 2 === 1 && !(/^\d\s$/.test(whole.slice(-3, -1)) && whole.endsWith(bit))); };
  const join = (text: string, shift: Run['shift'], italic = false) => { const last = out.at(-1); if (!text) return; if (last && last.shift === shift && !!last.root === root && !!last.italic === italic) last.text += text; else out.push({ text, shift, ...(root ? { root } : {}), ...(italic ? { italic } : {}) }); };
  const put = (text: string, shift: Run['shift']) => { for (const bit of text.split(/([\u0001\u0002])/)) { if (bit === '\u0001') root = true; else if (bit === '\u0002') root = false; else add(bit, shift); } };
  for (const m of s.matchAll(/([\^_])(?:\{([^{}]*)\}|(-?[A-Za-z0-9°])|)|[^\^_]+/g)) {
    if (m[1]) put((m[2] ?? m[3] ?? m[1]).replace('-', '−'), m[1] === '^' ? 1 : -1);
    else put(m[0].replace(/[{}]/g, ''), 0);
  }
  return out;
}
const paren = (s: string) => (/^[\w.√°π\u0001\u0002]+$/.test(s) ? s : `(${s})`);

export const plainText = (s: string) => runs(s).map((r, i, a) => (r.root && !a[i - 1]?.root ? '√' : '') + r.text).join('');

let ctx: CanvasRenderingContext2D | null | undefined;
let family = '';

/** Width in px. Without a canvas (tests, a server) it guesses a little wide. */
export function widthOf(source: string, size: number, weight = 500): number {
  if (ctx === undefined && typeof document !== 'undefined') {
    try { ctx = document.createElement('canvas').getContext('2d'); } catch { ctx = null; }
    if (ctx) family = getComputedStyle(document.documentElement).getPropertyValue('--font-ui').trim() || 'sans-serif';
  }
  return runs(source).reduce((w, r, i, all) => w + (r.root && !all[i - 1]?.root ? size * SIGN : 0) + runWidth(r, size, weight), 0);
}

export function runWidth(r: Run, size: number, weight = 500): number {
  const px = (r.shift ? size * 0.72 : size) * (r.italic ? 1.08 : 1);
  if (!ctx) return r.text.length * px * 0.6;
  ctx.font = r.italic ? `italic 400 ${px}px KaTeX_Math, serif` : `${weight} ${px}px ${family}`;
  return ctx.measureText(r.text).width;
}

/** Breaks a label into lines no wider than `max`. */
export function wrap(source: string, size: number, max: number, weight?: number): string[] {
  const out: string[] = [];
  let line = '';
  for (const word of String(source).split(/\s+/)) {
    const next = line ? `${line} ${word}` : word;
    if (line && widthOf(next, size, weight) > max) { out.push(line); line = word; } else line = next;
  }
  if (line) out.push(line);
  return out;
}
