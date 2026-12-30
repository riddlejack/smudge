/* Past chats from an export. Nothing is kept until they tick it. */
import { useRef, useState } from 'react';
import { api, finish } from '../../api/client';
import type { ChatExport } from '../../api/types';
import { Button, Problem, Sheet, useAct } from '../../ui';
import { count, shortDay } from '../../ui/format';

const EXPORTS = [
  { name: 'Claude', url: 'https://support.claude.com/en/articles/9450526', path: 'Settings, Privacy, Export data' },
  { name: 'ChatGPT', url: 'https://help.openai.com/en/articles/7260999', path: 'Settings, Data controls, Export' },
];

export function ChatsSheet({ onClose }: { onClose: () => void }) {
  const file = useRef<HTMLInputElement>(null);
  const [x, setX] = useState<ChatExport>();
  const [on, setOn] = useState<Set<string>>(new Set());
  const [note, setNote] = useState('');
  const [kept, setKept] = useState<{ threads: number; notes: number }>();
  const { run, busy, error } = useAct();
  const read = (f: File | undefined) => {
    if (!f) return;
    void run(async () => {
      const r = await finish<ChatExport>((await api.importChats(f)).job, (j) => setNote(j.note ?? 'Reading it'));
      setX(r); setOn(new Set(r.chats.filter((c) => c.study && !c.have).map((c) => c.id)));
    });
  };
  const flip = (id: string) => setOn((s) => { const n = new Set(s); if (!n.delete(id)) n.add(id); return n; });

  if (kept) return <Sheet title={`${count(kept.threads, 'chat')} added`} onClose={onClose}><p className="muted">They are in the tutor's list, and it can search them.</p><div className="actions" style={{ marginTop: 20 }}><Button look="primary" onClick={onClose}>Done</Button></div></Sheet>;
  if (!x) {
    return (
      <Sheet title="Bring in past chats" onClose={onClose}>
        <ol className="steps">
          <li><p>Ask for an export. The link comes by email, and lasts a day.</p><ul className="plain">{EXPORTS.map((e) => <li key={e.name}><a href={e.url} target="_blank" rel="noreferrer">{e.name}</a> <span className="muted">{e.path}</span></li>)}</ul></li>
          <li><p>Pick that file. Next you choose which chats to keep.</p><Button look="primary" disabled={busy} onClick={() => file.current!.click()}>{busy ? note || 'Reading it' : 'Pick the file'}</Button></li>
        </ol>
        <input ref={file} type="file" hidden accept=".zip,.json,.dms" onChange={(e) => { read(e.target.files?.[0]); e.target.value = ''; }} />
        {error !== undefined && <Problem error={error} />}
      </Sheet>
    );
  }
  return (
    <Sheet title={`${count(x.chats.length, 'chat')} from ${x.source}`} onClose={onClose} wide>
      <p className="muted small">The ones that look like studying are ticked.</p>
      <ul className="chats">{x.chats.map((c) => (
        <li key={c.id}><label className="tick"><input type="checkbox" checked={on.has(c.id)} onChange={() => flip(c.id)} /><span><strong>{c.title}</strong><small className="num">{[c.at && shortDay(c.at), count(c.messages, 'message'), c.have && 'already here'].filter(Boolean).join(', ')}</small></span></label></li>
      ))}</ul>
      {error !== undefined && <Problem error={error} />}
      <div className="actions sheet-foot"><Button look="primary" disabled={busy || !on.size} onClick={() => run(async () => setKept(await finish((await api.keepChats(x.id, [...on])).job)))}>Keep {count(on.size, 'chat')}</Button>
        <Button look="ghost" onClick={() => setOn(on.size ? new Set() : new Set(x.chats.map((c) => c.id)))}>{on.size ? 'Untick all' : 'Tick all'}</Button></div>
    </Sheet>
  );
}
