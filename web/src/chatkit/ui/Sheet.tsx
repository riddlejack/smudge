import { useEffect, useId, useRef, type ReactNode } from 'react';
import { Icon } from './Icon';

/** The browser's own dialog: focus stays inside, Escape closes, focus goes back where it was. */
export function Sheet({ title, onClose, children, wide, actions }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean; actions?: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    const back = document.activeElement as HTMLElement | null;
    if (!d.open) d.showModal();
    return () => { d.close(); back?.focus?.({ preventScroll: true }); };
  }, []);
  return (
    <dialog ref={ref} className={wide ? 'ck ck-sheet ck-sheetwide' : 'ck ck-sheet'} aria-labelledby={id} onCancel={(e) => { e.preventDefault(); onClose(); }} onClick={(e) => { if (e.target === ref.current) onClose(); }}>
      <div className="ck-sheetin">
        <header><h2 id={id}>{title}</h2>{actions}<button type="button" className="ck-iconbtn" aria-label="Close" title="Close" onClick={onClose}><Icon name="close" /></button></header>
        <div className="ck-sheetbody">{children}</div>
      </div>
    </dialog>
  );
}
