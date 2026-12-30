/* Change exam from anywhere: theirs first, then the same picker as first run. A new one opens on what the test is. */
import { useEffect, useRef, useState } from 'react';
import { useLocation } from 'wouter';
import { api } from '../../api/client';
import { useApp } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Button, Problem, Sheet, useAct } from '../../ui';
import { shortDay } from '../../ui/format';
import { ExamPicker, titleOf, type View } from './ExamPicker';

export function SwitchExam({ onClose }: { onClose: () => void }) {
  const { state, setState } = useApp();
  const [, go] = useLocation();
  const [path, setPath] = useState<View[]>([{ k: 'tiles' }]);
  const { run, busy, error } = useAct();
  const view = path.at(-1)!, now = state.profile!.exam, mine = state.exams.filter((e) => e.begun || e.id === now).sort((a, b) => Number(b.id === now) - Number(a.id === now) || a.name.localeCompare(b.name));
  const { title, lede } = view.k === 'tiles' ? { title: mine.length > 1 ? 'Your exams' : 'Switch exam', lede: undefined } : titleOf(view, state.exams);
  const top = useRef<HTMLDivElement>(null), moved = useRef(false);
  useEffect(() => { if (moved.current) top.current?.focus(); moved.current = true; }, [path.length]);
  const pick = (id: string) => run(async () => {
    if (id !== now) { const known = mine.some((e) => e.id === id); setState(await api.settings({ exam: id })); go(known ? '/' : '/about'); }
    onClose();
  });
  return (
    <Sheet title={title} onClose={onClose}>
      <div ref={top} tabIndex={-1} role="group" aria-label={title} className="ex-top" />
      {path.length > 1 && <Button className="ex-back" look="ghost" onClick={() => setPath(path.slice(0, -1))}><Icon name="back" />Back</Button>}
      {lede && <p className="muted small">{lede}</p>}
      {error !== undefined && <Problem error={error} />}
      {path.length === 1 && mine.length > 1 && <><ul className="ex-list">{mine.map((e) => (
        <li key={e.id}><button type="button" className="ex-row" disabled={busy} aria-current={e.id === now || undefined} onClick={() => pick(e.id)}><span><strong>{e.name}</strong></span><em className="num">{e.id !== now ? '' : state.profile!.test_date ? `Now, ${shortDay(state.profile!.test_date)}` : 'Now'}</em>{e.id === now ? <Icon name="check" /> : <Icon name="back" />}</button></li>
      ))}</ul><h2 className="ex-other">Another exam</h2></>}
      <ExamPicker exams={state.exams} now={now} disabled={busy} view={view} setView={(v) => setPath([...path, v])} onPick={pick} onAdd={(name) => { go(`/exams/add${name ? `?name=${encodeURIComponent(name)}` : ''}`); onClose(); }} />
    </Sheet>
  );
}
