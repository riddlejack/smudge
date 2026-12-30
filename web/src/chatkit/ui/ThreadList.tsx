import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { Thread } from '../types';
import { Icon } from './Icon';
import { Menu } from './Menu';
import { composing } from './Transcript';

export interface Section { title: string; threads: Thread[]; tone?: 'alert' }

export interface ThreadListProps {
  threads: Thread[];
  active: string | null;
  onOpen: (id: string) => void;
  onRename?: ((id: string, title: string) => void) | undefined;
  onArchive?: ((id: string) => void) | undefined;
  sections?: ((threads: Thread[]) => Section[]) | undefined;
  empty?: ReactNode;
}

const DAY = 86_400_000;

function byDay(threads: Thread[]): Section[] {
  const now = new Date(), today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const out: Section[] = [{ title: 'Needs you', threads: [], tone: 'alert' }, { title: 'Today', threads: [] }, { title: 'This week', threads: [] }, { title: 'Earlier', threads: [] }];
  for (const t of threads) out[t.status === 'needs-you' ? 0 : Date.parse(t.updated) >= today ? 1 : Date.parse(t.updated) >= today - 6 * DAY ? 2 : 3]!.threads.push(t);
  return out;
}

export function ago(iso: string, now = Date.now()): string {
  const t = Date.parse(iso), d = now - t;
  if (!Number.isFinite(t)) return '';
  if (d < 60_000) return 'now';
  if (d < 3_600_000) return `${Math.floor(d / 60_000)} min`;
  if (d < DAY) return `${Math.floor(d / 3_600_000)} h`;
  if (d < 6 * DAY) return new Date(t).toLocaleDateString('en-US', { weekday: 'short' });
  return new Date(t).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

export function ThreadList({ threads, active, onOpen, onRename, onArchive, sections = byDay, empty }: ThreadListProps) {
  const [find, setFind] = useState('');
  const [, tick] = useState(0);
  useEffect(() => { const t = setInterval(() => tick((n) => n + 1), 60_000); return () => clearInterval(t); }, []);
  const groups = useMemo(() => {
    const q = find.trim().toLowerCase();
    const live = threads.filter((t) => !t.archived && (!q || `${t.title} ${t.preview ?? ''}`.toLowerCase().includes(q))).sort((a, b) => b.updated.localeCompare(a.updated));
    return sections(live).filter((s) => s.threads.length);
  }, [threads, find, sections]);
  const many = threads.filter((t) => !t.archived).length > 10;
  return (
    <nav className="ck-list" aria-label="Chats">
      {many ? <input className="ck-find" type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find a chat" aria-label="Find a chat" /> : null}
      {groups.length ? groups.map((s) => (
        <section key={s.title}>
          <h3 data-tone={s.tone}>{s.title}{s.tone === 'alert' ? <b>{s.threads.length}</b> : null}</h3>
          <ul>{s.threads.map((t) => <Row key={t.id} t={t} on={t.id === active} onOpen={onOpen} onRename={onRename} onArchive={onArchive} />)}</ul>
        </section>
      )) : <div className="ck-none">{find ? 'No chat matches.' : (empty ?? 'No chats yet.')}</div>}
    </nav>
  );
}

function Row({ t, on, onOpen, onRename, onArchive }: { t: Thread; on: boolean } & Pick<ThreadListProps, 'onOpen' | 'onRename' | 'onArchive'>) {
  const [name, setName] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const editing = name !== null;
  const row = useRef<HTMLButtonElement>(null), was = useRef(false);
  useEffect(() => { if (editing) input.current?.select(); else if (was.current && (document.activeElement === document.body || !document.activeElement)) row.current?.focus(); was.current = editing; }, [editing]);
  const says = t.status === 'needs-you' ? 'Needs you' : t.status === 'running' ? 'Working' : t.status === 'error' ? 'Stopped with an error' : t.unread ? 'New reply' : '';
  if (name !== null) {
    const save = () => { if (name.trim() && name.trim() !== t.title) onRename?.(t.id, name.trim()); setName(null); };
    return <li><input ref={input} className="ck-find" value={name} aria-label="Chat name" onChange={(e) => setName(e.target.value)} onBlur={save} onKeyDown={(e) => { if (composing(e)) return; if (e.key === 'Enter') save(); if (e.key === 'Escape') { e.stopPropagation(); setName(null); } }} /></li>;
  }
  return (
    <li className="ck-threadrow" data-on={on || undefined}>
      <button ref={row} type="button" className="ck-threadbtn" aria-current={on || undefined} onClick={() => onOpen(t.id)}>
        <span className="ck-dot" data-state={t.status === 'idle' ? (t.unread ? 'unread' : undefined) : t.status} title={says || undefined} />
        <span className="ck-threadtitle" data-unread={t.unread || undefined}>{t.title || 'New chat'}</span>
        <span className="ck-threadtime">{ago(t.updated)}</span>
        {t.preview || t.source ? <span className="ck-threadsub">{[t.source?.name, t.preview].filter(Boolean).join(' · ')}</span> : null}
        {says ? <span className="ck-sr">{says}</span> : null}
      </button>
      {(onRename || onArchive) && t.can_change !== false ? (
        <Menu label={<Icon name="more" />} name={`Options for ${t.title}`} align="right">{(close) => (
          <>
            {onRename ? <button type="button" role="menuitem" onClick={() => { close(); setName(t.title); }}><Icon name="edit" />Rename</button> : null}
            {onArchive ? <button type="button" role="menuitem" onClick={() => { close(); onArchive(t.id); }}><Icon name="archive" />Archive</button> : null}
          </>
        )}</Menu>
      ) : null}
    </li>
  );
}
