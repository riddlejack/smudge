/* A question the tutor dealt, answered inside the chat. It is the same question, checked by the same server, and the answer counts. */
import { useRef, useState } from 'react';
import { useLocation } from 'wouter';
import { api, once } from '../api/client';
import type { Checked, Given, Question, QuestionPage } from '../api/types';
import { Markdown } from '../chatkit';
import { useAsk } from '../shell/app-state';
import { Icon } from '../shell/icons';
import { FigureView } from '../ui/Rich';
import { Button, Problem, useAct, useLoad } from '../ui';

export function ChatQuestion({ id }: { id: string }) {
  const page = useLoad(() => api.question(id), id);
  if (page.data) return <Card q={page.data.question} was={page.data} />;
  return page.error ? <Problem error={page.error} retry={page.reload} /> : <div className="cq cq-wait" role="status">Opening the question</div>;
}

type Done = Pick<Checked, 'correct' | 'reveal'>;
function Card({ q, was }: { q: Question; was: QuestionPage }) {
  const [, go] = useLocation();
  const ask = useAsk();
  // Read again later, an answered card shows its answer. While a redo is due the server hides it, and the card can be taken again.
  const old = was.reveal ? [...was.history].sort((a, b) => b.at.localeCompare(a.at))[0] : undefined;
  const [given, setGiven] = useState<Given>(old?.given ?? (q.response.kind === 'many' ? [] : ''));
  const [done, setDone] = useState<Done | undefined>(old && { correct: old.correct, reveal: was.reveal });
  const { run, busy, error } = useAct();
  const ids = useRef({ set: once(), answer: once() });
  const from = useRef(Date.now());
  const kind = q.response.kind;
  const here = !q.passage && (kind === 'one' || kind === 'many' || kind === 'number');      // the rest need the full page
  const deal = () => api.startSet({ intent: 'pick', ids: [q.id], request: ids.current.set });
  const check = () => run(async () => {
    const s = await deal();
    setDone(await api.answer(s.id, { pos: 0, given, seconds: Math.min(1800, Math.round((Date.now() - from.current) / 1000)), request: ids.current.answer }));
  });
  const has = (c: string) => (Array.isArray(given) ? given.includes(c) : given === c);
  const tap = (c: string) => setGiven(Array.isArray(given) ? (given.includes(c) ? given.filter((x) => x !== c) : [...given, c]) : c);
  const key = done?.reveal?.key;
  const right = (c: string) => (Array.isArray(key) ? key.includes(c) : key === c);
  const say = done?.reveal?.explanation;

  return (
    <div className="cq">
      <p className="cq-top">{q.topic_name}</p>
      <div className="cq-stem"><Markdown text={q.stem} /></div>
      {q.figure && <FigureView spec={q.figure} />}
      {!here ? <Button look="primary" disabled={busy} onClick={() => run(async () => { const s = await deal(); go(`/set/${s.id}`); })}>Open it</Button> : (
        <>
          {kind === 'number' ? (
            <input className="input num" aria-label="Your answer" value={String(given)} disabled={!!done} onChange={(e) => setGiven(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && given) void check(); }} />
          ) : (
            <div className="cq-choices" role={kind === 'one' ? 'radiogroup' : 'group'} aria-label="Choices">
              {q.choices.map((c) => (
                <button key={c.id} type="button" role={kind === 'one' ? 'radio' : 'checkbox'} aria-checked={has(c.id)} disabled={!!done} onClick={() => tap(c.id)}
                  data-mark={done ? (right(c.id) ? 'right' : has(c.id) ? 'missed' : undefined) : undefined}>
                  <b className={kind === 'many' ? 'square' : undefined}>{c.id}</b><Markdown text={c.text} />{done && right(c.id) && <><Icon name="check" /><span className="sr">right answer</span></>}
                </button>
              ))}
            </div>
          )}
          {!done && <Button look="primary" disabled={busy || !given.length} onClick={check}>Check</Button>}
        </>
      )}
      {error !== undefined && <Problem error={error} />}
      {done && (
        <div className="cq-say" role="status">
          <strong>{done.correct === null ? 'Saved' : done.correct ? 'Right' : 'Not this one'}</strong>
          {say?.key_step && <Markdown text={`**Key step** ${say.key_step}`} />}
          {say?.trap && <Markdown text={`**The trap** ${say.trap}`} />}
          {done.correct === false && <Button onClick={() => ask('Why did I miss that one?')}>Ask why</Button>}
        </div>
      )}
    </div>
  );
}
