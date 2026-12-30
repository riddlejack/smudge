/* Vocabulary: a run of cards, due ones first, and the list behind it. */
import { page } from '../../here';
import './practice.css';
import { useEffect, useRef, useState } from 'react';
import { api, once } from '../../api/client';
import type { Word, Words as Data } from '../../api/types';
import { useApp, useAsk, useScreen } from '../../shell/app-state';
import { Button, Field, Loaded, Page, Problem, Segmented, Sheet, useAct, useLoad } from '../../ui';
import { count } from '../../ui/format';

const RUN = 20;
export function Words() {
  const [cards, setCards] = useState<Word[] | null>(null);
  return cards ? <Study key={cards[0]?.id} cards={cards} onDone={() => setCards(null)} onMore={setCards} /> : <List onStudy={setCards} />;
}

type Show = 'all' | Word['state'];
function List({ onStudy }: { onStudy: (w: Word[]) => void }) {
  const gre = useApp().state.exam?.id === 'gre';      // only the GRE has a word list; elsewhere these are terms and facts
  const [show, setShow] = useState<Show>('all');
  const [list, setList] = useState('');
  const [q, setQ] = useState(''), [find, setFind] = useState('');
  const [size, setSize] = useState(50);
  const [add, setAdd] = useState(false), [edit, setEdit] = useState<Word | null>(null);
  useEffect(() => { const t = setTimeout(() => setFind(q.trim()), 200); return () => clearTimeout(t); }, [q]);
  const data = useLoad(() => api.words({ state: show === 'all' ? undefined : show, list, q: find, limit: size }), [show, list, find, size].join());
  const next = useLoad(() => api.nextWords({ n: RUN, list: list || undefined }), [list, data.data?.counts.new, data.data?.counts.learning].join());      // so the number on the button is the number dealt
  useScreen({ line: `Words${data.data ? `: ${data.data.counts.due} due, ${data.data.counts.known} known` : ''}`, label: 'Words' });
  return (
    <Loaded of={data}>{(d: Data) => {
      const c = d.counts, ready = next.data?.words.length ?? 0;
      const none = !(c.due + c.new + c.learning + c.known);
      return (
        <Page title={gre ? 'Words' : 'Cards'} lede={none ? `Add the ${gre ? 'words' : 'terms and facts'} you want to keep. They come back as cards, further and further apart.` : <span className="num">{c.due ? `${c.due} due today. ` : ''}{c.new} new, {c.learning} learning, {c.known} known.</span>}>
          <div className="actions near">
            {!none && (ready ? <Button look="primary" onClick={() => onStudy(next.data!.words)}>Study {ready}</Button>
              : next.data && <span className="muted">{c.new ? `${count(c.new, 'new one needs', 'new ones need')} a meaning first.` : 'All done for today.'}</span>)}
            <Button look={none ? 'primary' : 'quiet'} onClick={() => setAdd(true)}>{gre ? 'Add words' : 'Add cards'}</Button>
          </div>
          {next.error !== undefined && <Problem error={next.error} retry={next.reload} />}
          {!none && <section aria-label={gre ? 'Your words' : 'Your cards'}>
            <div className="wo-tools">
              <input className="input" type="search" aria-label={gre ? 'Find a word' : 'Find a card'} placeholder={gre ? 'Find a word' : 'Find a card'} value={q} onChange={(e) => { setQ(e.target.value); setSize(50); }} />
              <Segmented label="Show" value={show} options={[{ id: 'all', name: 'All' }, { id: 'new', name: 'New' }, { id: 'learning', name: 'Learning' }, { id: 'known', name: 'Known' }]} onChange={(v) => { setShow(v); setSize(50); }} />
              {d.lists.length > 1 && <select className="input" aria-label="List" value={list} onChange={(e) => { setList(e.target.value); setSize(50); }}><option value="">Every list</option>{d.lists.map((l) => <option key={l.name} value={l.name}>{l.name}, {l.known} of {l.total} known</option>)}</select>}
            </div>
            <ul className="rows">
              {d.words.map((w) => (
                <li key={w.id}><button type="button" className="wo-row" onClick={() => setEdit(w)}><b>{w.word}</b><span>{w.meaning ?? <span className="muted">No meaning yet</span>}</span><span className="muted small">{w.state === 'known' ? 'Known' : w.state === 'learning' ? 'Learning' : 'New'}</span></button></li>
              ))}
              {!d.words.length && <li className="muted rv-none">{find ? `Nothing matches "${find}".` : 'Nothing here yet.'}</li>}
            </ul>
            {d.total > d.words.length && <Button onClick={() => setSize(size + 50)}>Show more, {d.total - d.words.length} left</Button>}
          </section>}
          {add && <AddWords onClose={() => { setAdd(false); data.reload(); next.reload(); }} />}
          {edit && <EditWord w={edit} onClose={() => { setEdit(null); data.reload(); next.reload(); }} />}
        </Page>
      );
    }}</Loaded>
  );
}

/** One line each: "laconic" or "laconic: using few words". */
export const parseWords = (text: string) => text.split('\n').flatMap((l) => (/[:=\t]|\s[-–]\s/.test(l) ? [l] : l.split(','))).map((l) => {
  const [word = '', ...rest] = l.split(/\s*[:=\t]\s*|\s+[-–]\s+/), meaning = rest.join(' ').trim();
  return { word: word.trim(), ...(meaning ? { meaning } : {}) };
}).filter((w) => w.word);
function AddWords({ onClose }: { onClose: () => void }) {
  const gre = useApp().state.exam?.id === 'gre';
  const [text, setText] = useState(''), [done, setDone] = useState<{ added: number; already: number }>();
  const { run, busy, error } = useAct(), words = parseWords(text);
  if (done) return <Sheet title={`${count(done.added, gre ? 'word' : 'card')} added`} onClose={onClose}>{done.already > 0 && <p className="muted">{count(done.already, 'was', 'were')} on your list already.</p>}<div className="actions"><Button look="primary" onClick={onClose}>Done</Button></div></Sheet>;
  return (
    <Sheet title={gre ? 'Add words' : 'Add cards'} onClose={onClose}>
      <Field label="One on each line" hint="Add a meaning after a colon if you like."><textarea className="input" rows={7} autoFocus value={text} placeholder={gre ? 'laconic: using few words\nobdurate' : 'A term: what it means'} onChange={(e) => setText(e.target.value)} /></Field>
      {error !== undefined && <Problem error={error} />}
      <div className="actions"><Button look="primary" disabled={busy || !words.length} onClick={() => run(async () => setDone(await api.addWords({ words })))}>{words.length ? `Add ${words.length}` : 'Add'}</Button></div>
    </Sheet>
  );
}
function EditWord({ w, onClose }: { w: Word; onClose: () => void }) {
  const [meaning, setMeaning] = useState(w.meaning ?? ''), [example, setExample] = useState(w.examples.join('\n'));
  const { run, busy, error } = useAct();
  return (
    <Sheet title={w.word} onClose={onClose}>
      <div className="wo-edit">
        <Field label="Meaning"><input className="input" value={meaning} onChange={(e) => setMeaning(e.target.value)} /></Field>
        <Field label="Examples, one on each line"><textarea className="input" rows={3} value={example} onChange={(e) => setExample(e.target.value)} /></Field>
      </div>
      {w.near.length > 0 && <p className="muted small">Do not confuse with {w.near.join(', ')}</p>}
      {error !== undefined && <Problem error={error} />}
      <div className="actions"><Button look="primary" disabled={busy} onClick={() => run(async () => { await api.editWord(w.id, { meaning: meaning.trim(), examples: example.split('\n').map((x) => x.trim()).filter(Boolean) }); onClose(); })}>Save</Button>
        <Button look="ghost" disabled={busy} onClick={() => run(async () => { await api.editWord(w.id, { hidden: true }); onClose(); })}>Take it off my list</Button></div>
    </Sheet>
  );
}

const GRADES = [{ id: 'again', name: 'Again' }, { id: 'hard', name: 'Hard' }, { id: 'good', name: 'Good' }] as const;
type Grade = (typeof GRADES)[number]['id'];
/** A card, then how well they knew it. "Again" brings it back in this run. The three buttons take the place of the one. */
function Study({ cards, onDone, onMore }: { cards: Word[]; onDone: () => void; onMore: (w: Word[]) => void }) {
  const ask = useAsk(), gre = useApp().state.exam?.id === 'gre';
  const [line, setLine] = useState(cards), [at, setAt] = useState(0), [open, setOpen] = useState(false);
  const [got, setGot] = useState<Record<string, Grade>>({});
  const { run, busy, error } = useAct(), since = useRef(Date.now());
  const w = line[at], first = Object.values(got);
  useScreen(w ? { line: `Studying words: "${w.word}", meaning ${open ? 'shown' : 'hidden'}`, label: w.word, bare: true } : { line: 'Finished a run of words', label: 'Words', bare: true });
  const grade = (g: Grade) => run(async () => {
    if (!w) return;
    await api.gradeWord(w.id, { grade: g, ms: Date.now() - since.current, request: once() });
    setGot((m) => (w.id in m ? m : { ...m, [w.id]: g }));
    if (g === 'again') setLine((l) => [...l.slice(0, at + 1), ...insert(l.slice(at + 1), w)]);
    setAt(at + 1); setOpen(false); since.current = Date.now();
  });
  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  keys.current = (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.repeat || (e.target as HTMLElement).closest('input, textarea, aside, dialog')) return;
    if (!w) return;
    if (!open && (e.key === ' ' || e.key === 'Enter')) { e.preventDefault(); setOpen(true); return; }
    const g = open && GRADES[Number(e.key) - 1];
    if (g) { e.preventDefault(); void grade(g.id); }
  };
  useEffect(() => { const f = (e: KeyboardEvent) => keys.current(e); addEventListener('keydown', f); return () => removeEventListener('keydown', f); }, []);
  const top = <header className="pl-top"><button type="button" className="pl-tool" aria-label="Close" onClick={onDone}><svg className="icon" width="18" height="18" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"><path d="M5 5l8 8M13 5l-8 8" /></svg></button><div className="pl-name"><b>{gre ? 'Words' : 'Cards'}</b><span className="num">{Math.min(at + 1, line.length)} of {line.length}</span></div>
    <div className="pl-tools">{!page && w && <button type="button" className="pl-tool" onClick={() => ask()}><span>Ask</span></button>}</div></header>;
  if (!w) {
    const good = first.filter((g) => g === 'good').length;
    return (
      <div className="pl">{top}
        <div className="page gate"><header className="page-head"><h1>{good} of {first.length} known at once</h1><p>{first.length - good ? 'The others come back sooner.' : 'Each comes back later, further apart.'}</p></header>
          {error !== undefined && <Problem error={error} />}
          <div className="actions"><Button look="primary" disabled={busy} onClick={() => run(async () => { const { words } = await api.nextWords({ n: RUN }); if (words.length) onMore(words); else onDone(); })}>Study more</Button><Button onClick={onDone}>Done</Button></div></div>
      </div>
    );
  }
  return (
    <div className="pl">{top}
      <div className="wo-card" aria-live="polite">
        <h1>{w.word}</h1>
        <p className="muted">{w.pos ?? '\u00a0'}</p>
        <div className="wo-back" data-open={open || undefined}>{open && <><p>{w.meaning ?? `No meaning yet. ${page ? 'Add' : 'Ask the tutor, or add'} one from the list.`}</p>{w.examples.map((x) => <p key={x} className="muted">{x}</p>)}{w.near.length > 0 && <p className="muted small">Do not confuse with {w.near.join(', ')}</p>}</>}</div>
      </div>
      <footer className="wo-foot">
        {error !== undefined && <Problem error={error} />}
        {open ? <div className="wo-grades">{GRADES.map((g, i) => <Button key={g.id} disabled={busy} look={g.id === 'good' ? 'primary' : 'quiet'} onClick={(e) => { if (e.detail < 2) void grade(g.id); }}>{g.name}<kbd>{i + 1}</kbd></Button>)}</div>
          : <div className="wo-grades one"><Button look="primary" onClick={() => setOpen(true)}>Show the meaning<kbd>Space</kbd></Button></div>}
      </footer>
    </div>
  );
}
const insert = (l: Word[], w: Word): Word[] => [...l.slice(0, 4), w, ...l.slice(4)];
