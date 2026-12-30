/* Highlighting. A mark is a character range over the text as shown. It is painted with the CSS Custom Highlight API,
   which never touches the page's elements, so React and the maths stay as they are. */
import type { Mark } from '../../api/types';

export const canMark = typeof CSS !== 'undefined' && 'highlights' in CSS && typeof Highlight !== 'undefined';
export type Span = { start: number; end: number };

export function textNodes(root: Node): Text[] {
  const out: Text[] = [], w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) out.push(w.currentNode as Text);
  return out;
}
export function toRange(root: Node, { start, end }: Span): Range | null {
  const r = document.createRange();
  let at = 0, open = false;
  for (const t of textNodes(root)) {
    const to = at + t.data.length;
    if (!open && start < to) { r.setStart(t, Math.max(0, start - at)); open = true; }
    if (open && end <= to) { r.setEnd(t, Math.max(0, end - at)); return r; }
    at = to;
  }
  return null;
}
export function offsetOf(root: Node, node: Node, offset: number): number {
  const r = document.createRange();
  r.selectNodeContents(root);
  r.setEnd(node, offset);
  return r.toString().length;
}
/** Add a span, joining any it touches. */
export function add(list: Span[], s: Span): Span[] {
  const near = list.filter((m) => m.start <= s.end && m.end >= s.start);
  return [...list.filter((m) => !near.includes(m)), { start: Math.min(s.start, ...near.map((m) => m.start)), end: Math.max(s.end, ...near.map((m) => m.end)) }].sort((a, b) => a.start - b.start);
}
export function clear(list: Span[], s: Span): Span[] {
  return list.flatMap((m) => (m.end <= s.start || m.start >= s.end ? [m] : [{ start: m.start, end: Math.min(m.end, s.start) }, { start: Math.max(m.start, s.end), end: m.end }].filter((x) => x.start < x.end)));
}

/** A text's address: "stem", "passage" or "passage:part". */
export const place = (m: Pick<Mark, 'where' | 'part'>): string => (m.part ? `${m.where}:${m.part}` : m.where);
export const at = (key: string, list: Mark[]): Span[] => list.filter((m) => place(m) === key);
export const put = (key: string, list: Mark[], spans: Span[]): Mark[] => {
  const [where, part] = key.split(':') as [Mark['where'], string?];
  return [...list.filter((m) => place(m) !== key), ...spans.map((s) => ({ where, ...(part ? { part } : {}), start: s.start, end: s.end }))];
};

/** The words selected inside one [data-mark] text, without the spaces at either end. */
export function selected(): (Span & { key: string; rect: DOMRect }) | null {
  const sel = getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return null;
  const r = sel.getRangeAt(0), box = r.commonAncestorContainer;
  const root = (box instanceof Element ? box : box.parentElement)?.closest<HTMLElement>('[data-mark]');
  if (!root) return null;
  let start = offsetOf(root, r.startContainer, r.startOffset), end = start + r.toString().length;
  const text = root.textContent ?? '';
  while (start < end && /\s/.test(text[start]!)) start++;
  while (end > start && /\s/.test(text[end - 1]!)) end--;
  return end > start ? { key: root.dataset.mark!, start, end, rect: r.getBoundingClientRect() } : null;
}

/** Paint ranges under a CSS name (::highlight(name)). Returns the way to take them off again. */
export function paint(name: string, root: Node, spans: Span[]): () => void {
  if (!canMark || !spans.length) return () => {};
  const h = CSS.highlights.get(name) ?? new Highlight();
  CSS.highlights.set(name, h);
  const rs = spans.map((s) => toRange(root, s)).filter((r): r is Range => !!r);
  for (const r of rs) h.add(r);
  return () => { for (const r of rs) h.delete(r); };
}

const squash = (s: string) => {
  let out = '';
  const from: number[] = [];
  for (let i = 0; i < s.length; i++) if (!/\s/.test(s[i]!)) { out += s[i]; from.push(i); }
  return { out, from };
};
/** Where a sentence sits in the text, spaces aside. Null when it is not there word for word. */
export function findText(root: Node, words: string): Span | null {
  const t = squash(root.textContent ?? ''), w = squash(words.replace(/\[([^\]]*)\]\{#\w+\}/g, '$1').replace(/[*_`\\]/g, '')).out;
  const i = w ? t.out.indexOf(w) : -1;
  return i < 0 ? null : { start: t.from[i]!, end: t.from[i + w.length - 1]! + 1 };
}
/** The character under a pointer. */
export function charAt(root: Node, x: number, y: number): number | null {
  const d = document as Document & { caretPositionFromPoint?(x: number, y: number): { offsetNode: Node; offset: number } | null; caretRangeFromPoint?(x: number, y: number): Range | null };
  const p = d.caretPositionFromPoint?.(x, y), r = p ? null : d.caretRangeFromPoint?.(x, y);
  const node = p?.offsetNode ?? r?.startContainer, offset = p?.offset ?? r?.startOffset ?? 0;
  return node && root.contains(node) ? offsetOf(root, node, offset) : null;
}
