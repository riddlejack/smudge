import { useEffect, useRef, useState, type ReactNode } from 'react';

/** A button and what it opens. Arrow keys move, Escape closes and gives the focus back. */
export function Menu({ label, name, children, up, align = 'left', className }: { label: ReactNode; name: string; children: (close: () => void) => ReactNode; up?: boolean; align?: 'left' | 'right'; className?: string }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const close = () => { setOpen(false); box.current?.querySelector('button')?.focus(); };
  useEffect(() => {
    if (!open) return;
    const out = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener('pointerdown', out);
    const pop = box.current?.querySelector<HTMLElement>('.ck-pop');
    (pop?.querySelector<HTMLElement>('[aria-checked="true"]') ?? pop?.querySelector<HTMLElement>('button:not(:disabled)'))?.focus();
    return () => document.removeEventListener('pointerdown', out);
  }, [open]);
  const keys = (e: React.KeyboardEvent) => {
    if (!open) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); return; }
    if (e.key === 'Tab') { setOpen(false); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    const all = [...(box.current?.querySelectorAll<HTMLElement>('.ck-pop button:not(:disabled)') ?? [])];
    const i = all.indexOf(document.activeElement as HTMLElement);
    all[(i + (e.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length]?.focus();
  };
  return (
    <div className="ck-menu" ref={box} onKeyDown={keys}>
      <button type="button" className={className ?? 'ck-iconbtn'} aria-haspopup="menu" aria-expanded={open} aria-label={name} title={name} onClick={() => setOpen(!open)}>{label}</button>
      {open ? <div className="ck-pop" role="menu" aria-label={name} data-up={up || undefined} data-align={align}>{children(close)}</div> : null}
    </div>
  );
}
