/* Question text and passages that can be highlighted, and sentences that can be picked in the passage. */
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import type { Choice, Passage } from '../../api/types';
import { Segmented } from '../../ui';
import { FigureView, Rich } from '../../ui/Rich';
import { add, canMark, charAt, clear, findText, paint, selected, type Span } from './marks';

interface TextProps { name: string; text: string; marks: Span[]; slots?: Record<string, ReactNode>; focus?: string | null; sentences?: Sentences }
export interface Sentences { choices: Choice[]; picked: string | null; onPick?: (id: string) => void }

/** `data-mark` is how the bar over a selection knows which text it is in. */
export function Marked({ name, text, marks, slots, focus, sentences }: TextProps) {
  const box = useRef<HTMLDivElement>(null);
  const [turn, setTurn] = useState(0);
  const [over, setOver] = useState<string | null>(null);
  useEffect(() => {                                   // maths and figures can arrive after the words
    const o = new MutationObserver(() => setTurn((n) => n + 1));
    o.observe(box.current!, { childList: true, subtree: true, characterData: true });
    return () => o.disconnect();
  }, []);
  const spans = JSON.stringify(marks);
  useLayoutEffect(() => paint('marked', box.current!, JSON.parse(spans)), [spans, turn, text]);
  const find = (id: string | null) => { const c = sentences?.choices.find((x) => x.id === id); const s = c && findText(box.current!, c.text); return s ? [s] : []; };
  useLayoutEffect(() => paint('sentence-over', box.current!, find(over)), [over, turn]);
  useLayoutEffect(() => paint('sentence', box.current!, find(sentences?.picked ?? null)), [sentences?.picked, turn]);
  const under = (e: { clientX: number; clientY: number }): string | null => {
    const i = sentences?.onPick ? charAt(box.current!, e.clientX, e.clientY) : null;
    return i === null ? null : sentences!.choices.find((c) => { const s = findText(box.current!, c.text); return s && i >= s.start && i <= s.end; })?.id ?? null;
  };
  return (
    <div ref={box} className="prose" data-mark={name} data-picking={over ? '' : undefined}
      onPointerMove={sentences?.onPick ? (e) => setOver(under(e)) : undefined} onPointerLeave={sentences ? () => setOver(null) : undefined}
      onClick={sentences?.onPick ? (e) => { const id = getSelection()?.isCollapsed ? under(e) : null; if (id) sentences.onPick!(id); } : undefined}>
      <Rich text={text} slots={slots} focus={focus} />
    </div>
  );
}

/** Short enough to sit above its question on a phone, not behind a tab: every SAT text, and the short GRE and GMAT ones. */
export const short = (p: Passage): boolean => p.kind !== 'tabs' && [p.body, ...p.parts.map((x) => x.body)].join(' ').trim().split(/\s+/).length <= 160;

export function PassageView({ p, marks, focus, sentences }: { p: Passage; marks: (key: string) => Span[]; focus?: string | null; sentences?: Sentences }) {
  const [tab, setTab] = useState(() => p.parts.find((x) => focus && x.body.includes(`{#${focus}}`))?.id ?? p.parts[0]?.id ?? '');
  const parts = p.kind === 'tabs' ? p.parts.filter((x) => x.id === tab) : p.parts;
  return (
    <article className="passage" aria-label="Passage">
      {p.title && <h2>{p.title}</h2>}
      {p.body && <Marked name="passage" text={p.body} marks={marks('passage')} focus={focus} sentences={sentences} />}
      {p.figure && <FigureView spec={p.figure} />}
      {p.kind === 'tabs' && <Segmented label="Source" value={tab} options={p.parts.map((x) => ({ id: x.id, name: x.label }))} onChange={setTab} />}
      {parts.map((x) => (
        <section key={x.id}>
          {p.kind !== 'tabs' && <h3>{x.label}</h3>}
          <Marked name={`passage:${x.id}`} text={x.body} marks={marks(`passage:${x.id}`)} focus={focus} sentences={sentences} />
          {x.figure && <FigureView spec={x.figure} />}
        </section>
      ))}
    </article>
  );
}

/** Highlight and Clear, over the words just selected. H does the same. */
export function MarkBar({ get, set }: { get: (key: string) => Span[]; set: (key: string, spans: Span[]) => void }) {
  const [now, setNow] = useState<ReturnType<typeof selected>>(null);
  const live = useRef({ get, set, now });
  live.current = { get, set, now };
  const act = (kind: 'add' | 'clear') => {
    const n = live.current.now;
    if (!n) return;
    live.current.set(n.key, (kind === 'add' ? add : clear)(live.current.get(n.key), n));
    getSelection()?.removeAllRanges();
    setNow(null);
  };
  useEffect(() => {
    if (!canMark) return;
    let t = 0;
    const look = () => { clearTimeout(t); t = window.setTimeout(() => setNow(selected()), 140); };
    const hide = () => setNow(null);
    const key = (e: KeyboardEvent) => { if (live.current.now && e.key.toLowerCase() === 'h' && !e.metaKey && !e.ctrlKey && !e.altKey) { e.preventDefault(); act('add'); } };
    document.addEventListener('selectionchange', look);
    document.addEventListener('scroll', hide, true);
    document.addEventListener('keydown', key);
    return () => { clearTimeout(t); document.removeEventListener('selectionchange', look); document.removeEventListener('scroll', hide, true); document.removeEventListener('keydown', key); };
  }, []);
  if (!now) return null;
  const touching = get(now.key).some((m) => m.start < now.end && m.end > now.start), top = now.rect.top - 48;
  return (
    <div className="markbar" role="toolbar" aria-label="Selected words" style={{ left: Math.min(Math.max(now.rect.left + now.rect.width / 2, 90), innerWidth - 90), top: top > 8 ? top : now.rect.bottom + 8 }} onPointerDown={(e) => e.preventDefault()}>
      <button type="button" onClick={() => act('add')}>Highlight<kbd>H</kbd></button>
      {touching && <button type="button" onClick={() => act('clear')}>Clear</button>}
    </div>
  );
}
