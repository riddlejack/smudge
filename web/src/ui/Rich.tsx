/* Question text and figures, drawn by chatkit so a question looks the same on its page and in the chat. */
import '../chatkit/chatkit.css';
import { useMemo, type ReactNode } from 'react';
import type { FigureSpec } from '../api/types';
import { Figure, Inline, Markdown, type FigureSpec as KitFigure, type Renderers } from '../chatkit';

const SLOT = '#slot-', MARK = '#mark-';

/** Our two marks become links the kit already knows, and `link` below turns them into controls. TeX braces are left alone. */
export function withMarks(text: string, slots: string[]): string {
  return text
    .replace(/\{\{(\w+)\}\}/g, (all, id: string) => (slots.includes(id) ? `[${id}](${SLOT}${id})` : all))
    .replace(/\[((?:[^\][]|\[[^\][]*\])+)\]\{#([\w-]+)\}/g, (_, words: string, id: string) => `[${words}](${MARK}${id})`);
}

/** Markdown with TeX. `inline` for a choice. `slots` puts a control where the stem says {{id}}. `focus` underlines [words]{#id}. */
export function Rich({ text, inline, slots, focus }: { text: string; inline?: boolean; slots?: Record<string, ReactNode>; focus?: string | null }) {
  const source = useMemo(() => withMarks(text, Object.keys(slots ?? {})), [text, slots]);
  const renderers: Renderers = useMemo(() => ({
    link: (href, children) => {
      if (href.startsWith(SLOT)) return <span className="rich-slot">{slots?.[href.slice(SLOT.length)]}</span>;
      if (href.startsWith(MARK)) return href.slice(MARK.length) === focus ? <mark className="rich-focus" id={focus ?? undefined}>{children}</mark> : <span>{children}</span>;
      return undefined;
    },
  }), [slots, focus]);
  return inline ? <span className="rich"><Inline text={text} /></span> : <div className="rich"><Markdown text={source} renderers={renderers} /></div>;
}

export function FigureView({ spec, title }: { spec: FigureSpec; title?: string }) {
  return <Figure spec={spec as KitFigure} title={title} />;
}
