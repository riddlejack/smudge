/* A quick round: twelve short ones, mixed. Name the kind, see at once whether that was it, and go on. */
import './practice.css';
import { useEffect, useRef, useState } from 'react';
import { useLocation } from 'wouter';
import { api, once } from '../../api/client';
import type { SpotBest, SpotChecked, SpotRound } from '../../api/types';
import { useScreen } from '../../shell/app-state';
import { Button, LinkButton, Loaded, Problem, useLoad } from '../../ui';
import { shortDay } from '../../ui/format';
import { Rich } from '../../ui/Rich';
import { pageOf } from './parts';

export function Spot({ scope }: { scope: string }) {
  const data = useLoad(() => api.spotRound(scope), scope);
  return <Loaded of={data}>{(d) => <Round key={d.round} d={d} again={data.reload} />}</Loaded>;
}
type Done = { id: string; given: string; ms: number; got: SpotChecked };
const each = (b: SpotBest) => `${b.right} of ${b.of}, ${(b.ms / 1000).toFixed(1)}s each`;

function Round({ d, again }: { d: SpotRound; again: () => void }) {
  const [done, setDone] = useState<Done[]>([]), [now, setNow] = useState<Done | null>(null), [error, setError] = useState<unknown>();
  const t0 = useRef(Date.now()), busy = useRef(false), req = useRef(once()), [, go] = useLocation();
  const item = d.items[now ? done.length - 1 : done.length], name = (id: string) => d.options.find((o) => o.id === id)?.name ?? id;
  useScreen({ line: `A quick round on ${d.name}. The tutor waits until it is over.`, label: 'Quick round', bare: true, chat_off: 'Off during a quick round' });
  useEffect(() => { document.title = `Quick round, ${d.name}`; }, [d.name]);
  const next = () => { setNow(null); t0.current = Date.now(); };
  const pick = async (given: string) => {
    if (busy.current || now || !item) return;
    busy.current = true; setError(undefined);
    const ms = Date.now() - t0.current;
    try {
      const got = await api.checkSpot(item.id, { given, ms, round: d.round, request: req.current });
      req.current = once();
      const x = { id: item.id, given, ms, got };
      setDone((v) => [...v, x]); setNow(x);
    } catch (e) { setError(e); } finally { busy.current = false; }
  };
  const nextRef = useRef(next); nextRef.current = next;
  useEffect(() => { if (!now?.got.correct) return; const t = setTimeout(() => nextRef.current(), 1500); return () => clearTimeout(t); }, [now]);      // right: straight on. Missed: it waits
  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  keys.current = (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.repeat || (e.target as HTMLElement).closest('input, textarea, aside, dialog, .dr-top')) return;
    if (now && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); next(); return; }
    const o = d.options[Number(e.key) - 1];
    if (o && !now) void pick(o.id);
  };
  useEffect(() => { const f = (e: KeyboardEvent) => keys.current(e); addEventListener('keydown', f); return () => removeEventListener('keydown', f); }, []);

  if (!item) {
    const right = done.filter((x) => x.got.correct).length, ms = done.reduce((a, x) => a + x.ms, 0) / done.length, best = done[done.length - 1]?.got.best;
    const beat = !!d.best && !!best && best.at !== d.best.at, missed = done.filter((x) => !x.got.correct);
    return (
      <div className="page gate"><header className="page-head"><h1>{right} of {done.length}</h1><p className="num">{(ms / 1000).toFixed(1)}s each.{beat ? ' Your best round here.' : d.best ? ` Your best is ${each(d.best)}.` : ' Your first round here, so it is the one to beat.'}</p></header>
        {missed.length > 0 && <section><h2>Look at these again</h2><ul className="rows">{missed.map((x) => <li key={x.id} className="tk-trap"><Rich text={d.items.find((i) => i.id === x.id)!.text} /><div><b>{name(x.got.answer)}</b><Rich text={x.got.why} /><p className="muted small">You said: {name(x.given)}</p></div></li>)}</ul></section>}
        <div className="actions"><Button look="primary" onClick={again}>Another round</Button><LinkButton to={pageOf(d.scope)}>Back to {d.name}</LinkButton></div>
      </div>
    );
  }
  return (
    <div className="dr">
      <header className="dr-top"><Button look="ghost" onClick={() => go(pageOf(d.scope))}>Stop</Button><div className="dr-dots" role="img" aria-label={`${done.length} of ${d.items.length} done`}>{d.items.map((i, k) => <i key={i.id} data-ok={done[k]?.got.correct} />)}</div><span className="muted small num">{d.best ? `Best ${d.best.right} of ${d.best.of}` : `${d.items.length} short ones`}</span></header>
      <div className="fc" key={item.id}>
        <p className="muted small">{item.met ? `Seen ${shortDay(item.met)}` : d.name}</p>
        <div className="fc-front sp-text"><Rich text={item.text} /></div>
        <p className="sp-ask">{d.ask}</p>
        <div className="sp-opts">{d.options.map((o, i) => <button key={o.id} type="button" disabled={!!now} data-st={now ? (o.id === now.got.answer ? 'right' : o.id === now.given ? 'missed' : undefined) : undefined} onClick={() => pick(o.id)}><kbd>{i + 1}</kbd>{o.name}</button>)}</div>
        <div className="sp-why" role="status">{now && <><b>{now.got.correct ? 'Right.' : `Answer: ${name(now.got.answer)}.`}</b> <Rich text={now.got.why} inline /></>}</div>
      </div>
      <footer className="dr-foot">{error !== undefined && <Problem error={error} />}{now && !now.got.correct && <Button look="primary" onClick={next}>Next</Button>}</footer>
    </div>
  );
}
