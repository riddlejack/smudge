/* Answering questions. One bar on top, the question, one bar below whose main button never moves: Check, then Next, in the same place. */
import { page } from '../../here';
import './practice.css';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Redirect, useLocation, useSearch } from 'wouter';
import { api, startCommand } from '../../api/client';
import type { Mark, PracticeSet } from '../../api/types';
import { TALK, TALK_MISS } from './start';
import { useApp, useAsk, useReport, useScreen } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { BubbleSheet } from '../../ui/BubbleSheet';
import { Button, Copy, Loaded, Problem, Segmented, Sheet, useAct, useLoad } from '../../ui';
import { count } from '../../ui/format';
import { FigureView } from '../../ui/Rich';
import { Answer, blankSlots } from './Answer';
import { Calculator } from './Calculator';
import { Explain, verdict } from './Explain';
import { GuidePanel } from './Guide';
import { asText, clock, drop, lettersIn, minutes, missing, pick, say, strikeId, targets, when } from './given';
import { Mark as Glyph } from './icons';
import { realOf } from './parts';
import { at as spansAt, put, type Span } from './marks';
import { modeOf, nextOpen, settled, shownGiven, useRun, type Run, type Sure } from './run';
import { MarkBar, Marked, PassageView, short } from './Text';

const SIZES = [{ id: 's', name: 'Small' }, { id: 'm', name: 'Medium' }, { id: 'l', name: 'Large' }] as const;
const recall = (k: string, d: string) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } };
const keep = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* private window: it lasts until the reload */ } };
/** What they expected each answer to say, until the page is reloaded. */
const expected = new Map<string, string>();

export function Player({ id }: { id: string }) {
  const data = useLoad(() => api.set(id), id);
  const q = Number(new URLSearchParams(useSearch()).get('q')) - 1;
  if (!data.data) return <Alone><Loaded of={data}>{() => null}</Loaded></Alone>;
  const s = data.data, mode = modeOf(s);
  if (mode === 'back' && q < 0) return <Redirect to={`/set/${id}/result`} replace />;
  const open = nextOpen(s.cards, -1, mode);
  return <Live first={s} startAt={s.cards[q] ? q : mode === 'untimed' && open >= 0 ? open : 0} />;
}
/** No sidebar around a question, from the first moment. */
function Alone({ children }: { children: ReactNode }) { useScreen({ line: '', label: '', bare: true }); return <>{children}</>; }

function Live({ first, startAt }: { first: PracticeSet; startAt: number }) {
  const run = useRun(first, startAt);
  const [, go] = useLocation();
  const { set, mode } = run;
  const [checking, setChecking] = useState(false);      // the list of what is unanswered, before a section ends
  const end = useAct();
  const done = async (blind: boolean) => end.run(async () => { const s = await run.finish(blind); setChecking(false); if (!blind) go(`/set/${s.id}/result`, { replace: true }); else run.go(0); });
  if (set.section?.state === 'ready') return <Ready run={run} />;
  const over = run.left === 0;
  if (over || checking) return <Before run={run} over={over} busy={end.busy} error={end.error} onBack={(pos) => { setChecking(false); if (pos !== undefined) run.go(pos); }} onDone={done} />;
  const last = () => {
    if (mode === 'timed') setChecking(true);
    else if (mode === 'blind') void done(false);
    else if (mode === 'back') go(`/set/${set.id}/result`);
    else void end.run(async () => { await api.closeSet(set.id); go(`/set/${set.id}/result`, { replace: true }); });
  };
  return <Question run={run} onLast={last} busy={run.busy || end.busy} error={end.error} />;
}

/* ---------- one question ---------- */

function Question({ run, onLast, busy, error }: { run: Run; onLast: () => void; busy: boolean; error: unknown }) {
  const { state, setState } = useApp();
  const [, go] = useLocation();
  const ask = useAsk(), report = useReport();
  const { set, mode, at, card, given } = run, q = card.question, n = set.cards.length;
  const done = settled(card, mode), timed = mode === 'timed' || mode === 'blind';
  const [hint, setHint] = useState('');
  const guide = mode === 'untimed' || mode === 'back' ? card.guide : undefined, [stepped, setStepped] = useState(!guide);
  useEffect(() => { if (!guide) setStepped(true); }, [q.id]);   // eslint-disable-line
  const [calc, setCalc] = useState(false);
  const [menu, setMenu] = useState(false);
  const [list, setList] = useState(false);
  const [size, setSize] = useState(() => recall('player.size', 'm'));
  const [hideClock, setHideClock] = useState(() => recall('player.clock', '1') === '0');
  const [pane, setPane] = useState<'passage' | 'question'>('passage');
  const right = useRef<HTMLDivElement>(null), found = useRef<HTMLDivElement>(null), body = useRef<HTMLDivElement>(null);
  // Asked once, on the first question it suits, and kept with their settings. Someone who turned it off before it was asked is not asked.
  const [hides, setHides] = useState(() => state.settings.predict ?? (recall('player.predict', '1') === '0' ? 'off' : null)), [, seen] = useState(0);
  const choose = (v: 'on' | 'off') => { setHides(v); void api.settings({ predict: v }).then(setState, () => undefined); };
  const waits = !!q.predict && hides !== 'off' && mode === 'untimed' && !guide && !done && given === null && !card.struck.length && !expected.has(q.id), asks = waits && !hides;
  const foresee = (text: string) => { expected.set(q.id, text.trim()); setHint(''); seen((x) => x + 1); };
  const foreseen = expected.get(q.id);
  const passage = q.passage ?? null, brief = !!passage && short(passage);

  const did = card.correct === null ? 'gave up on it' : card.correct ? 'got it right' : `answered ${say(q, card.given)}, which was wrong`;
  useScreen({
    line: timed ? `A timed ${set.section!.name} is open. The tutor is off.` : `Question ${at + 1} of ${n}, ${state.exam?.name} ${q.topic_name}, ${done ? did : 'not answered yet'}${foreseen ? `. Before the choices they expected: "${foreseen.slice(0, 200)}"` : ''}`,
    label: `Question ${at + 1}`, question_id: q.id, set_id: set.id, pos: card.pos, bare: true,
    checked: !done || !card.reveal ? undefined : card.correct ? 'right' : card.correct === false ? 'wrong' : undefined,
    chat_off: mode === 'timed' ? 'Off during a timed section' : mode === 'blind' ? 'Off until blind review is done' : undefined,
  });
  useEffect(() => { document.title = `${set.title}, question ${at + 1}`; }, [set.title, at]);
  useEffect(() => { setHint(!at && set.short && mode === 'untimed' ? set.intent === 'redo' ? `Only ${count(n, 'miss', 'misses')} to redo now.` : set.intent === 'new' ? `Only ${count(n, 'new question')} left here.` : `Only ${n} left here.` : ''); right.current?.scrollTo(0, 0); body.current?.scrollTo(0, 0); body.current?.focus({ preventScroll: true }); }, [at]);   // eslint-disable-line
  const read = useRef<string | null>(null);
  useEffect(() => { if (passage && read.current !== passage.id) { read.current = passage.id; setPane('passage'); body.current?.querySelector('.pl-left')?.scrollTo(0, 0); } }, [passage]);
  useEffect(() => { body.current?.querySelector('.pl-left .rich-focus')?.scrollIntoView({ block: 'center' }); }, [q.id]);
  const was = useRef(done);
  useEffect(() => {                                        // the explanation opens below; the page goes to it, the buttons stay
    const pane = body.current && getComputedStyle(body.current).overflowY === 'auto' ? body.current : right.current, box = found.current;      // a brief passage on a phone scrolls with its question
    if (done && !was.current && document.activeElement?.closest('.number, .pl-write')) body.current?.focus({ preventScroll: true });
    if (done && !was.current && pane && box) {              // just far enough: the choices stay in sight
      const below = box.getBoundingClientRect().top - pane.getBoundingClientRect().top - pane.clientHeight * .55;
      if (below > 0) pane.scrollBy({ top: below, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    }
    was.current = done;
  }, [done]);
  useEffect(() => { was.current = done; }, [at]);          // eslint-disable-line

  /* highlights: a passage's marks belong to every question on it */
  const near = useMemo(() => set.cards.filter((c) => c === card || (passage && c.question.passage?.id === passage.id)), [set.cards, card, passage]);
  const marks = useCallback((key: string): Span[] => (key === 'stem' ? spansAt(key, card.marks) : near.flatMap((c) => spansAt(key, c.marks))), [near, card]);
  const setMarks = (key: string, spans: Span[]) => {
    if (key !== 'stem') for (const c of near) if (c !== card && spansAt(key, c.marks).length) run.patch({ marks: put(key, c.marks, []) }, c.pos);
    run.patch({ marks: put(key, card.marks, spans) as Mark[] });
  };

  const answer = (g: typeof given, note?: string) => { setHint(note ?? ''); run.answer(g); };
  const strike = (struck: string[], g: typeof given) => { setHint(''); run.patch({ struck }); if (JSON.stringify(g) !== JSON.stringify(given)) run.answer(g); };
  const next = mode === 'untimed' ? nextOpen(set.cards, at, mode) : at + 1 < n ? at + 1 : -1;
  const primary = () => {
    if (busy || asks) return;
    if (waits) { setPane('question'); return foresee(right.current?.querySelector<HTMLTextAreaElement>('.pl-expect textarea')?.value ?? ''); }
    if (mode === 'untimed' && !done && !stepped) return setHint(guide?.how === 'worked' ? 'Read every step first.' : 'Do the steps first.');
    if (mode === 'untimed' && !done && guide?.how === 'worked') { void run.giveUp(); return; }
    if (mode === 'untimed' && !done) { const m = missing(q, given); if (m) { setHint(m); setPane('question'); return; } setHint(''); void run.check(); return; }
    if (next < 0) return onLast();
    if (next < at) setHint(`Back to one you skipped.`);
    run.go(next);
  };
  const name = asks ? 'Check' : waits ? 'Show the choices' : mode === 'untimed' ? (done ? (next < 0 ? 'See result' : 'Next') : guide?.how === 'worked' ? 'Show the answer' : 'Check') : next >= 0 ? 'Next' : mode === 'timed' ? 'Finish' : mode === 'blind' ? 'See result' : 'Back to result';

  const later = useRef<{ i: number; letter: string }>(undefined);
  const fill = (i: number, letter: string) => { if (i !== at) { later.current = { i, letter }; run.go(i); } else if (waits) setHint(asks ? 'Pick yes or no first.' : 'Show the choices first, then fill one in.'); else if (!done && !stepped) setHint('Do the steps first.'); else if (!done) { const t = targets(q).find((x) => x.letter === letter); if (t) { const p = pick(q, given, t.id, t.slot); answer(p.given, p.note); } } };
  useEffect(() => { const l = later.current; if (l?.i === at) { later.current = undefined; fill(at, l.letter); } }, [at]);      // eslint-disable-line
  const sheet = !passage && set.cards.length > 1 && set.cards.some((c) => targets(c.question).length);

  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  keys.current = (e) => {
    const el = e.target as HTMLElement;
    if (e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented || el.closest('dialog, aside, .calc, .pl-menu')) return;
    const typing = el.closest('input, textarea, select');
    if (e.key === 'Enter') {
      if (el.closest('textarea, select, a') || (el.closest('button') && !el.closest('[role=radio], [role=checkbox], .sure'))) return;
      e.preventDefault(); if (!e.repeat) primary(); return;      // Enter after a pick means Check, not pick again
    }
    if (typing) return;
    if (e.key === 'ArrowLeft' && at) return run.go(at - 1);
    if (e.key === 'ArrowRight' && at + 1 < n) return run.go(at + 1);
    const k = e.key.toLowerCase();
    if (e.shiftKey ? false : k === 'f' && !targets(q).some((t) => t.letter === 'F')) { if (mode !== 'back') run.patch({ flagged: !card.flagged }); return; }
    if (k === '?') return setMenu(true);
    if (done || waits) return;
    const digit = /^Digit([1-9])$/.exec(e.code)?.[1];
    const t = targets(q).find((x, i) => x.letter.toLowerCase() === k || (digit && Number(digit) === i + 1));
    if (!t || (getSelection()?.isCollapsed === false && k === 'h')) return;
    e.preventDefault(); setPane('question');
    const sid = strikeId(t.id, t.slot), out = card.struck.includes(sid);
    if (e.shiftKey) return strike(out ? card.struck.filter((x) => x !== sid) : [...card.struck, sid], out ? given : drop(q, given, t.id, t.slot));
    const p = pick(q, given, t.id, t.slot);
    if (out) strike(card.struck.filter((x) => x !== sid), p.given); else answer(p.given, p.note);
  };
  useEffect(() => { const f = (e: KeyboardEvent) => keys.current(e); addEventListener('keydown', f); return () => removeEventListener('keydown', f); }, []);

  const home = state.exam?.sections.find((s) => s.id === q.section), tools = home ? home.tools ?? [] : set.section?.tools ?? [];      // a set you built can mix sections, so each question brings its own
  const low = run.left !== null && run.left <= 300;
  const line = done ? verdict(q, card) : hint;
  const met = card.met && !done ? `${card.met.same === false ? 'New numbers. ' : ''}You ${card.met.correct === false ? 'missed' : 'met'} ${card.met.same === false ? 'one like it' : 'this'} ${when(card.met.at) === 'today' || when(card.met.at) === 'yesterday' ? when(card.met.at) : `on ${when(card.met.at)}`}.` : null;
  return (
    <div className="pl" data-size={size} data-mode={mode}>
      <header className="pl-top">
        <button type="button" className="pl-tool" aria-label={mode === 'back' ? 'Back to the result' : 'Close. Your place is kept'} title={mode === 'back' ? 'Back to the result' : 'Close. Your place is kept'} onClick={() => go(mode === 'back' ? `/set/${set.id}/result` : '/practice')}><Icon name="close" /></button>
        <div className="pl-name"><b>{set.title}</b><span>{mode === 'timed' ? 'Timed' : mode === 'blind' ? 'Blind review, no clock' : mode === 'back' ? 'Looking back' : guide ? 'With help, not counted' : set.way === 'lesson' ? 'On your own now' : 'Untimed'}</span></div>
        <div className="pl-tools">
          {mode !== 'back' && mode !== 'blind' && <Clock run={run} hidden={hideClock && !low} low={low} onToggle={() => { setHideClock(!hideClock); keep('player.clock', hideClock ? '1' : '0'); }} />}
          {tools.length > 0 && !done && <button type="button" className="pl-tool" aria-pressed={calc} onClick={() => setCalc(!calc)} title="Calculator"><Glyph name="calculator" /><span>Calculator</span></button>}
          {mode !== 'back' && <button type="button" className="pl-tool" aria-pressed={card.flagged} onClick={() => run.patch({ flagged: !card.flagged })} title="Flag (F)"><Icon name="flag" /><span>Flag</span></button>}
          {!page && !timed && <button type="button" className="pl-tool" onClick={() => ask()} title="Ask the tutor"><Icon name="chat" /><span>Ask</span></button>}
          <div className="pl-more"><button type="button" className="pl-tool" aria-label="More" aria-expanded={menu} onClick={() => setMenu(!menu)}><Glyph name="more" /></button>
            {menu && <Menu onClose={() => setMenu(false)}>
              <p>Text size</p>
              <Segmented label="Text size" value={size} options={[...SIZES]} onChange={(v) => { setSize(v); keep('player.size', v); }} />
              {q.predict && <><p>Your answer before the choices</p><Segmented label="Your answer before the choices" value={hides ?? ('' as 'on')} options={[{ id: 'on', name: 'Ask me' }, { id: 'off', name: 'Skip' }]} onChange={choose} /></>}
              <div className="pl-keys"><p>Keys</p>
              <dl>{([['A to E', 'pick'], ['Shift A', 'strike out'], ['Enter', name.toLowerCase()], ['← →', 'move'], ['F', 'flag'], ['H', 'highlight selected words']] as const).map(([k, v]) => <div key={k}><dt><kbd>{k}</kbd></dt><dd>{v}</dd></div>)}</dl></div>
              <hr />
              <button type="button" onClick={() => { setMenu(false); report({ question_id: q.id }); }}>Something wrong here?</button>
              {mode === 'untimed' && set.cards.some((c) => settled(c, mode)) && <button type="button" onClick={onLast}>End the set now</button>}
              {mode === 'timed' && <button type="button" onClick={onLast}>Finish the section</button>}
            </Menu>}
          </div>
        </div>
      </header>

      <div className="pl-body" ref={body} tabIndex={-1} data-two={passage ? '' : undefined} data-sheet={sheet ? '' : undefined} data-brief={brief ? '' : undefined} data-pane={pane}>
        {passage && <div className="pl-tabs"><Segmented label="Show" value={pane} options={[{ id: 'passage', name: 'Passage' }, { id: 'question', name: `Question ${at + 1}` }]} onChange={setPane} /></div>}
        {passage && <div className="pl-left"><PassageView key={passage.id} p={passage} marks={marks} focus={q.focus} sentences={q.response.kind === 'one' && q.response.in_passage ? { choices: q.choices, picked: asText(given) || null, onPick: done ? undefined : (id) => answer(id) } : undefined} /></div>}
        <div className="pl-right" ref={right}><div className="pl-q">
          <p className="pl-no"><b>Question {at + 1}</b><span>of {n}</span>{met && <span>{met}</span>}{card.passage_met && !done && <span>You have read this passage.</span>}</p>
          {q.directions && <p className="pl-dir">{q.directions}</p>}
          <Marked key={q.id} name="stem" text={q.stem} marks={marks('stem')} slots={q.response.kind === 'blanks' ? blankSlots(q, given) : undefined} />
          {q.figure && <FigureView spec={q.figure} />}
          {guide && <GuidePanel key={`g${q.id}`} guide={guide} set={set.id} pos={card.pos} done={done} onReady={setStepped} />}
          {asks ? <AskOnce onPick={choose} /> : waits ? <Expect key={`x${q.id}`} blanks={q.response.kind === 'blanks' ? q.response.slots.length : /_{2,}|word or phrase/i.test(q.stem) ? 1 : 0} onReady={foresee} onStop={() => choose('off')} /> : <Answer q={q} given={given} struck={card.struck} locked={done || !stepped || guide?.how === 'worked'} reveal={card.reveal} was={mode === 'blind' ? card.given : undefined} onGiven={answer} onStruck={strike} />}
          {mode === 'untimed' && !waits && guide?.how !== 'worked' && <SureRow value={run.sure} locked={done} onChange={run.setSure} />}
          {!page && mode === 'untimed' && !done && !guide && <p className="pl-talk"><button type="button" className="link" onClick={() => ask(TALK)}>Stuck? Talk it through</button></p>}
          {foreseen && (done || given !== null) && <p className="pl-foreseen"><b>You expected</b> {foreseen}</p>}
          <div ref={found} className="pl-found">{card.reveal && <Explain key={q.id} q={q} reveal={card.reveal} mine={card.given} missId={card.correct === false ? card.answer_id : null} onAsk={() => ask()} onTalk={page || timed ? undefined : () => ask(TALK_MISS)} />}</div>
        </div></div>
        {sheet && <div className="pl-sheet"><OwnSheet run={run} onPick={fill} /></div>}
      </div>

      <footer className="pl-foot">
        {(run.trouble || error !== undefined) && <div className="pl-trouble" role="alert">{run.trouble?.status ? <><strong>{run.trouble.message}</strong> {run.trouble.fix}</> : run.trouble ? <><strong>Not saved yet.</strong> The app is not running. Start it again and this saves itself.<Copy text={startCommand()} /></> : <Problem error={error} />}</div>}
        <button type="button" className="pl-tool" aria-label="Previous question" disabled={!at} onClick={() => run.go(at - 1)}><Glyph name="left" /></button>
        <button type="button" className="pl-tool" aria-label="Next question" disabled={at + 1 >= n} onClick={() => run.go(at + 1)}><Glyph name="right" /></button>
        <button type="button" className="pl-count num" aria-label={`Question ${at + 1} of ${n}. Show all`} onClick={() => setList(true)}>{at + 1} of {n}</button>
        <Numbers run={run} />
        {(passage || sheet) && <button type="button" className={`pl-tool pl-seesheet${sheet ? ' beside' : ''}`} onClick={() => setList(true)}>Sheet</button>}
        <p className="pl-line" role="status" data-bad={(done && card.correct === false) || undefined} data-good={(done && card.correct === true) || undefined}>{line}</p>
        {mode === 'untimed' && !guide && <Button look="ghost" className="pl-give" style={{ visibility: done ? 'hidden' : undefined }} disabled={busy} onClick={() => run.giveUp()}>Show answer</Button>}
        {mode === 'blind' && next >= 0 && <Button look="ghost" className="pl-give" disabled={busy} onClick={onLast}>See result</Button>}
        <Button look="primary" className="pl-go" aria-busy={busy} disabled={asks} onClick={(e) => { if (e.detail < 2) primary(); }}>{name}</Button>
      </footer>
      {calc && !done && tools.length > 0 && <Calculator graphing={tools.includes('graphing')} onClose={() => setCalc(false)} onUse={q.response.kind === 'number' && q.response.form !== 'fraction' ? (v) => answer(v) : undefined} />}
      {mode !== 'back' && <MarkBar get={marks} set={setMarks} />}
      {list && <Sheet title={set.title} onClose={() => setList(false)}><div className="pl-all">{set.cards.some((c) => targets(c.question).length) ? <OwnSheet run={run} onPick={fill} onGo={() => setList(false)} /> : <Numbers run={run} onGo={() => setList(false)} />}</div></Sheet>}
    </div>
  );
}

/** The one time it is asked. Either way it is remembered, and Settings changes it. */
function AskOnce({ onPick }: { onPick: (v: 'on' | 'off') => void }) {
  return (
    <div className="pl-expect pl-once" role="group" aria-label="Your answer before the choices">
      <p><b>Want to say your own answer before you see the choices?</b></p>
      <p>On questions like this, a wrong choice is easier to spot when you already have an answer in mind. It adds a few seconds, and never happens when you are timed.</p>
      <div className="actions"><Button look="primary" onClick={() => onPick('on')}>Yes, ask me first</Button><Button onClick={() => onPick('off')}>No, just show the choices</Button></div>
      <p className="muted small">We only ask this once. You can change it in Settings.</p>
    </div>
  );
}

/** Say it first, then look: a good answer you already have in mind is hard to talk you out of. */
function Expect({ blanks, onReady, onStop }: { blanks: number; onReady: (text: string) => void; onStop: () => void }) {
  const [text, setText] = useState('');
  return (
    <div className="pl-expect">
      <label className="field"><span>{blanks > 1 ? 'What words would you put in the blanks?' : blanks ? 'What word would you put in the blank?' : 'What should the right answer say?'}</span>
        <textarea className="input" rows={2} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.stopPropagation(); onReady(text); } }} />
      </label>
      <p className="muted small">A few words, or none. Wrong choices are easier to spot when you have your own answer first. <button type="button" className="link" onClick={onStop}>Always show the choices</button></p>
    </div>
  );
}

function Menu({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const out = (e: PointerEvent) => { if (!box.current?.parentElement?.contains(e.target as Node)) onClose(); };
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('pointerdown', out); document.addEventListener('keydown', key);
    return () => { document.removeEventListener('pointerdown', out); document.removeEventListener('keydown', key); };
  }, []);   // eslint-disable-line
  return <div className="pl-menu" ref={box}>{children}</div>;
}

/** Time left in a section, or time on this question. Tap to hide it. */
function Clock({ run, hidden, low, onToggle }: { run: Run; hidden: boolean; low: boolean; onToggle: () => void }) {
  const [, tick] = useState(0);
  useEffect(() => { const t = setInterval(() => tick((n) => n + 1), 500); return () => clearInterval(t); }, []);
  const s = run.left ?? run.spent();
  return <button type="button" className="pl-tool pl-clock num" data-low={(low && run.left !== null) || undefined} aria-label={hidden ? 'Show the time' : `${clock(s)} ${run.left === null ? 'on this question' : 'left'}. Tap to hide`} onClick={onToggle}>{hidden ? 'Time' : clock(run.left === null ? s : Math.ceil(s))}</button>;
}

/** The sheet beside the question: fill it in here or there, and pick a number to go to it. */
function OwnSheet({ run, onPick, onGo, legend }: { run: Run; onPick: (i: number, letter: string) => void; onGo?: () => void; legend?: boolean }) {
  const { set, mode, at } = run;
  return <BubbleSheet title="Your sheet" legend={legend} side={`${set.cards.filter((c) => shownGiven(c, mode) !== null || c.reveal).length} of ${set.cards.length}`} cols={onGo && set.cards.length > 13 ? 2 : 1} onRow={(i) => { run.go(i); onGo?.(); }} onPick={mode === 'back' ? undefined : onPick} rows={set.cards.map((c, i) => {
    const q = c.question, known = mode === 'untimed' || mode === 'back', g = shownGiven(c, mode), given = lettersIn(q, i === at && run.given !== null ? run.given : g), answer = known ? lettersIn(q, c.reveal?.key) : [];
    return { key: String(c.pos), name: String(i + 1), letters: targets(q).map((t) => t.letter), given, answer, many: q.response.kind === 'many', wrong: (known && c.correct === false && (given.length > 0 || !targets(q).length)) || undefined, now: i === at, flagged: c.flagged,
      said: (q.response.kind === 'number' && typeof g === 'string' ? `${g}, ` : '') + (known && c.correct === true ? 'right' : known && c.correct === false ? 'wrong' : g !== null ? 'answered' : 'not answered') };
  })} />;
}

/** Every question as a number: where they are, what is answered, right, missed or flagged. */
function Numbers({ run, onGo }: { run: Run; onGo?: () => void }) {
  const { set, mode, at } = run, box = useRef<HTMLDivElement>(null);
  useEffect(() => { const b = box.current, el = b?.querySelector<HTMLElement>('[aria-current]'); if (b && el) b.scrollLeft = el.offsetLeft - b.clientWidth / 2 + 16; }, [at]);
  return (
    <div className="pl-nums" ref={box} role="group" aria-label="Questions">
      {set.cards.map((c, i) => {
        const known = mode === 'untimed' || mode === 'back', st = known && c.correct === true ? 'right' : known && c.correct === false ? 'missed' : known && c.reveal ? 'shown' : shownGiven(c, mode) !== null && !known ? 'answered' : 'blank';
        const said = { right: 'right', missed: 'missed', shown: 'answer shown', answered: 'answered', blank: 'not answered' }[st];
        return <button key={c.pos} type="button" className="num" data-st={st} aria-current={i === at ? 'true' : undefined} aria-label={`Question ${i + 1}, ${said}${c.flagged ? ', flagged' : ''}`} onClick={() => { run.go(i); onGo?.(); }}>{i + 1}{c.flagged && <i />}</button>;
      })}
    </div>
  );
}

const SURE: { id: Sure; name: string }[] = [{ id: 'sure', name: 'Sure' }, { id: 'unsure', name: 'Not sure' }, { id: 'guess', name: 'Guess' }];
/** Before checking only: after the key is seen it would mean nothing. A right guess does not close a gap. */
function SureRow({ value, locked, onChange }: { value: Sure | undefined; locked: boolean; onChange: (s: Sure | undefined) => void }) {
  if (locked) return value ? <p className="sure muted small">You said: {SURE.find((s) => s.id === value)!.name.toLowerCase()}</p> : null;
  return <div className="sure" role="group" aria-label="How sure are you?"><span className="muted small">How sure?</span>{SURE.map((s) => <button key={s.id} type="button" aria-pressed={value === s.id} onClick={() => onChange(value === s.id ? undefined : s.id)}>{s.name}</button>)}</div>;
}

/* ---------- around a timed section ---------- */

function Ready({ run }: { run: Run }) {
  const { set, busy, trouble, start } = run, s = set.section!;
  const [, go] = useLocation();
  const { state } = useApp();
  useScreen({ line: `A timed ${s.name}, not started`, label: s.name, bare: true, set_id: set.id });
  useEffect(() => { document.title = set.title; }, [set.title]);
  const per = s.seconds / Math.max(1, set.cards.length), extra = state.settings.time_factor;
  return (
    <div className="page gate">
      <header className="page-head"><h1>{set.title}</h1><p className="num">{count(set.cards.length, 'question')}, {minutes(s.seconds)}. About {clock(per)} each on average{extra > 1 ? `, with your extra time` : ''}.</p></header>
      {s.real && realOf(s.real, set.cards.length).map((x) => <p key={x}>{x}</p>)}
      <p>The clock runs until time is up, even if you leave. {!page && 'The tutor is off. '}When it ends you can go over your answers once more before you see the key.</p>
      {trouble && <Problem error={trouble} />}
      <div className="actions"><Button look="primary" disabled={busy} onClick={start}>Start the clock</Button><Button look="ghost" onClick={() => { void api.closeSet(set.id).catch(() => {}).then(() => go('/practice')); }}>Not now</Button></div>
    </div>
  );
}

/** Before a section ends: what is blank or flagged. After time: only the way on. */
function Before({ run, over, busy, error, onBack, onDone }: { run: Run; over: boolean; busy: boolean; error: unknown; onBack: (pos?: number) => void; onDone: (blind: boolean) => void }) {
  const { set, left } = run, blank = set.cards.filter((c) => c.given === null).length, flagged = set.cards.filter((c) => c.flagged).length, n = set.cards.length;
  useScreen({ line: `A timed ${set.section!.name} is ending. The tutor is off.`, label: set.section!.name, bare: true, set_id: set.id, chat_off: 'Off during a timed section' });
  return (
    <div className="page gate">
      <header className="page-head"><h1>{over ? 'Time' : 'Finish the section?'}</h1><p className="num">{n - blank} of {n} answered{flagged ? `, ${flagged} flagged` : ''}{over ? '' : `. ${clock(Math.ceil(left ?? 0))} left`}.</p></header>
      {!over && <div className="pl-all"><Numbers run={run} onGo={() => onBack()} /></div>}
      <p>Blind review: answer again with no clock, before you see the key. It shows whether you ran short of time or did not know it.</p>
      {error !== undefined && <Problem error={error} />}
      <div className="actions"><Button look="primary" disabled={busy} onClick={() => onDone(true)}>{over ? 'Start blind review' : 'Finish, then blind review'}</Button><Button disabled={busy} onClick={() => onDone(false)}>See the result now</Button>{!over && <Button look="ghost" onClick={() => onBack()}>Keep working</Button>}</div>
    </div>
  );
}
