import { memo, useEffect, useId, useState, type ReactNode } from 'react';
import type { AskValue } from '../types';
import { useRenderers, type AskPart, type ThinkPart, type ToolPart } from '../renderers';
import { Markdown, CodeBlock } from '../markdown/Markdown';
import { CopyButton } from './CopyButton';
import { Icon } from './Icon';

export const took = (ms: number) => (ms < 950 ? '' : ms < 59_500 ? `${Math.round(ms / 1000)} s` : `${Math.floor(ms / 60_000)} min ${Math.round((ms % 60_000) / 1000)} s`);

/** Seconds since this appeared, for work that is taking a while. */
export function useElapsed(on: boolean): number {
  const [s, setS] = useState(0);
  useEffect(() => {
    if (!on) return;
    const from = Date.now();
    const t = setInterval(() => setS(Math.floor((Date.now() - from) / 1000)), 1000);
    return () => clearInterval(t);
  }, [on]);
  return on ? s : 0;
}

/** One line that opens. Without a body it is just the line. */
export function Fold({ mark, label, meta, children, tone, live, onToggle }: { onToggle?: ((open: boolean) => void) | undefined; mark?: ReactNode; label: ReactNode; meta?: ReactNode; children?: (() => ReactNode) | undefined; tone?: 'failed' | undefined; live?: boolean | undefined }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const line = <>{mark}<span className={live ? 'ck-rowlabel ck-live' : 'ck-rowlabel'}>{label}</span>{meta ? <span className="ck-rowmeta">{meta}</span> : null}</>;
  return (
    <div className="ck-fold" data-tone={tone}>
      {children ? <button type="button" className="ck-line" aria-expanded={open} aria-controls={id} onClick={() => { setOpen(!open); onToggle?.(!open); }}>{line}<span className="ck-chev" data-open={open || undefined}><Icon name="right" size={13} /></span></button> : <div className="ck-line">{line}</div>}
      {children ? <div id={id} hidden={!open} className="ck-foldbody">{open ? children() : null}</div> : null}
    </div>
  );
}

export const ThinkRow = memo(function ThinkRow({ part, onToggle }: { part: ThinkPart; onToggle?: (open: boolean) => void }) {
  const s = useElapsed(!part.done);
  const time = part.ms !== undefined ? took(part.ms) : '';
  return (
    <Fold onToggle={onToggle} live={!part.done} label={part.done ? (time ? `Thought for ${time}` : 'Thought briefly') : 'Thinking'} meta={!part.done && s > 3 ? `${s} s` : null}>
      {part.text.trim() ? () => <div className="ck-thought"><Markdown text={part.text} live={!part.done} /></div> : undefined}
    </Fold>
  );
});

export const ToolRow = memo(function ToolRow({ part, onToggle }: { part: ToolPart; onToggle?: (open: boolean) => void }) {
  const { tool } = useRenderers();
  const s = useElapsed(part.state === 'running');
  const has = part.input !== undefined || part.output !== undefined;
  const state = part.state;
  return (
    <Fold onToggle={onToggle}
      live={state === 'running'} tone={state === 'failed' ? 'failed' : undefined}
      label={part.label}
      meta={state === 'failed' ? 'Did not work' : state === 'stopped' ? 'Stopped' : state === 'running' ? (s > 2 ? `${s} s` : null) : part.ms !== undefined && part.ms > 1500 ? took(part.ms) : null}
    >
      {has ? () => tool?.(part) ?? <ToolBody part={part} /> : undefined}
    </Fold>
  );
});

function ToolBody({ part }: { part: ToolPart }) {
  return (
    <div className="ck-io">
      <div className="ck-ioname">{part.name}</div>
      {part.input !== undefined && !isEmpty(part.input) ? <Value label="Input" value={part.input} /> : null}
      {part.output !== undefined ? <Value label="Output" value={part.output} /> : null}
    </div>
  );
}
const isEmpty = (v: unknown) => v === null || v === '' || (typeof v === 'object' && Object.keys(v as object).length === 0);

function Value({ label, value }: { label: string; value: unknown }) {
  const [all, setAll] = useState(false);
  const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2) ?? '';
  const long = text.length > 4000;
  const shown = long && !all ? text.slice(0, 4000) : text;
  // Short, flat input reads better as words than as JSON.
  const flat = value && typeof value === 'object' && !Array.isArray(value) && Object.values(value).every((v) => v === null || typeof v !== 'object') && text.length < 600 ? Object.entries(value) : null;
  return (
    <section>
      <header><span>{label}</span><CopyButton text={text} label={`Copy ${label.toLowerCase()}`} /></header>
      {flat ? <dl>{flat.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{String(v)}</dd></div>)}</dl> : typeof value === 'string' ? <pre tabIndex={0}>{shown || 'Nothing came back.'}</pre> : <CodeBlock lang="json" code={shown} live />}
      {long && !all ? <button type="button" className="ck-link" onClick={() => setAll(true)}>Show all of it</button> : null}
    </section>
  );
}

export function AskCard({ part, onAnswer, typed = false }: { part: AskPart; /** Typed answers come from a composer. */ typed?: boolean | undefined; onAnswer?: ((v: AskValue) => void) | undefined }) {
  const [picked, setPicked] = useState<string[]>([]);
  const [text, setText] = useState('');
  const [sent, setSent] = useState(false);
  useEffect(() => { // the answer did not land: let the person try again
    if (!sent || part.answer !== undefined) return;
    const t = setTimeout(() => setSent(false), 8000);
    return () => clearTimeout(t);
  }, [sent, part.answer]);
  const name = (v: string) => part.options.find((o) => o.id === v)?.label ?? v;

  if (part.answer !== undefined) return <div className="ck-asked"><span>{part.title}</span><b>{[part.answer].flat().map(name).join(', ')}</b></div>;
  if (part.closed || !onAnswer) return <div className="ck-asked"><span>{part.title}</span><b>{part.closed ? 'Not answered' : 'Waiting for an answer'}</b></div>;

  const give = (v: AskValue) => { setSent(true); onAnswer(v); };
  const rows = part.kind === 'question' && part.options.length > 0;
  return (
    <div className="ck-ask" role="group" aria-label={part.title}>
      <p className="ck-asktitle">{part.title}</p>
      {part.detail ? (part.kind === 'approve' && !part.detail.includes('\n\n') ? <pre className="ck-askdetail">{part.detail}</pre> : <div className="ck-asktext"><Markdown text={part.detail} /></div>) : null}
      {rows ? (
        <div className="ck-askrows">{part.options.map((o) => {
          const on = picked.includes(o.id);
          return <button key={o.id} type="button" disabled={sent} aria-pressed={part.multi ? on : undefined} data-on={on || undefined} onClick={() => (part.multi ? setPicked(on ? picked.filter((p) => p !== o.id) : [...picked, o.id]) : give(o.id))}><span>{o.label}{o.hint ? <small>{o.hint}</small> : null}</span><Icon name={part.multi ? 'check' : 'right'} size={14} /></button>;
        })}</div>
      ) : null}
      {part.kind === 'approve' ? <div className="ck-askbtns">{part.options.map((o, i) => <button key={o.id} type="button" disabled={sent} title={o.hint} className={i === 0 ? 'ck-btn ck-primary' : 'ck-btn'} onClick={() => give(o.id)}>{o.label}</button>)}</div> : null}
      {part.multi && rows ? <button type="button" className="ck-btn ck-primary" disabled={sent || !picked.length} onClick={() => give(picked)}>Send</button> : null}
      {part.free && !part.multi && !typed ? (
        <form className="ck-askfree" onSubmit={(e) => { e.preventDefault(); if (text.trim()) give(text.trim()); }}>
          <input value={text} disabled={sent} onChange={(e) => setText(e.target.value)} placeholder={rows ? 'Or type an answer' : 'Type an answer'} aria-label="Your answer" />
          {text.trim() ? <button type="submit" className="ck-btn ck-primary" disabled={sent}>Send</button> : null}
        </form>
      ) : null}
    </div>
  );
}
