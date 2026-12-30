/* One set being worked on: where they are, what is saved, the clock. The page draws it; this decides. */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, ApiError, once } from '../../api/client';
import type { Card, Given, PracticeSet, SendAnswer } from '../../api/types';

/** untimed: each answer is checked at once. timed: the clock runs, no keys. blind: again without the clock, still no keys. back: a finished set. */
export type Mode = 'untimed' | 'timed' | 'blind' | 'back';
export const modeOf = (s: PracticeSet): Mode => (s.closed_at || s.section?.state === 'done' ? 'back' : s.section ? (s.section.state === 'blind' ? 'blind' : 'timed') : 'untimed');
/** Nothing more to do on this card. */
export const settled = (c: Card, mode: Mode): boolean => mode === 'back' || (mode === 'untimed' && (c.state === 'answered' || !!c.reveal));
/** The answer on screen. In blind review the first one stands until they change it. */
export const shownGiven = (c: Card, mode: Mode): Given | null => (mode === 'blind' && c.blind_given !== undefined ? c.blind_given : c.given);
/** The next card to do after `from`, round to the start. -1 when all are done. */
export const nextOpen = (cards: Card[], from: number, mode: Mode): number => {
  for (let k = 1; k <= cards.length; k++) { const i = (from + k) % cards.length; if (!settled(cards[i]!, mode)) return i; }
  return -1;
};

const RETRY = 2500;
/** Sends the newest version of each thing in order, and keeps trying while the server is away. */
export function saver(onTrouble: (e: ApiError | null) => void, wait = RETRY) {
  const jobs = new Map<string, () => Promise<unknown>>();
  let busy = false;
  const pump = async () => {
    if (busy) return;
    busy = true;
    while (jobs.size) {
      const [key, job] = jobs.entries().next().value!;
      try {
        await job();
        if (jobs.get(key) === job) jobs.delete(key);
        onTrouble(null);
      } catch (e) {
        const err = e instanceof ApiError ? e : new ApiError(0, 'Not saved yet.');
        onTrouble(err);
        if (err.status >= 400 && err.status < 500) { if (jobs.get(key) === job) jobs.delete(key); } else await new Promise((r) => setTimeout(r, wait));
      }
    }
    busy = false;
  };
  return {
    push(key: string, job: () => Promise<unknown>) { jobs.delete(key); jobs.set(key, job); void pump(); },
    /** Nothing waiting to go out. */
    idle: () => !jobs.size && !busy,
    async flush(ms = 6000) { for (const end = Date.now() + ms; (jobs.size || busy) && Date.now() < end; ) await new Promise((r) => setTimeout(r, 30)); return !jobs.size; },
  };
}

/** The set as the server has it, plus what only this tab holds: an answer not checked yet. Another tab may have moved it on. */
export const merge = (mine: PracticeSet, theirs: PracticeSet): PracticeSet => ({
  ...theirs,
  cards: theirs.cards.map((c, i) => {
    const was = mine.cards[i];
    return !theirs.section && c.state !== 'answered' && !c.reveal && c.given === null && was && !was.reveal ? { ...c, given: was.given, seconds: Math.max(c.seconds, was.seconds) } : c;
  }),
});

export type Sure = NonNullable<SendAnswer['confidence']>;
export interface Run {
  set: PracticeSet;
  mode: Mode;
  at: number;
  card: Card;
  given: Given | null;
  /** Checking, or finishing. */
  busy: boolean;
  trouble: ApiError | null;
  /** Seconds left in the section. Null without a clock. */
  left: number | null;
  /** Seconds on this card so far. */
  spent: () => number;
  sure: Sure | undefined;
  setSure: (s: Sure | undefined) => void;
  go: (pos: number) => void;
  answer: (g: Given | null) => void;
  patch: (b: Partial<Pick<Card, 'flagged' | 'struck' | 'marks'>>, pos?: number) => void;
  check: () => Promise<void>;
  giveUp: () => Promise<void>;
  start: () => Promise<void>;
  finish: (blind: boolean) => Promise<PracticeSet>;
}

export function useRun(first: PracticeSet, startAt: number): Run {
  const [set, setSet] = useState(first);
  const [at, setAt] = useState(startAt);
  const [busy, setBusy] = useState(false);
  const [trouble, setTrouble] = useState<ApiError | null>(null);
  const [sures, setSures] = useState<Record<number, Sure | undefined>>({});
  const [, tick] = useState(0);
  const live = useRef({ set, at });
  live.current = { set, at };
  const save = useMemo(() => saver(setTrouble), []);
  const mode = modeOf(set), card = set.cards[at]!;
  const skew = useRef(0), since = useRef(Date.now()), tries = useRef<Record<number, string>>({});

  const edits = useRef(0), touched = useRef(new Set<number>());
  const edit = useCallback((pos: number, b: Partial<Card>) => {
    edits.current++;
    const s = live.current.set, next = { ...s, cards: s.cards.map((c) => (c.pos === pos ? { ...c, ...b } : c)) };
    live.current = { ...live.current, set: next };
    setSet(next);
  }, []);
  const take = useCallback((s: PracticeSet) => { live.current = { ...live.current, set: s }; if (s.section) skew.current = Date.parse(s.section.now) - Date.now(); setSet(s); }, []);
  useEffect(() => { if (first.section) skew.current = Date.parse(first.section.now) - Date.now(); }, [first]);

  /** Time on the card counts while it is on screen. A section's clock never stops, so neither does its card. */
  const lap = useCallback((): number => {
    const { set: s, at: i } = live.current, c = s.cards[i]!, m = modeOf(s), now = Date.now();
    const d = settled(c, m) || m === 'blind' ? 0 : (now - since.current) / 1000;
    since.current = now;
    const seconds = Math.round((c.seconds + d) * 10) / 10;
    if (d) edit(c.pos, { seconds });
    return seconds;
  }, [edit]);
  useEffect(() => {
    let away = 0;
    const seen = () => { if (document.hidden) away = Date.now(); else if (away) { if (modeOf(live.current.set) === 'untimed') since.current += Date.now() - away; away = 0; } };
    document.addEventListener('visibilitychange', seen);
    return () => document.removeEventListener('visibilitychange', seen);
  }, []);

  /** Time alone, never the answer: another tab may hold a newer one. */
  const time = useCallback((pos: number, seconds: number) => {
    const b: SendAnswer = { pos, seconds: Math.round(seconds), request: once() };
    save.push(`time:${pos}`, () => api.answer(live.current.set.id, b));
  }, [save]);

  /** What this tab knows and the server does not. Untimed: what is picked and how long it took, unchecked, so leaving loses nothing. A section saves its answers as they are given, so there only the time since then. */
  const keep = useCallback(() => {
    const { set: s, at: i } = live.current, c = s.cards[i]!;
    if (modeOf(s) === 'timed' && s.section?.state === 'running') { if (Date.now() - since.current > 500) time(c.pos, lap()); return; }
    if (modeOf(s) !== 'untimed' || settled(c, 'untimed')) return;
    const seconds = Math.round(lap());
    save.push(`draft:${c.pos}`, () => api.card(s.id, c.pos, { ...(touched.current.has(c.pos) && { given: live.current.set.cards[c.pos]!.given }), seconds }));      // only what this tab changed
  }, [lap, save, time]);
  useEffect(() => {
    const away = () => { if (document.hidden) keep(); };
    document.addEventListener('visibilitychange', away); addEventListener('pagehide', keep);
    return () => { document.removeEventListener('visibilitychange', away); removeEventListener('pagehide', keep); keep(); };
  }, [keep]);

  // Back in this tab: another one may have answered since.
  useEffect(() => {
    let on = true, busy = false;
    const sync = async () => {
      if (document.hidden || busy || modeOf(live.current.set) === 'back' || live.current.set.section?.state === 'ready') return;
      busy = true;
      try {
        for (let k = 0; k < 3 && on; k++) {
          if (!save.idle() && !(await save.flush())) return;
          const n = edits.current, s = await api.set(live.current.set.id);
          if (on && n === edits.current && save.idle()) { take(merge(live.current.set, s)); return; }
        }
      } catch { /* the next save says so */ } finally { busy = false; }
    };
    document.addEventListener('visibilitychange', sync); addEventListener('focus', sync);
    return () => { on = false; document.removeEventListener('visibilitychange', sync); removeEventListener('focus', sync); };
  }, [save, take]);

  // On screen for a second: from then it is not new.
  useEffect(() => {
    if (mode === 'back' || set.section?.state === 'ready' || card.state !== 'waiting') return;
    const t = setTimeout(() => { save.push(`shown:${card.pos}`, () => api.shown(set.id, card.pos)); edit(card.pos, live.current.set.cards[card.pos]!.state === 'waiting' ? { state: 'shown' } : {}); }, 1000);
    return () => clearTimeout(t);
  }, [mode, set.id, set.section?.state, card.pos, card.state, save, edit]);

  const deadline = mode === 'timed' && set.section?.state === 'running' ? Date.parse(set.section.deadline_at!) : null;
  useEffect(() => { if (deadline === null) return; const t = setInterval(() => tick((n) => n + 1), 250); return () => clearInterval(t); }, [deadline]);
  useEffect(() => {                                                  // the last question's time goes in just before the clock runs out: after that the server takes no more
    if (deadline === null) return;
    const t = setTimeout(keep, Math.max(0, deadline - Date.now() - skew.current - 700));
    return () => clearTimeout(t);
  }, [deadline, keep]);
  const left = deadline === null ? null : Math.max(0, (deadline - Date.now() - skew.current) / 1000);

  const send = useCallback((pos: number, g: Given | null, seconds: number) => {
    const b: SendAnswer = { pos, given: g, ...(g === null && { clear: true }), seconds: Math.round(seconds), request: once() };
    save.push(`answer:${pos}`, () => api.answer(live.current.set.id, b));
  }, [save]);
  const go = useCallback((pos: number) => {
    const { set: s, at: i } = live.current;
    if (pos === i || !s.cards[pos]) return;
    keep();                                                          // time spent without a change still counts
    lap();
    since.current = Date.now();
    live.current = { ...live.current, at: pos };
    setAt(pos);
  }, [lap, keep]);
  useEffect(() => {                                                  // a reload comes back to this question, its explanation included
    const u = new URL(location.href);
    u.searchParams.set('q', String(at + 1));
    history.replaceState(history.state, '', u);
  }, [at]);

  const answer = useCallback((g: Given | null) => {
    const { set: s, at: i } = live.current, c = s.cards[i]!, m = modeOf(s);
    if (settled(c, m)) return;
    if (m === 'untimed') { touched.current.add(c.pos); edit(c.pos, { given: g }); return keep(); }
    const seconds = lap();
    edit(c.pos, m === 'blind' ? { blind_given: g } : { given: g });
    send(c.pos, g, seconds);
  }, [edit, keep, lap, send]);

  const patch = useCallback((b: Partial<Pick<Card, 'flagged' | 'struck' | 'marks'>>, pos = live.current.at) => {
    edit(pos, b);
    const { flagged, struck, marks } = live.current.set.cards[pos]!;
    save.push(`card:${pos}`, () => api.card(live.current.set.id, pos, { flagged, struck, marks }));
  }, [edit, save]);

  const slow = async <T,>(work: () => Promise<T>): Promise<T | undefined> => {
    if (busy) return undefined;
    setBusy(true);
    try { const r = await work(); setTrouble(null); return r; } catch (e) { setTrouble(e instanceof ApiError ? e : new ApiError(0, 'That did not work.', 'Try again.')); return undefined; } finally { setBusy(false); }
  };
  const check = async () => { await slow(async () => {
    const seconds = lap(), pos = card.pos, g = live.current.set.cards[at]!.given;
    const r = await api.answer(set.id, { pos, given: g, seconds: Math.round(seconds), confidence: sures[pos], request: (tries.current[pos] ??= once()) });
    edit(pos, { state: 'answered', correct: r.correct, parts: r.parts, reveal: r.reveal, answer_id: r.answer_id, ...(r.given !== undefined && { given: r.given }) });
  }); };
  const giveUp = async () => { await slow(async () => { lap(); const pos = card.pos; edit(pos, { reveal: await api.reveal(set.id, pos), given: null }); }); };
  const start = async () => { await slow(async () => { const section = await api.startSection(set.section!.id); skew.current = Date.parse(section.now) - Date.now(); since.current = Date.now(); live.current = { ...live.current, set: { ...live.current.set, section } }; setSet(live.current.set); }); };
  const finish = async (blind: boolean): Promise<PracticeSet> => {
    if (modeOf(live.current.set) === 'timed') { const seconds = lap(), c = live.current.set.cards[live.current.at]!; if (left) time(c.pos, seconds); }
    await save.flush();
    const s = await api.finishSection(set.section!.id, blind);
    since.current = Date.now();
    take(s);
    return s;
  };
  return {
    set, mode, at, card, given: shownGiven(card, mode), busy, trouble, left,
    spent: () => card.seconds + (settled(card, mode) || document.hidden ? 0 : (Date.now() - since.current) / 1000),
    sure: sures[at], setSure: (s) => setSures((m) => ({ ...m, [at]: s })),
    go, answer, patch, check, giveUp, start, finish,
  };
}
