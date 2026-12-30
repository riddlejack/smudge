import { useEffect, useState } from 'react';
import type { Sent } from '../types';
import { CopyButton } from './CopyButton';
import { Icon } from './Icon';
import { Sheet } from './Sheet';

const n = (v: number) => v.toLocaleString('en-US');

export function SentSheet({ load, onClose }: { load: () => Promise<Sent>; onClose: () => void }) {
  const [sent, setSent] = useState<Sent | null>(null);
  const [error, setError] = useState<string | null>(null);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { let on = true; load().then((s) => { if (on) setSent(s); }, (e) => { if (on) setError(e instanceof Error ? e.message : 'It could not be read.'); }); return () => { on = false; }; }, []);
  const total = sent?.prompt, listed = sent?.parts.reduce((t, p) => t + (p.tokens ?? 0), 0) ?? 0, rest = total !== undefined && listed > 0 && sent!.parts.every((p) => p.tokens !== undefined) ? total - listed : 0;
  const chev = <span className="ck-chev"><Icon name="right" size={13} /></span>;
  return (
    <Sheet title="What the model was sent" onClose={onClose} actions={sent ? <CopyButton text={sent.parts.map((p) => `## ${p.name}\n${p.text}`).join('\n\n')} label="Copy all of it" /> : null}>
      {error ? <p className="ck-error">{error}</p> : !sent ? <p className="ck-fignote">Reading</p> : (
        <div className="ck-sent">
          {total !== undefined ? <p className="ck-senttotal"><b>{n(total)}</b> tokens{sent.cached ? <span>{n(sent.cached)} of them reused from the last message</span> : null}</p> : null}
          {sent.parts.map((p, i) => (
            <details key={i} open={p.text.length < 900}>
              <summary>{chev}<span>{p.name}</span>{p.tokens !== undefined ? <span className="ck-rowmeta">{n(p.tokens)}</span> : null}</summary>
              <pre tabIndex={0}>{p.text}</pre>
            </details>
          ))}
          {rest > 0 ? <p className="ck-sentrest"><span>Not itemised</span><span className="ck-rowmeta">{n(rest)}</span></p> : null}
          {sent.command ? <details><summary>{chev}<span>Command</span></summary><pre tabIndex={0}>{sent.command}</pre></details> : null}
        </div>
      )}
    </Sheet>
  );
}
