/* A made-up tutor for building the page. It answers slowly enough to watch and touches nothing. */
import type { ChatApi, Ev, NewThread, StoredEv, Thread } from '../../chatkit';

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
let n = 0;
const id = (p: string) => `${p}-${++n}`;
interface Room { thread: Thread; log: StoredEv[]; ears: Set<(e: StoredEv) => void>; stop: boolean }
const rooms = new Map<string, Room>();
const get = (t: string): Room => rooms.get(t) ?? (() => { throw new Error('That chat is not here any more.'); })();
const emit = (r: Room, ev: Ev) => {
  const e = { seq: (r.log.at(-1)?.seq ?? 0) + 1, ev };
  r.log.push(e);
  r.thread = { ...r.thread, updated: new Date().toISOString(), ...(ev.t === 'title' && { title: ev.text }) };
  r.ears.forEach((f) => f(e));
};
const open = (t: NewThread & { id?: string; updated?: string }, log: Ev[] = []): Room => {
  const r: Room = { thread: { status: 'idle', ...t, id: t.id ?? id('t'), title: t.title ?? 'New chat', updated: t.updated ?? new Date().toISOString() }, log: log.map((ev, i) => ({ seq: i + 1, ev })), ears: new Set(), stop: false };
  rooms.set(r.thread.id, r);
  return r;
};
async function reply(r: Room, text: string) {
  r.stop = false;
  r.thread = { ...r.thread, status: 'running' };
  await wait(300);
  emit(r, { t: 'turn', id: id('turn'), thread: r.thread.id, provider: r.thread.provider, model: r.thread.model });
  if (r.thread.title === 'New chat') emit(r, { t: 'title', text: text.slice(0, 40) });
  const say = async (words: string) => { const p = id('x'); for (let i = 0; i < words.length && !r.stop; i += 6) { emit(r, { t: 'text', id: p, delta: words.slice(i, i + 6) }); await wait(16); } };
  if (/quiz/i.test(text)) {
    await say('One on a word you missed.\n');
    emit(r, { t: 'show', id: id('f'), spec: { kind: 'question', question: { stem: 'Which word is closest to **terse**?', choices: [{ id: 'A', text: 'curt' }, { id: 'B', text: 'ornate' }], key: 'A' } } });
  } else if (/question|like/i.test(text)) {
    const o = id('o');
    emit(r, { t: 'tool', id: o, name: 'search', label: 'Looked for new Algebra questions', state: 'running' });
    await wait(500);
    emit(r, { t: 'tool', id: o, name: 'search', label: 'Looked for new Algebra questions', state: 'ok', output: { found: 33 }, ms: 480 });
    await say('Here is one you have not seen.\n');
    if (!r.stop) emit(r, { t: 'show', id: id('f'), spec: { kind: 'question', question_id: 'demo-qc' } });
  } else {
    const k = id('k');
    emit(r, { t: 'think', id: k, delta: 'The square can come from a negative number too.' });
    await wait(500);
    emit(r, { t: 'think', id: k, done: true, ms: 1200 });
    await say('If $x^2 = 9$, then $x = 3$ **or** $x = -3$. Which of those did you check?\n');
    if (!r.stop) emit(r, { t: 'show', id: id('f'), title: 'Both squares are 9', spec: { kind: 'numberline', min: -5, max: 5, points: [{ at: -3, label: '-3' }, { at: 3, label: '3' }] } as never });
  }
  emit(r, { t: 'usage', prompt: 1180, cached: 900, output: 60 });
  r.thread = { ...r.thread, status: 'idle' };
  emit(r, { t: 'end', why: r.stop ? 'stopped' : 'done' });
}
open({ id: 'demo-chat', title: 'When squares hide a negative', provider: 'claude', model: 'sonnet', updated: new Date(Date.now() - 864e5).toISOString() }, [
  { t: 'user', id: 'u0', text: 'Why is it D and not C?' }, { t: 'turn', id: 'turn0', thread: 'demo-chat', provider: 'claude', model: 'sonnet' },
  { t: 'tool', id: 'o0', name: 'read', label: 'Read the question', state: 'ok', output: 'x squared is 9', ms: 120 },
  { t: 'text', id: 'x0', delta: 'Try $x = -3$. Its square is 9 as well, so Quantity A can be smaller.' }, { t: 'end', why: 'done' },
]);

export const chat: ChatApi = {
  providers: async () => [
    { id: 'claude', name: 'Claude Code', installed: true, signed_in: true, default: 'sonnet', note: 'Runs on your Claude plan. This chat is saved here, not in the Claude app.', models: [{ id: 'sonnet', name: 'Sonnet', efforts: ['low', 'medium', 'high'], default_effort: 'medium' }, { id: 'opus', name: 'Opus', efforts: ['low', 'medium', 'high'], default_effort: 'medium' }] },
    { id: 'codex', name: 'Codex', installed: true, signed_in: true, note: 'Runs on your ChatGPT plan.', models: [{ id: 'gpt', name: 'GPT', efforts: ['low', 'medium', 'high'], default_effort: 'medium' }] },
    { id: 'agy', name: 'Antigravity', installed: false, signed_in: false, fix: 'Install it, then run agy once.', models: [] },
  ],
  threads: async () => [...rooms.values()].map((r) => r.thread),
  thread: async (t) => { const r = get(t); return { thread: r.thread, events: [...r.log] }; },
  create: async (t) => open(t).thread,
  patch: async (t, p) => (get(t).thread = { ...get(t).thread, ...p }),
  send: async (t, m) => { const r = get(t); emit(r, { t: 'user', id: m.message_id, text: m.text }); void reply(r, m.text); },
  stop: async (t) => { get(t).stop = true; },
  answer: async () => {},
  retry: async (t) => { const r = get(t); const turn = [...r.log].reverse().find((e) => e.ev.t === 'turn')?.ev, user = [...r.log].reverse().find((e) => e.ev.t === 'user')?.ev; if (turn?.t === 'turn' && user?.t === 'user') { emit(r, { t: 'rewind', id: turn.id }); void reply(r, user.text); } },
  edit: async (t, m, text) => { const r = get(t); emit(r, { t: 'rewind', id: m }); emit(r, { t: 'user', id: id('u'), text }); void reply(r, text); },
  events: (t, after, on) => { const r = rooms.get(t); if (!r) return () => {}; const ear = (e: StoredEv) => on.event(e); on.state('live'); r.log.filter((e) => e.seq > after).forEach(ear); r.ears.add(ear); return () => { r.ears.delete(ear); }; },
  upload: async (f) => ({ id: id('a'), name: f.name, type: f.type, size: f.size }),
  skills: async () => [],
  sent: async () => ({ prompt: 1180, cached: 900, parts: [{ name: 'Instructions', text: 'You are a tutor. Answer the words the student wrote.', tokens: 190 }, { name: 'On screen', text: 'Today: what to do next', tokens: 6 }] }),
};
