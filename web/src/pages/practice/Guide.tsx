/* The method, beside a lesson's guided question. Worked: read it a step at a time. Faded: the last step, then every step, is theirs. */
import { useEffect, useRef, useState } from 'react';
import { api } from '../../api/client';
import type { Guide } from '../../api/types';
import { Button, Problem, useAct } from '../../ui';
import { Rich } from '../../ui/Rich';

const HEAD = { worked: 'Watch one', last: 'Now you finish it', all: 'Now you do every step' };
export function GuidePanel({ guide, set, pos, done, onReady }: { guide: Guide; set: string; pos: number; done: boolean; onReady: (ready: boolean) => void }) {
  const [g, setG] = useState(guide), [told, setTold] = useState(done ? 9 : 1), { run, busy, error } = useAct();
  const n = g.steps.length, asks = g.steps.findIndex((s) => s.options && s.given === undefined);
  const upTo = done ? n : g.how === 'worked' ? told : asks < 0 ? n : asks + 1, ready = done || (g.how === 'worked' ? told >= n : asks < 0);
  const tell = useRef(onReady); tell.current = onReady;
  useEffect(() => tell.current(ready), [ready]);
  const end = useRef<HTMLLIElement>(null), was = useRef(upTo);
  useEffect(() => { if (upTo > was.current) end.current?.scrollIntoView({ block: 'nearest' }); was.current = upTo; }, [upTo]);
  return (
    <section className="gd" aria-label="The method">
      <h2>{HEAD[g.how]}</h2>{g.how === 'worked' && <Rich text={g.idea} />}
      <ol>{g.steps.slice(0, upTo).map((s, k) => (
        <li key={k} ref={k === upTo - 1 ? end : undefined}><b>{s.name}</b>
          {s.options ? <><Rich text={s.ask ?? ''} /><div className="gd-opts">{s.options.map((o, i) => (
            <button key={i} type="button" disabled={busy || s.given !== undefined || done} data-st={s.given === undefined ? undefined : i === s.answer ? 'right' : i === s.given ? 'missed' : undefined}
              onClick={() => run(async () => setG(await api.step(set, { pos, step: k, given: i })))}><Rich text={o} inline /></button>))}</div>{s.say && <Rich text={s.say} />}</> : <Rich text={s.say ?? ''} />}
        </li>))}</ol>
      {error !== undefined && <Problem error={error} />}
      {g.how === 'worked' && !ready && <Button onClick={() => setTold(told + 1)}>Next step</Button>}
    </section>
  );
}
