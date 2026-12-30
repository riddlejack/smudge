/* Markdown to tokens, with TeX, and a repair step so half-typed marks never flash. */
import { Marked, type Token, type TokenizerExtension, type TokensList } from 'marked';

export interface MathToken { type: 'math' | 'mathBlock'; raw: string; tex: string; display?: boolean }

const mathBlock: TokenizerExtension = {
  name: 'mathBlock',
  level: 'block',
  start: (src) => { const i = src.search(/(^|\n) {0,3}(\$\$|\\\[)/); return i < 0 ? undefined : i; },
  tokenizer(src) {
    const m = /^ {0,3}(?:\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\])[ \t]*(?:\n+|$)/.exec(src);
    return m ? { type: 'mathBlock', raw: m[0], tex: (m[1] ?? m[2] ?? '').trim() } : undefined;
  },
};

// Pandoc's rule: no space inside the dollars and no digit after them, so "$5 and $10" stays money.
const INLINE = /^(?:\$\$([^\n]+?)\$\$|\$(?![\s$])((?:\\[\s\S]|[^\\$\n])*?[^\s\\$]|\\[^\s])\$(?!\d)|\\\(([\s\S]+?)\\\)|\\\[([\s\S]+?)\\\])/;

const math: TokenizerExtension = {
  name: 'math',
  level: 'inline',
  start: (src) => { const i = src.search(/\$|\\\(|\\\[/); return i < 0 ? undefined : i; },
  tokenizer(src) {
    const m = INLINE.exec(src);
    return m ? { type: 'math', raw: m[0], tex: (m[1] ?? m[2] ?? m[3] ?? m[4] ?? '').trim(), display: !!(m[1] ?? m[4]) } : undefined;
  },
};

const marked = new Marked({ gfm: true, breaks: false, extensions: [mathBlock, math] });

/** A model stuck on one character can nest a thousand quotes or lists, which no parser or page survives. */
const DEEP = 24;
const tame = (s: string) => (/(?:[ \t]*(?:>|[-*+][ \t])){25}|\n[ \t]{100}/.test(s)
  ? s.replace(new RegExp(`^((?:[ \\t]*(?:>|[-*+][ \\t])){${DEEP}})(?:[ \\t]*(?:>|[-*+][ \\t]))+`, 'gm'), '$1 ').replace(/^[ \t]{100,}(?=(?:[-*+]|\d{1,9}[.)])[ \t])/gm, ' '.repeat(2 * DEEP)) : s);

export const parse = (text: string): TokensList => marked.lexer(tame(text));
/** Words and marks only, no blocks. */
export const parseInline = (text: string): Token[] => new marked.Lexer(marked.defaults).inlineTokens(text);

const blank = (m: string) => '\u0000'.repeat(m.length);
const maskCode = (s: string) => s.replace(/(`+)[^`]*?\1/g, blank);

/** Holds back what is still being typed at the end, and closes what is open. */
export function repair(text: string): string {
  let s = text.replace(/\r/g, '');

  // Inside a code fence nothing needs fixing, except the closing fence as it is typed.
  const { open: fence, end } = fences(s);
  if (fence) return s.replace(new RegExp(`\\n[ \\t]*${fence[0]}{1,${fence.length - 1}}$`), '');
  // The first characters of an opening fence.
  s = s.replace(/(^|\n) {0,3}(`{1,2}|~{1,2})$/, '$1');

  // Display math waits until it is whole.
  const open = openDisplay(s);
  if (open >= 0) s = s.slice(0, open);

  const at = Math.min(s.length, Math.max(s.lastIndexOf('\n\n') + 1, end)); // a finished code block is not looked at again
  return s.slice(0, at) + repairBlock(s.slice(at));
}

function repairBlock(block: string): string {
  let b = block;

  // A table's head shows once its rule row is typed.
  const lines = b.replace(/^\n+/, '').split('\n');
  const first = lines.findIndex((l) => /^\s*\|/.test(l));
  if (first >= 0 && lines.slice(first).every((l) => /^\s*\|/.test(l) || l === '')) {
    const rule = lines[first + 1];
    const cols = (l: string) => l.trim().replace(/^\||\|$/g, '').split('|').length;
    const whole = rule !== undefined && /^\s*\|(\s*:?-+:?\s*\|)+\s*$/.test(rule) && cols(rule) === cols(lines[first]!);
    if (!whole) return b.slice(0, b.length - lines.slice(first).join('\n').length);
    const cell = b.lastIndexOf('|') + 1; // the cell being typed
    return b.slice(0, cell) + repairBlock(b.slice(cell));
  }

  b = b.replace(/\\$/, '');
  // A lone marker could become a rule, a heading, a list or bold: wait for the next character.
  b = b.replace(/(^|\n)[ \t]*(?:[-=*_+#>]+|\d{1,3}[.)]?)[ \t]*$/, '$1');

  // Code spans first: marks inside them are not marks.
  const ticks = b.replace(/\\`/g, '').match(/`+/g) ?? [];
  const last = ticks.at(-1);
  if (last && ticks.filter((t) => t === last).length % 2 === 1) {
    if (b.endsWith(last)) b = b.slice(0, -last.length); else return b + last;
  }
  const bare = maskCode(b).replace(/\\[^()[\]]/g, blank);

  // TeX
  const paren = bare.lastIndexOf('\\(');
  if (paren >= 0 && bare.indexOf('\\)', paren) < 0 && !prose(bare.slice(paren + 2), 300)) return repairBlock(b.slice(0, paren));
  const dollar = openDollar(bare);
  if (dollar >= 0) {
    const tail = b.slice(dollar + 1);
    if (tail === '' || /^\d[\d.,]*$/.test(tail) || (tail.length < 160 && !/^[A-Za-z_]\w*[,.:;]?\s+[A-Za-z]{2,}/.test(tail) && (/^[^\s\d]/.test(tail) || (/^\d/.test(tail) && /[\\^_{=]/.test(tail))))) return repairBlock(b.slice(0, dollar));
  }

  // Links and images: the words show, the address waits.
  const link = /(!?)\[([^[\]]*)(?:\](?:\([^()]*)?)?$/.exec(bare);
  if (link && !/\[[ x]\]$/i.test(bare)) {
    const from = link.index + link[1]!.length + 1;
    b = b.slice(0, link.index) + (link[1] ? '' : b.slice(from, from + link[2]!.length));
  }
  // Tags: half of one waits, an open one is closed.
  b = b.replace(/<\/?[a-z]{0,6}$/i, '');
  const tags: string[] = [];
  for (const m of maskCode(b).matchAll(/<(\/?)(sub|sup|kbd|b|i|u|mark|s|strong|em)>/gi)) { if (!m[1]) tags.push(m[2]!); else if (tags.at(-1)?.toLowerCase() === m[2]!.toLowerCase()) tags.pop(); }
  return emphasis(b) + tags.reverse().map((t) => `</${t}>`).join('');
}

/** Too long, or too much like a sentence, to be a formula someone is still typing. */
const prose = (s: string, max: number) => s.length > max || /\n[ \t]*\n/.test(s) || /(?:^|\s)[A-Za-z]{1,12} [a-z]{2,12} [a-z]{2,12}\b/.test(s.replace(/\\[a-zA-Z]+(?:\s*\{[^{}]*\})?/g, '\\'));

function emphasis(block: string): string {
  let s = block.replace(/(^|[\s(])(\*{1,3}|_{1,3}|~{1,2})$/, '$1'); // just opened, nothing in it yet
  const text = maskCode(s).replace(/\$[^$\n]+\$/g, blank).replace(/\\[\s\S]/g, blank).replace(/(^|\n)([ \t]*)[*+-] /g, (m) => m.replace(/[*+-]/, '\u0000'));
  const stack: string[] = [];
  for (const m of text.matchAll(/\*{1,3}|~~|(?<![\p{L}\p{N}_])_{1,3}(?=\S)|_{1,3}(?![\p{L}\p{N}_])/gu)) {
    const mark = m[0], after = text[m.index + mark.length] ?? ' ', before = text[m.index - 1] ?? ' ';
    const opens = !/\s/.test(after), closes = !/\s/.test(before);
    if (closes && stack.at(-1) === mark) stack.pop();
    else if (closes && mark.length === 3 && stack.length > 1 && stack.at(-1)!.length + stack.at(-2)!.length === 3) stack.splice(-2);
    else if (opens) stack.push(mark);
    else if (closes && mark.length === 1 && stack.at(-1) === mark + mark && m.index + 1 === text.length) return s + mark; // "**bold*": one key from closed
  }
  if (!stack.length) return s;
  const end = /\s+$/.exec(s)?.[0] ?? '';
  return s.slice(0, s.length - end.length) + stack.reverse().join('') + end;
}

/** The fence still open, and where the last finished one ends. */
function fences(s: string): { open: string | null; end: number } {
  let open: string | null = null, at = 0, end = 0;
  for (const line of s.split('\n')) {
    at += line.length + 1;
    const m = /^[ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)*(`{3,}|~{3,})(.*)$/.exec(line); // also inside a list
    if (!m) continue;
    if (!open) { if (!(m[1]![0] === '`' && m[2]!.includes('`'))) open = m[1]!; }
    else if (m[1]![0] === open[0] && m[1]!.length >= open.length && !m[2]!.trim()) { open = null; end = Math.min(at, s.length); }
  }
  return { open, end };
}

/** Where a display formula that is still being typed begins, or -1. Code, finished formulas and TeX's own `\\[4pt]` are skipped. */
function openDisplay(s: string): number {
  const t = s.replace(/(^|\n) {0,3}(`{3,}|~{3,})[\s\S]*?\n {0,3}\2[`~]*(?=\n|$)/g, blank).replace(/(`+)[^`\n]*?\1/g, blank);
  for (let i = 0; i < t.length; i++) {
    const dollars = t.startsWith('$$', i);
    if (!dollars && t[i] === '\\' && t[i + 1] !== '[') { i++; continue; }
    if (!dollars && !t.startsWith('\\[', i)) continue;
    const end = t.indexOf(dollars ? '$$' : '\\]', i + 2);
    if (end >= 0) { i = end + 1; continue; }
    return prose(t.slice(i + 2), 1200) ? -1 : i;
  }
  return -1;
}

function openDollar(s: string): number {
  let i = 0, open = -1;
  while (i < s.length) {
    if (s[i] !== '$') { i++; continue; }
    if (s[i + 1] === '$') { i += 2; continue; }
    const m = INLINE.exec(s.slice(i));
    if (m) { i += m[0].length; open = -1; continue; }
    open = i++;
  }
  return open;
}
