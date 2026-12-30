import { useEffect, useRef, useState } from 'react';
import { Icon } from './Icon';

export function CopyButton({ text, label = 'Copy' }: { text: string | (() => string); label?: string }) {
  const [state, setState] = useState<'idle' | 'done' | 'failed'>('idle');
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  const copy = async () => {
    const value = typeof text === 'function' ? text() : text;
    const ok = await writeText(value);
    setState(ok ? 'done' : 'failed');
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setState('idle'), 1600);
  };
  const say = state === 'done' ? 'Copied' : state === 'failed' ? 'Could not copy' : label;
  return (
    <button type="button" className="ck-iconbtn" onClick={copy} aria-label={say} title={say}>
      <Icon name={state === 'done' ? 'check' : state === 'failed' ? 'warn' : 'copy'} />
    </button>
  );
}

/** navigator.clipboard is missing on plain http, such as a phone on the home network. */
export async function writeText(value: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(value); return true; } catch { /* the old way */ }
  const t = document.createElement('textarea');
  t.value = value;
  t.style.cssText = 'position:fixed;opacity:0';
  document.body.append(t);
  t.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  t.remove();
  return ok;
}
