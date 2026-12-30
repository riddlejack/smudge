import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { AskValue, AssistantMessage, Attachment, Message, Part, UserMessage } from '../types';
import { openAsk, plain } from '../core/reducer';
import { RendererContext, type Renderers } from '../renderers';
import { Figure } from '../figures/Figure';
import { Markdown } from '../markdown/Markdown';
import { CopyButton } from './CopyButton';
import { Hint } from './Hint';
import { Icon } from './Icon';
import { AskCard, ThinkRow, ToolRow, useElapsed } from './Rows';

export interface TranscriptProps {
  messages: Message[];
  running: boolean;
  renderers?: Renderers | undefined;
  onAnswer?: ((askId: string, value: AskValue) => void) | undefined;
  onRetry?: (() => void) | undefined;
  /** Answer false when it was refused, and the words stay in their box. */
  onEdit?: ((messageId: string, text: string) => void | Promise<boolean>) | undefined;
  onSide?: ((messageId: string, quote?: string) => void) | undefined;
  onSent?: ((messageId: string) => void) | undefined;
  modelName?: ((provider: string, model: string) => string) | undefined;
  /** A composer elsewhere takes typed answers, so question cards need no box of their own. */
  typed?: boolean | undefined;
  /** Shown above the first message. */
  top?: ReactNode;
}

const none: Renderers = {};

export function Transcript(p: TranscriptProps) {
  const { messages, running } = p;
  const box = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const stick = useRef(true);
  const lastTop = useRef(0);
  const up = useRef(0);
  const anchor = useRef<string | null>(null);
  const [away, setAway] = useState(false);

  const down = useCallback((smooth = false) => {
    const el = box.current;
    if (!el) return;
    stick.current = true;
    setAway(false);
    el.scrollTo({ top: el.scrollHeight, behavior: smooth && !matchMedia('(prefers-reduced-motion: reduce)').matches ? 'smooth' : 'instant' });
  }, []);

  // Follow the text only while the reader is at the end. Any move up lets go, however slow. Coming back down to the end takes hold again.
  const onScroll = () => {
    const el = box.current!;
    const rest = el.scrollHeight - el.scrollTop - el.clientHeight, moved = el.scrollTop - lastTop.current;
    if (moved < 0) { up.current -= moved; if (up.current > 2 && rest > 4) stick.current = false; }
    else if (moved > 0) { up.current = 0; if (rest < 24) stick.current = true; }
    lastTop.current = el.scrollTop;
    setAway(!stick.current && rest > 120);
  };
  useLayoutEffect(() => {
    const el = box.current, body = inner.current;
    if (!el || !body) return;
    const go = () => { if (el.scrollHeight > el.clientHeight) { stick.current = false; up.current = 0; } };
    const wheel = (e: WheelEvent) => { if (e.deltaY < 0) go(); };
    const key = (e: KeyboardEvent) => { if (['PageUp', 'ArrowUp', 'Home'].includes(e.key) && e.target === el) go(); };
    let y = 0;
    const touch = (e: TouchEvent) => { const now = e.touches[0]?.clientY ?? 0; if (e.type === 'touchmove' && now > y + 1) go(); y = now; };
    el.addEventListener('wheel', wheel, { passive: true });
    el.addEventListener('keydown', key);
    el.addEventListener('touchstart', touch, { passive: true });
    el.addEventListener('touchmove', touch, { passive: true });
    const follow = () => {
      room();
      if (stick.current) { el.scrollTop = el.scrollHeight; lastTop.current = el.scrollTop; } else setAway(el.scrollHeight - el.scrollTop - el.clientHeight > 120);
    };
    follow();
    const o = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(follow);
    o?.observe(body); o?.observe(el);
    return () => { o?.disconnect(); el.removeEventListener('wheel', wheel); el.removeEventListener('keydown', key); el.removeEventListener('touchstart', touch); el.removeEventListener('touchmove', touch); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** Keeps an empty screen under the last question, so the reply grows into it and nothing above moves. */
  const room = () => {
    const el = box.current!, body = inner.current!;
    const at = anchor.current && body.querySelector<HTMLElement>(`[data-id="${CSS.escape(anchor.current)}"]`);
    if (!at) { body.style.minHeight = ''; return null; }
    const top = Math.max(0, at.offsetTop - 22);
    body.style.minHeight = `${top + el.clientHeight}px`;
    return top;
  };
  // A question that was just asked goes to the top and stays there. The end is followed again when the reader goes there.
  const last = messages.at(-1);
  const asked = running && last?.role === 'user' ? last.id : null;
  useLayoutEffect(() => {
    const el = box.current;
    if (!el || !asked || (last?.role === 'user' && last.auto && !stick.current && el.scrollHeight - el.scrollTop - el.clientHeight > 120)) return;
    anchor.current = asked;
    const top = room();
    if (top === null) return;
    stick.current = false;
    setAway(false);
    el.scrollTop = lastTop.current = top;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [asked]);

  const { onAnswer } = p;
  const answer = useMemo(() => (onAnswer ? (id: string, v: AskValue) => { onAnswer(id, v); } : undefined), [onAnswer]);

  // Opening a row is reading, not following.
  const letGo = (e: React.MouseEvent) => { if ((e.target as Element).closest('.ck-line, summary, .ck-link')) stick.current = false; };

  const waiting = running && (last?.role !== 'assistant' || last.status !== 'running');
  const ask = running ? openAsk(messages) : undefined;
  const lastTurn = messages.findLastIndex((m) => m.role === 'assistant');
  return (
    <RendererContext value={p.renderers ?? none}>
      <div className="ck-transcript">
        <div className="ck-scroll" ref={box} onScroll={onScroll} onClickCapture={letGo} tabIndex={0} role="log" aria-label="Conversation" aria-live="off">
          <div className="ck-thread" ref={inner}>
            {p.top}
            {messages.map((m, i) => (m.role === 'user'
              ? <User key={m.id} m={m} onEdit={running ? undefined : p.onEdit} />
              : <Reply key={m.id} m={m} last={i === lastTurn && !waiting} onAnswer={answer} onRetry={i === messages.length - 1 && !running ? p.onRetry : undefined} onSide={p.onSide} onSent={p.onSent} modelName={p.modelName} typed={p.typed} />))}
            {waiting ? <Waiting /> : null}
          </div>
        </div>
        {away ? <button type="button" className="ck-jump" data-live={running || undefined} aria-label={running ? 'Follow the reply' : 'Go to the latest'} title={running ? undefined : 'Go to the latest'} onClick={() => down(true)}><Icon name="down" size={running ? 14 : 16} />{running ? 'Follow' : null}</button> : null}
        <p className="ck-sr" role="status">{ask ? `Needs your answer: ${ask.title}` : running ? 'Working' : last?.role === 'assistant' ? 'Reply finished' : ''}</p>
      </div>
    </RendererContext>
  );
}

function Waiting() {
  const s = useElapsed(true);
  return <div className="ck-reply"><div className="ck-line"><span className="ck-rowlabel ck-live">Thinking</span>{s > 3 ? <span className="ck-rowmeta">{s} s</span> : null}</div></div>;
}

const WAIT = <Waiting />;

const User = memo(function User({ m, onEdit }: { m: UserMessage; onEdit?: TranscriptProps['onEdit'] }) {
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const pencil = useRef<HTMLButtonElement>(null);
  const cancel = () => { setDraft(null); requestAnimationFrame(() => pencil.current?.focus()); };
  const area = useRef<HTMLTextAreaElement>(null);
  const editing = draft !== null;
  useEffect(() => { const a = area.current; if (editing && a) { a.focus(); a.setSelectionRange(a.value.length, a.value.length); } }, [editing]);
  if (draft !== null) {
    const send = () => {
      if (!draft.trim() || busy) return;
      const r = onEdit?.(m.id, draft.trim());
      if (!r) { setDraft(null); return; }
      setBusy(true);
      void r.then((ok) => { setBusy(false); if (ok) setDraft(null); else requestAnimationFrame(() => area.current?.focus()); });
    };
    return (
      <div className="ck-user" data-id={m.id}>
        <div className="ck-editor">
          <textarea ref={area} value={draft} rows={Math.min(12, draft.split('\n').length + 1)} aria-label="Edit your message" readOnly={busy} onChange={(e) => setDraft(e.target.value)} onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); cancel(); } else if (e.key === 'Enter' && !e.shiftKey && !composing(e)) { e.preventDefault(); send(); } }} />
          <div><button type="button" className="ck-btn" onClick={cancel}>Cancel</button><button type="button" className="ck-btn ck-primary" onClick={send} disabled={!draft.trim() || busy}>Send</button></div>
        </div>
      </div>
    );
  }
  return (
    <div className="ck-user" data-id={m.id}>
      {m.attachments.length ? <div className="ck-files">{m.attachments.map((a) => <FileChip key={a.id} a={a} />)}</div> : null}
      {m.text ? <Bubble text={m.text} /> : null}
      <div className="ck-actions">
        <CopyButton text={m.text} label="Copy message" />
        {onEdit && !m.pending ? <button ref={pencil} type="button" className="ck-iconbtn" aria-label="Edit message" title="Edit" onClick={() => setDraft(m.text)}><Icon name="edit" /></button> : null}
      </div>
    </div>
  );
});

/** Enter that only confirms a word. Safari sends it after the word is done, with this code. */
export const composing = (e: React.KeyboardEvent) => e.nativeEvent.isComposing || e.keyCode === 229;

function Bubble({ text }: { text: string }) {
  const [all, setAll] = useState(false);
  const long = text.length > 1600 || text.split('\n').length > 22;
  return (
    <div className="ck-bubble">
      <div className={long && !all ? 'ck-cut' : undefined}>{text}</div>
      {long ? <button type="button" className="ck-link" onClick={() => setAll(!all)}>{all ? 'Show less' : 'Show all'}</button> : null}
    </div>
  );
}

export function FileChip({ a, onRemove, busy }: { a: Attachment; onRemove?: () => void; busy?: boolean }) {
  const image = a.type.startsWith('image/') && a.url;
  return (
    <span className={image ? 'ck-file ck-thumb' : 'ck-file'} data-busy={busy || undefined}>
      {image ? (onRemove ? <img src={a.url} alt={a.name} /> : <a href={a.url} target="_blank" rel="noopener noreferrer"><img src={a.url} alt={a.name} /></a>) : <><Icon name="file" /><span className="ck-filename">{a.name}</span></>}
      {onRemove ? <button type="button" aria-label={`Remove ${a.name}`} onClick={onRemove}><Icon name="close" size={12} /></button> : null}
    </span>
  );
}

type Chunk = { kind: 'rows'; id: string; parts: Part[] } | { kind: 'part'; part: Part };

/** Reasoning and tool rows in a row belong together. */
function chunks(parts: Part[]): Chunk[] {
  const out: Chunk[] = [];
  for (const p of parts) {
    if (p.type === 'text' && !p.text.trim()) continue;
    if (p.type === 'tool' || p.type === 'think') {
      const last = out.at(-1);
      if (last?.kind === 'rows') last.parts.push(p); else out.push({ kind: 'rows', id: p.id, parts: [p] });
    } else out.push({ kind: 'part', part: p });
  }
  return out;
}

const Reply = memo(function Reply({ m, last, onAnswer, onRetry, onSide, onSent, modelName, typed }: { m: AssistantMessage; last: boolean } & Pick<TranscriptProps, 'typed' | 'onAnswer' | 'onRetry' | 'onSide' | 'onSent' | 'modelName'>) {
  const ref = useRef<HTMLDivElement>(null);
  const list = useMemo(() => chunks(m.parts), [m.parts]);
  const live = m.status === 'running';
  const end = m.parts.at(-1);
  // Something is always seen to be happening.
  const quiet = live && (!end || (end.type === 'text' ? !end.text.trim() : end.type === 'think' ? end.done : end.type === 'tool' ? end.state !== 'running' : end.type === 'ask' ? end.answer !== undefined : true));
  const text = plain(m);
  // What follows a text waits until the text is all on screen, so the end of a reply does not land in one lump.
  const [drawn, setDrawn] = useState<Record<string, number>>(() => Object.fromEntries(m.parts.flatMap((p) => (p.type === 'text' ? [[p.id, !live || p !== end || p.text.length > 240 ? Infinity : 0]] : []))));
  const seen = useRef(new Map<string, (n: number) => void>());
  const shown = (id: string) => { let f = seen.current.get(id); if (!f) { f = (n) => setDrawn((d) => ((d[id] ?? 0) >= n ? d : { ...d, [id]: n })); seen.current.set(id, f); } return f; };
  const born = useRef(new Set(Object.keys(drawn))); // a text that came and went within one update is still typed out
  useEffect(() => { for (const p of m.parts) if (p.type === 'text') born.current.add(p.id); }, [m.parts]);
  const stop = list.findIndex((c) => c.kind === 'part' && c.part.type === 'text' && (drawn[c.part.id] ?? 0) < c.part.text.length);
  const typing = stop >= 0, now = typing ? list.slice(0, stop + 1) : list;
  const side = () => {
    const sel = getSelection();
    const quote = sel && !sel.isCollapsed && ref.current?.contains(sel.anchorNode) ? sel.toString().trim().slice(0, 600) : undefined;
    onSide?.(m.id, quote);
  };
  return (
    <div className="ck-reply" ref={ref} data-last={last || undefined}>
      {now.map((c, i) => {
        if (c.kind === 'rows') return <RowGroup key={`r${c.id}`} parts={c.parts} live={live && i === list.length - 1} />;
        const p = c.part;
        switch (p.type) {
          case 'text': return <Markdown key={`t${p.id}`} text={p.text} live={(live && p === end) || !born.current.has(p.id)} wait={WAIT} onShown={shown(p.id)} />;
          case 'show': return <Figure key={`f${p.id}`} spec={p.spec} {...(p.title ? { title: p.title } : {})} />;
          case 'ask': return <AskCard key={`a${p.id}`} part={p} typed={typed} onAnswer={onAnswer ? (v) => onAnswer(p.id, v) : undefined} />;
          default: return null;
        }
      })}
      {quiet && !typing ? <Waiting /> : null}
      {typing ? null : m.status === 'stopped' ? <p className="ck-ended">Stopped</p> : null}
      {m.status === 'error' && !typing ? (
        <div className="ck-error" role="alert"><p>{m.error?.message ?? 'The reply broke off.'}{m.error?.fix ? <> <Hint>{m.error.fix}</Hint></> : null}</p>{onRetry ? <button type="button" className="ck-btn" onClick={onRetry}>Try again</button> : null}</div>
      ) : null}
      {live || typing ? <div className="ck-actions" /> : (
        <div className="ck-actions">
          {text ? <CopyButton text={text} label="Copy reply" /> : null}
          {onRetry && m.status !== 'error' ? <button type="button" className="ck-iconbtn" aria-label="Try again" title="Try again" onClick={onRetry}><Icon name="retry" /></button> : null}
          {onSide ? <button type="button" className="ck-iconbtn" aria-label="Ask on the side" title="Ask on the side" onClick={side}><Icon name="side" /></button> : null}
          {onSent ? <button type="button" className="ck-iconbtn" aria-label="What the model was sent" title="What the model was sent" onClick={() => onSent(m.id)}><Icon name="eye" /></button> : null}
          <span className="ck-by">{modelName ? modelName(m.provider, m.model) : m.model}</span>
        </div>
      )}
    </div>
  );
});

/** From the third row on, older ones fold into one line. Rows never move in the tree and a group the person has opened stays open, so nothing vanishes while it is read. */
function RowGroup({ parts, live }: { parts: Part[]; live: boolean }) {
  const [open, setOpen] = useState(false);
  const toggle = useCallback((on: boolean) => { if (on) setOpen(true); }, []);
  const many = parts.length > 2, old = many ? parts.length - (live ? 1 : 0) : 0;
  const failed = parts.slice(0, old).filter((p) => p.type === 'tool' && p.state === 'failed').length;
  const last = parts.slice(0, old).findLast((p) => p.type === 'tool');
  return (
    <div className="ck-rowgroup">
      {many ? (
        <button type="button" className="ck-line" aria-expanded={open} onClick={() => setOpen(!open)}>
          <span className="ck-rowlabel">{old} steps{last?.type === 'tool' ? `, last: ${last.label}` : ''}</span>{failed ? <span className="ck-rowmeta" data-tone="failed">{failed} did not work</span> : null}
          <span className="ck-chev" data-open={open || undefined}><Icon name="right" size={13} /></span>
        </button>
      ) : null}
      {parts.map((p, i) => (
        <div key={`${p.type}${p.id}`} className={many && i < old ? 'ck-oldrow' : undefined} hidden={i < old && !open}>
          {p.type === 'tool' ? <ToolRow part={p} onToggle={toggle} /> : p.type === 'think' ? <ThinkRow part={p} onToggle={toggle} /> : null}
        </div>
      ))}
    </div>
  );
}
