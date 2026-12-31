import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { Mine, MyChange } from '../api/types';
import { page } from '../here';
import { broken, plain } from '../mine';
import { Button, useAct } from '../ui';

export const doTo = (c: MyChange, what: 'try' | 'keep' | 'undo') => api.mineDo(c.id, what).then(() => location.reload());

/** The page's parts by tag, id and class, with the first words of each. Repeats are left out. */
function outline(): string {
  const out: string[] = [];
  const go = (e: Element, d: number) => {
    if (d > 6 || out.length > 90 || e instanceof SVGElement) return;
    const name = e.tagName.toLowerCase() + (e.id && `#${e.id}`) + [...e.classList].slice(0, 3).map((c) => `.${c}`).join('');
    const words = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent!.trim()).join(' ').slice(0, 40);
    out.push(`${' '.repeat(d)}${name}${words && ` "${words}"`}`);
    let last = '';
    for (const k of e.children) { const s = k.tagName + k.className; if (s !== last) go(k, d + 1); last = s; }
  };
  const main = document.getElementById('main'); if (main) go(main, 0);
  return out.join('\n');
}
let told = '';

/** A change the tutor made for them: try it, then keep it or undo it. Each step reloads, so the page wears exactly what is kept. */
export function MineBar() {
  const [m, set] = useState<Mine | null>(null), [, again] = useState(0);
  const { run, busy } = useAct();
  useEffect(() => {
    if (page) return;
    const look = () => {
      if (document.hidden) return;
      api.mine().then(set, () => undefined);
      const o = outline(), k = location.pathname + o;
      if (k !== told && !location.pathname.startsWith('/set/')) { told = k; api.minePage(location.pathname, o).catch(() => undefined); }
    };
    const oops = () => again((n) => n + 1);
    const soon = setTimeout(look, 1200), t = setInterval(look, 6000); addEventListener('mine-broken', oops);
    return () => { clearTimeout(soon); clearInterval(t); removeEventListener('mine-broken', oops); };
  }, []);
  if (plain) return <div className="mine-bar" role="status"><span>Your changes are off on this visit.</span><a className="btn" href="/settings?plain">See them</a></div>;
  const bad = m?.changes.find((c) => broken.has(c.id) && c.state !== 'undone');
  const c = bad ?? m?.trying ?? m?.draft; if (!c) return null;
  const draft = c.state === 'draft';
  return (
    <div className="mine-bar" role="status">
      <span>{bad && <b>This change has a fault. </b>}{c.say}</span>
      {!bad && <Button look="primary" disabled={busy} onClick={() => run(() => doTo(c, draft ? 'try' : 'keep'))}>{draft ? 'Try it' : 'Keep'}</Button>}
      <Button disabled={busy} onClick={() => run(() => doTo(c, 'undo'))}>{draft ? 'No thanks' : 'Undo'}</Button>
    </div>
  );
}
