/* The few controls every page shares. One primary button per view. */
import './ui.css';
import { useCallback, useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { Link } from 'wouter';
import { api, ApiError, startCommand } from '../api/client';
import { Icon } from '../shell/icons';

type Look = 'primary' | 'quiet' | 'ghost';
export function Button({ look = 'quiet', className = '', ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { look?: Look }) {
  return <button type="button" className={`btn ${look} ${className}`} {...p} />;
}
export function LinkButton({ to, look = 'quiet', children }: { to: string; look?: Look; children: ReactNode }) {
  return /^https?:/.test(to)
    ? <a className={`btn ${look}`} href={to} target="_blank" rel="noreferrer">{children}</a>
    : <Link className={`btn ${look}`} href={to}>{children}</Link>;
}

/** `above`: where this page sits, over its title. */
export function Page({ title, lede, above, children }: { title: string; lede?: ReactNode; above?: ReactNode; children?: ReactNode }) {
  useEffect(() => { document.title = title; }, [title]);
  return (
    <div className="page">
      <header className="page-head">{above}<h1>{title}</h1>{lede && <p>{lede}</p>}</header>
      {children}
    </div>
  );
}

/** One line of work: what it is, a few facts, one button. Put these in <ul className="rows">. */
export function Row({ title, meta, children }: { title: ReactNode; meta?: ReactNode; children?: ReactNode }) {
  return (
    <li><div className="row">
      <div className="row-main"><div className="row-title">{title}</div>{meta && <div className="row-meta num">{meta}</div>}</div>
      {children}
    </div></li>
  );
}

/** The part that was right, on grey. Give it words too: colour is never the only sign. */
export function Bar({ value, of, label }: { value: number; of: number; label: string }) {
  return <div className="bar" role="img" aria-label={label}><i style={{ width: `${of ? (100 * value) / of : 0}%` }} /></div>;
}

export function Segmented<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: { id: T; name: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => <button key={o.id} type="button" aria-pressed={o.id === value} onClick={() => onChange(o.id)}>{o.name}</button>)}
    </div>
  );
}

/** A way to what an error is about. It can be in another exam, so that is made the current one first. */
export function WayThere({ error }: { error: unknown }) {
  const e = error instanceof ApiError ? error : null, act = useAct();
  if (!e?.to) return null;
  return <Button disabled={act.busy} onClick={() => act.run(async () => { if (e.exam) await api.settings({ exam: e.exam }); location.assign(e.to!); })}>Go to it</Button>;
}
export function Problem({ error, retry }: { error: unknown; retry?: () => void }) {
  const e = error instanceof ApiError ? error : null, said = error instanceof Error && error.name === 'Said' ? error.message : null;      // Said: the browser version's own words
  return (
    <div className="note bad" role="alert">
      <strong>{e?.message ?? said ?? 'Something went wrong here.'}</strong> {e ? e.fix : said ? '' : 'Reload the page.'}
      {e?.code === 'offline' && <Copy text={startCommand()} />}
      {e?.to && <div><WayThere error={e} /></div>}
      {retry && <div><Button onClick={retry}>Try again</Button></div>}
    </div>
  );
}

/** Load on mount and when `key` changes. The old value stays up while a new one loads, so nothing jumps. */
export function useLoad<T>(load: () => Promise<T>, key: unknown = ''): { data: T | undefined; error: unknown; reload: () => void; set: (v: T) => void } {
  const [data, set] = useState<T>();
  const [error, setError] = useState<unknown>();
  const fn = useRef(load);
  fn.current = load;
  const turn = useRef(0);
  const reload = useCallback(() => {
    const mine = ++turn.current;
    fn.current().then((v) => { if (mine === turn.current) { set(v); setError(undefined); } }, (e) => { if (mine === turn.current) setError(e); });
  }, []);
  useEffect(() => { reload(); return () => { turn.current++; }; }, [key, reload]);
  return { data, error, reload, set };
}

/** Loading, failed or ready, in one place. */
export function Loaded<T>({ of, children }: { of: { data: T | undefined; error: unknown; reload: () => void }; children: (v: T) => ReactNode }) {
  if (of.data !== undefined) return <>{children(of.data)}</>;
  if (of.error) return <div className="page"><Problem error={of.error} retry={of.reload} /></div>;
  return <div className="wait" role="status">Loading</div>;
}

/** One slow tap: off while it runs, and its error is kept to show. `run` is safe to call twice. */
export function useAct(): { run: (work: () => Promise<unknown>) => Promise<void>; busy: boolean; error: unknown } {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const on = useRef(false);
  const run = useCallback(async (work: () => Promise<unknown>) => {
    if (on.current) return;
    on.current = true; setBusy(true); setError(undefined);
    try { await work(); } catch (e) { setError(e); } finally { on.current = false; setBusy(false); }
  }, []);
  return { run, busy, error };
}

/** A dialog in the middle; on a phone, from the bottom. Escape, the veil and Done close it, and focus goes back. */
export function Sheet({ title, onClose, wide, children }: { title: string; onClose: () => void; wide?: boolean; children: ReactNode }) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = box.current!;
    if (!d.open) { d.showModal(); d.querySelector<HTMLElement>('.sheet-in > :not(header) :is(textarea, input:not([type=checkbox], [type=radio], [type=file])), .sheet-in > textarea')?.focus(); }      // else it lands on Close and typing is lost
    return () => d.close();
  }, []);
  return (
    <dialog ref={box} className={`sheet${wide ? ' wide' : ''}`} aria-label={title}
      onCancel={(e) => { e.preventDefault(); onClose(); }} onClick={(e) => { if (e.target === box.current) onClose(); }}>
      <div className="sheet-in">
        <header><h2>{title}</h2><button type="button" className="sheet-x" aria-label="Close" onClick={onClose}><Icon name="close" /></button></header>
        {children}
      </div>
    </dialog>
  );
}

/** Words most people will not need, one tap away. */
export function Fold({ title, open, children }: { title: ReactNode; open?: boolean; children: ReactNode }) {
  return <details className="fold" open={open}><summary>{title}<Icon name="down" /></summary><div className="fold-in">{children}</div></details>;
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>;
}

/** A command to paste somewhere, with its button. */
export function Copy({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1600); }
    catch { getSelection()?.selectAllChildren(code.current!); }      // no clipboard here: select it, so Cmd C works
  };
  const code = useRef<HTMLElement>(null);
  return <div className="copy"><code ref={code} tabIndex={0} data-scroll>{text}</code><Button look="ghost" onClick={copy}>{done ? 'Copied' : 'Copy'}</Button></div>;
}
