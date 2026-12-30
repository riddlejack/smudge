import { Component, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { NewThread, Thread } from '../types';
import type { AskValue } from '../types';
import type { Chat } from '../core/store';
import { openAsk } from '../core/reducer';
import type { Renderers } from '../renderers';
import { mathModule } from '../markdown/Markdown';
import { Composer, type Slash } from './Composer';
import { Hint } from './Hint';
import { Icon } from './Icon';
import { SentSheet } from './SentSheet';
import { ThreadList, type Section } from './ThreadList';
import { Transcript } from './Transcript';

export interface Command { name: string; hint?: string; run: (chat: Chat, rest: string) => void }

export interface ChatDockProps {
  chat: Chat;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  mode?: 'dock' | 'page';
  screen?: string | (() => string);
  screenLabel?: string;
  renderers?: Renderers;
  header?: ReactNode;
  above?: ReactNode;
  empty?: { title?: string; prompts?: string[] } | ReactNode;
  /** Shown in place of the opening and the list of providers while none can be used. */
  setup?: ReactNode;
  commands?: Command[];
  sections?: (threads: Thread[]) => Section[];
  newThread?: Partial<NewThread>;
  storageKey?: string;
  /** Where half-written messages are kept, when one storageKey serves several sets of chats, such as projects. */
  draftsKey?: string;
  disabled?: string;
}

const MIN = 340, MAX = 760;
const read = (k: string) => { try { return localStorage.getItem(k); } catch { return null; } };
const write = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* private window */ } };

export function ChatDock(p: ChatDockProps) {
  const { chat, open, mode = 'dock', storageKey = 'chatkit' } = p;
  const [width, setWidth] = useState(() => Math.min(MAX, Math.max(MIN, Number(read(`${storageKey}.width`)) || 420)));
  const [listing, setListing] = useState(false);
  const [sent, setSent] = useState<string | null>(null);
  const [useScreen, setUseScreen] = useState(true);
  const root = useRef<HTMLElement>(null);
  const t = chat.thread;

  const about = JSON.stringify(p.newThread ?? null);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { chat.setDefaults(p.newThread ?? {}); }, [about, chat.setDefaults]);
  useEffect(() => { // formulas are common, so their code is fetched while nothing else is happening
    if (!open) return;
    const go = () => void mathModule.load().catch(() => {});
    const id = 'requestIdleCallback' in window ? requestIdleCallback(go, { timeout: 4000 }) : setTimeout(go, 1500);
    return () => { if ('cancelIdleCallback' in window) cancelIdleCallback(id as number); else clearTimeout(id); };
  }, [open]);
  useEffect(() => { setListing(false); }, [chat.active]);

  const grab = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const x = e.clientX, w = width, el = e.currentTarget;
    let now = w;
    el.setPointerCapture(e.pointerId);
    const move = (m: PointerEvent) => { now = Math.round(Math.min(MAX, Math.min(innerWidth - 320, Math.max(MIN, w + x - m.clientX)))); setWidth(now); };
    const up = () => { el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up); write(`${storageKey}.width`, String(now)); };
    el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
  };
  const nudge = (e: React.KeyboardEvent) => {
    const d = e.key === 'ArrowLeft' ? 24 : e.key === 'ArrowRight' ? -24 : 0;
    if (!d) return;
    e.preventDefault();
    const w = Math.min(MAX, Math.max(MIN, width + d));
    setWidth(w); write(`${storageKey}.width`, String(w));
  };

  const fresh = useCallback(() => { chat.open(null); setListing(false); }, [chat]);
  const commands = useMemo<Slash[]>(() => [
    { name: 'new', hint: 'Start a new chat', run: (rest) => { fresh(); if (rest) setTimeout(() => chat.send(rest)); } },
    ...(p.commands ?? []).map((c) => ({ name: c.name, ...(c.hint ? { hint: c.hint } : {}), run: (rest: string) => c.run(chat, rest) })),
  ], [p.commands, chat, fresh]);
  const modelName = useCallback((provider: string, model: string) => chat.providers.find((x) => x.id === provider)?.models.find((m) => m.id === model)?.name ?? model, [chat.providers]);

  // After a button that goes away, the next thing to do is type.
  const toField = useCallback(() => { if (!matchMedia('(pointer: coarse)').matches) requestAnimationFrame(() => root.current?.querySelector<HTMLElement>('.ck-field textarea')?.focus({ preventScroll: true })); }, []);
  const { answer, retry, stop, edit } = chat;
  const onAnswer = useCallback((id: string, v: AskValue) => { answer(id, v); toField(); }, [answer, toField]);
  const onRetry = useCallback(() => { retry(); toField(); }, [retry, toField]);
  const onStop = useCallback(() => { stop(); toField(); }, [stop, toField]);
  const onEdit = useCallback((id: string, text: string) => edit(id, text).then((ok) => { if (ok) toField(); return ok; }), [edit, toField]);

  if (!open) return null;

  const screen = useScreen && t?.can_change !== false ? (typeof p.screen === 'function' ? p.screen() : p.screen) : undefined;
  const label = useScreen && screen && screen !== chat.lastScreen ? p.screenLabel : undefined; // only when it will go along
  const ask = chat.running ? openAsk(chat.messages) : undefined;
  const provider = chat.providers.find((x) => x.id === chat.choice.provider);
  const none = chat.ready && chat.providers.length > 0 && !chat.providers.some((x) => x.installed && x.signed_in);
  const mine = t?.can_change !== false;
  const parent = t?.side_of ? chat.threads.find((x) => x.id === t.side_of!.thread) : undefined;
  const waiting = chat.threads.filter((x) => x.id !== chat.active && !x.archived && x.status === 'needs-you').length;
  const list = <ThreadList threads={chat.threads} active={chat.active} onOpen={(id) => { chat.open(id); setListing(false); }} onRename={chat.rename} onArchive={chat.archive} {...(p.sections ? { sections: p.sections } : {})} />;
  const blank = !chat.messages.length && !chat.running;

  return (
    <aside ref={root} className="ck ck-dock" data-mode={mode} style={mode === 'dock' ? { width } : undefined} aria-label="Chat"
      onKeyDown={(e) => { if (e.key === 'Escape' && listing) { e.stopPropagation(); setListing(false); } }}>
      {mode === 'dock' ? <div className="ck-grip" role="separator" aria-orientation="vertical" aria-label="Chat width" aria-valuenow={width} aria-valuemin={MIN} aria-valuemax={MAX} tabIndex={0} onPointerDown={grab} onKeyDown={nudge} onDoubleClick={() => { setWidth(420); write(`${storageKey}.width`, '420'); }} /> : <div className="ck-side"><div className="ck-sidehead"><button type="button" className="ck-btn" onClick={fresh}><Icon name="plus" />New chat</button></div>{list}</div>}
      <div className="ck-main">
        <header className="ck-head">
          <button type="button" className="ck-titlebtn" aria-expanded={listing} title="All chats" onClick={() => setListing(!listing)}>
            <Icon name={listing ? 'back' : 'list'} />
            <span className="ck-title">{listing ? 'Chats' : (t?.title || 'New chat')}</span>
            {waiting && !listing ? <b className="ck-badge" aria-label={`${waiting} need you`}>{waiting}</b> : null}
          </button>
          {t?.source?.url && !listing ? <a className="ck-iconbtn" href={t.source.url} target="_blank" rel="noopener noreferrer" aria-label={`Open in ${t.source.name}`} title={`Open in ${t.source.name}`}><Icon name="out" /></a> : null}
          {p.header}
          <button type="button" className="ck-iconbtn" aria-label="New chat" title="New chat" disabled={chat.active === null && blank && !listing} onClick={fresh}><Icon name="plus" /></button>
          {mode === 'dock' ? <button type="button" className="ck-iconbtn" aria-label="Close chat" title="Close" onClick={() => p.onOpenChange(false)}><Icon name="close" /></button> : null}
        </header>
        {listing ? <div className="ck-listpane">{list}</div> : (
          <>
            {parent ? <button type="button" className="ck-parent" onClick={() => chat.open(parent.id)}><Icon name="back" size={14} /><span>Side chat from <b>{parent.title}</b></span></button> : null}
            {p.above}
            {chat.connection === 'offline' && chat.active ? <p className="ck-banner" role="status">Lost the connection. Trying again.</p> : null}
            {blank ? (
              <div className="ck-empty">{chat.loading ? null : chat.failed ? <div className="ck-setup"><button type="button" className="ck-btn" onClick={() => chat.open(chat.active)}>Try again</button></div> : t?.side_of?.quote ? <blockquote>{t.side_of.quote}</blockquote> : none && p.setup ? p.setup : <Empty value={p.empty} onPick={(text) => chat.send(text, [], screen ? { screen } : {})} off={!!p.disabled || none} />}</div>
            ) : (
              <Whole key={`w${chat.view}`} again={chat.messages}><Transcript key={`t${chat.view}`} messages={chat.messages} running={chat.running} renderers={p.renderers} typed onAnswer={onAnswer} onRetry={mine ? onRetry : undefined} onEdit={mine ? onEdit : undefined} onSide={chat.active ? chat.side : undefined} onSent={mine && chat.sent ? setSent : undefined} modelName={modelName}
                top={t?.side_of?.quote ? <blockquote className="ck-quote">{t.side_of.quote}</blockquote> : null} /></Whole>
            )}
            {chat.error ? <p className="ck-banner" role="alert" data-tone="bad"><span>{chat.error}</span><button type="button" className="ck-iconbtn" aria-label="Dismiss" onClick={chat.clearError}><Icon name="close" size={14} /></button></p> : null}
            {t?.can_reply === false ? <p className="ck-note ck-readonly">You can read this chat here.{t.source?.url ? <> <a href={t.source.url} target="_blank" rel="noopener noreferrer">Reply in {t.source.name}</a></> : null}</p> : none ? (p.setup ? null : <Setup chat={chat} />) : (
              <Composer key={`c${chat.view}`} draftKey={chat.active ?? 'new'} keepIn={`${p.draftsKey ?? storageKey}.drafts`} autoFocus onSend={(text, files) => chat.send(text, files, screen ? { screen } : {})} onStop={onStop} answering={!!ask && ask.kind === 'question' && ask.free} running={chat.running} queue={chat.queue} onUnqueue={chat.unqueue} onFlush={chat.flush} upload={chat.upload}
                providers={chat.providers} provider={chat.choice.provider} model={chat.choice.model} effort={chat.choice.effort} onModel={mine ? chat.setModel : undefined}
                skills={chat.skills} skillsOn={chat.skillsOn} onSkills={mine && chat.skills.length ? chat.setSkills : undefined} commands={mine ? commands : []}
                placeholder={ask ? (ask.kind === 'approve' ? 'Allow or refuse first' : ask.free ? 'Type your own answer' : 'Pick an answer first') : t?.source ? `Reply to ${t.title}` : blank ? 'Ask anything' : 'Reply'} disabled={p.disabled}
                context={label ? <span className="ck-chip" title="Sent with your message when it changes">{label}<button type="button" aria-label="Do not send what is on screen" onClick={() => setUseScreen(false)}><Icon name="close" size={11} /></button></span> : null}
                note={mine && blank ? provider?.note : undefined} />
            )}
          </>
        )}
      </div>
      {sent !== null && chat.sent ? <SentSheet load={() => chat.sent!(sent)} onClose={() => setSent(null)} /> : null}
    </aside>
  );
}

/** The host's page stays up whatever a chat holds. */
class Whole extends Component<{ again: unknown; children: ReactNode }, { again: unknown; bad: boolean }> {
  override state = { again: this.props.again, bad: false };
  static getDerivedStateFromError() { return { bad: true }; }
  static getDerivedStateFromProps(p: { again: unknown }, s: { again: unknown }) { return p.again === s.again ? null : { again: p.again, bad: false }; }
  override render() { return this.state.bad ? <div className="ck-empty"><p className="ck-error" role="alert">This chat could not be shown. The rest of the page still works.</p></div> : this.props.children; }
}

function Empty({ value, onPick, off }: { value: ChatDockProps['empty']; onPick: (t: string) => void; off: boolean }) {
  const own = value && typeof value === 'object' && ('title' in value || 'prompts' in value) && !('$$typeof' in value);
  if (value && !own) return <>{value as ReactNode}</>;
  const { title = 'What do you want to know?', prompts = [] } = (value ?? {}) as { title?: string; prompts?: string[] };
  return <><p className="ck-hello">{title}</p>{prompts.length ? <ul>{prompts.map((x) => <li key={x}><button type="button" disabled={off} onClick={() => onPick(x)}>{x}<Icon name="right" size={14} /></button></li>)}</ul> : null}</>;
}

function Setup({ chat }: { chat: Chat }) {
  return (
    <div className="ck-setup">
      <p><b>Chat needs one of these</b></p>
      <dl>{chat.providers.map((x) => <div key={x.id}><dt>{x.name}</dt><dd><Hint>{x.fix ?? (x.installed ? 'Not signed in.' : 'Not installed.')}</Hint></dd></div>)}</dl>
    </div>
  );
}
