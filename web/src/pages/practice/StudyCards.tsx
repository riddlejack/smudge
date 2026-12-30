/* Cards: say it before you turn it over. What is due comes first, and a miss comes round again before the run ends. */
import { page } from '../../here';
import './practice.css';
import { useEffect, useRef, useState } from 'react';
import { Link, useSearch } from 'wouter';
import { api, once } from '../../api/client';
import type { StudyCard, StudyCards as Data } from '../../api/types';
import { useAsk, useScreen } from '../../shell/app-state';
import { Button, Loaded, Page, Problem, useLoad } from '../../ui';
import { shortDay } from '../../ui/format';
import { Rich } from '../../ui/Rich';
import { pageOf } from './parts';

const KIND = { rule: 'Rule', formula: 'Formula', pattern: 'Pattern', trap: 'Trap' };
export function StudyCards() {
  const scope = new URLSearchParams(useSearch()).get('scope') ?? '';
  const [run, setRun] = useState<StudyCard[] | null>(null);
  const data = useLoad(() => api.studyCards({ scope: scope || undefined, all: 1 }), `${scope}${run ? 1 : 0}`);
  const title = (d: Data) => (scope ? `${d.name} cards` : 'Cards');
  return <Loaded of={data}>{(d) => (run ? <Run key={run[0]?.id} cards={run} title={title(d)} onDone={() => setRun(null)} /> : <List d={d} scope={scope} title={title(d)} onStudy={async () => { const x = await api.studyCards({ scope: scope || undefined, n: 15 }); if (x.cards.length) setRun(x.cards); }} />)}</Loaded>;
}

function List({ d, scope, title, onStudy }: { d: Data; scope: string; title: string; onStudy: () => Promise<void> }) {
  const c = d.counts, ready = Math.min(15, c.due + c.new), [error, setError] = useState<unknown>();
  useScreen({ line: `${title}: ${c.due} due, ${c.new} new, ${c.known} known`, label: title });
  const groups = [...new Set(d.cards.map((x) => x.topic_name))];
  return (
    <Page title={title} lede="Say the answer first, then turn it over. What you miss comes back sooner." above={<nav className="crumbs" aria-label="Where this is"><Link href="/practice">Practice</Link>{scope && <Link href={pageOf(scope)}>{d.name}</Link>}</nav>}>
      <div className="tk">
        <div className="pr-head"><div className="actions">{ready ? <Button look="primary" onClick={() => onStudy().catch(setError)}>Study {ready}</Button> : <span className="muted">{c.total ? `Nothing due${d.next_due ? ` until ${shortDay(d.next_due)}` : ''}.` : 'No cards for this topic.'}</span>}<span className="muted small num">{c.due} due, {c.new} new, {c.learning} learning, {c.known} known</span></div></div>
        {error !== undefined && <Problem error={error} />}
      </div>
      {groups.map((g) => <section key={g}><div className="pr-sec"><h2>{g}</h2></div><ul className="rows">{d.cards.filter((x) => x.topic_name === g).map((x) => (
        <li key={x.id}><details className="fc-row"><summary><Rich text={x.front} inline /><small className="num">{x.due ? 'Due' : x.state === 'new' ? 'New' : `${x.state === 'known' ? 'Known' : 'Learning'}, back ${shortDay(x.due_at!)}`}</small></summary><Rich text={x.back} />{x.example && <Rich text={x.example} />}</details></li>
      ))}</ul></section>)}
    </Page>
  );
}

const GRADES = [{ id: 'again', name: 'Missed it' }, { id: 'hard', name: 'Just about' }, { id: 'good', name: 'Got it' }] as const;
function Run({ cards, title, onDone }: { cards: StudyCard[]; title: string; onDone: () => void }) {
  const [queue, setQueue] = useState(cards), [back, setBack] = useState(false), [first, setFirst] = useState<Record<string, boolean>>({}), [error, setError] = useState<unknown>();
  const t0 = useRef(Date.now()), ask = useAsk(), busy = useRef(false), request = useRef(once());
  const card = queue[0], done = cards.length - new Set(queue.map((x) => x.id)).size;
  useScreen({ line: card ? `A ${title.toLowerCase()} run. The card asks: ${card.front}${back ? '' : ' They have not turned it over yet'}` : `${title}: run done`, label: 'Cards', bare: true });
  useEffect(() => { document.title = title; }, [title]);
  const grade = async (g: (typeof GRADES)[number]['id']) => {
    if (!card || busy.current) return;
    busy.current = true; setError(undefined);
    try {
      await api.gradeCard(card.id, { grade: g, ms: Date.now() - t0.current, request: request.current });
      request.current = once(); t0.current = Date.now();
      setFirst((f) => (card.id in f ? f : { ...f, [card.id]: g !== 'again' }));
      setQueue((q) => (g === 'again' ? [...q.slice(1, 4), card, ...q.slice(4)] : q.slice(1))); setBack(false);
    } catch (e) { setError(e); } finally { busy.current = false; }
  };
  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  keys.current = (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.repeat || (e.target as HTMLElement).closest('input, textarea, aside, dialog, a, button')) return;
    if (!back && (e.key === ' ' || e.key === 'Enter')) { e.preventDefault(); setBack(true); }
    else if (back && ['1', '2', '3'].includes(e.key)) void grade(GRADES[Number(e.key) - 1]!.id);
  };
  useEffect(() => { const f = (e: KeyboardEvent) => keys.current(e); addEventListener('keydown', f); return () => removeEventListener('keydown', f); }, []);
  if (!card) {
    const ok = Object.values(first).filter(Boolean).length;
    return <div className="page gate"><header className="page-head"><h1>{ok} of {cards.length} the first time</h1><p>{ok === cards.length ? 'All of them. They come back later, further apart.' : cards.length - ok === 1 ? 'The one you missed came round again, and comes back soon.' : `The ${cards.length - ok} you missed came round again, and come back soon.`}</p></header><div className="actions"><Button look="primary" onClick={onDone}>Done</Button></div></div>;
  }
  return (
    <div className="dr">
      <header className="dr-top"><Button look="ghost" onClick={onDone}>Stop</Button><div className="dr-bar"><i style={{ width: `${(100 * done) / cards.length}%` }} /></div><span className="muted small num">{done} of {cards.length}</span>{!page && <Button look="ghost" onClick={() => ask()}>Ask</Button>}</header>
      <div className="fc" key={`${card.id}${queue.length}`} aria-live="polite">
        <p className="muted small">{KIND[card.kind]}, {card.topic_name}{card.state !== 'new' && !(card.id in first) ? '. Seen before' : ''}</p>
        <div className="fc-front"><Rich text={card.front} /></div>
        {back && <div className="fc-back"><Rich text={card.back} />{card.example && <div className="fc-eg"><Rich text={card.example} /></div>}</div>}
      </div>
      <footer className="dr-foot">{error !== undefined && <Problem error={error} />}{back ? GRADES.map((g, i) => <Button key={g.id} look={g.id === 'good' ? 'primary' : 'quiet'} onClick={() => grade(g.id)}>{g.name} <kbd>{i + 1}</kbd></Button>) : <Button look="primary" onClick={() => setBack(true)}>Turn it over</Button>}</footer>
    </div>
  );
}
