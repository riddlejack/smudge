/* The tutor when the app runs inside a web page: this browser calls the AI itself, with the student's own key. No server of ours is in between.
   Every one of these companies answers the same kind of request, so there is one loop for all of them. Tools run in the page (tools/browser/bridge.py). */
import { whose } from '../api/client';
import { ChatError, type ChatApi, type Connection } from '../chatkit/core/api';
import type { Ev, NewThread, Provider, StoredEv, Thread } from '../chatkit/types';
import { page } from '../here';

interface Way { id: string; name: string; url: string; models: [string, string][]; get: string; cost: string; headers?: Record<string, string> }
const ROUTER: Way = { id: 'openrouter', name: 'OpenRouter', url: 'https://openrouter.ai/api/v1/chat/completions', get: '', cost: '',
  models: [['z-ai/glm-5.3:free', 'GLM 5.3, free'], ['nvidia/nemotron-3-ultra-550b-a55b:free', 'Nemotron 3 Ultra, free'], ['google/gemma-4-31b-it:free', 'Gemma 4, free'], ['anthropic/claude-sonnet-5.6', 'Claude Sonnet, paid']] };
export const KEYS: Way[] = [
  { id: 'gemini', name: 'Google Gemini', url: 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', models: [['gemini-flash-latest', 'Gemini Flash'], ['gemini-pro-latest', 'Gemini Pro']], get: 'https://aistudio.google.com/apikey', cost: 'Free to start, no card.' },
  { id: 'openai', name: 'OpenAI', url: 'https://api.openai.com/v1/chat/completions', models: [['gpt-6.3-astra', 'GPT-6.3 Astra'], ['gpt-6.2-astra', 'GPT-6.2 Astra']], get: 'https://platform.openai.com/api-keys', cost: 'You pay for what you use. A ChatGPT plan does not cover it.' },
  { id: 'anthropic', name: 'Anthropic Claude', url: 'https://api.anthropic.com/v1/chat/completions', models: [['claude-sonnet-5-6', 'Claude Sonnet 5.6'], ['claude-haiku-5-5', 'Claude Haiku 5.5'], ['claude-opus-5-6', 'Claude Opus 5.6']], get: 'https://console.anthropic.com/settings/keys', cost: 'You pay for what you use. A Claude plan does not cover it.', headers: { 'anthropic-dangerous-direct-browser-access': 'true' } },
];
export const WAYS = [ROUTER, ...KEYS];
const read = <T,>(k: string, or: T): T => { try { return JSON.parse(localStorage.getItem(k) ?? 'null') ?? or; } catch { return or; } };
const write = (k: string, v: unknown) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* a full disk loses the chat, not the answers */ } };
const keys = () => read<Record<string, string>>('tutor-keys', {});
export const dropKey = (id: string) => { const { [id]: _, ...rest } = keys(); write('tutor-keys', rest); };
export const saveKey = async (id: string, key: string) => write('tutor-keys', { ...keys(), [id]: key });

/* ---- OpenRouter: sign in there, come back with a code, swap it for a key of the student's own */
const b64 = (b: ArrayBuffer | Uint8Array) => btoa(String.fromCharCode(...new Uint8Array(b as ArrayBuffer))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
export async function signIn() {
  const v = b64(crypto.getRandomValues(new Uint8Array(48))), state = b64(crypto.getRandomValues(new Uint8Array(12)));
  sessionStorage.setItem('tutor-signin', JSON.stringify({ v, state, at: whose()['X-Record'] === 'sample' ? `/?look=${document.querySelector<HTMLSelectElement>('.sample select')?.value ?? ''}` : location.pathname }));
  const back = `${location.origin}/?tutor=${state}`;
  location.href = `https://openrouter.ai/auth?${new URLSearchParams({ callback_url: back, code_challenge: b64(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(v))), code_challenge_method: 'S256' })}`;
}
export async function arrive() {
  const q = new URLSearchParams(location.search), code = q.get('code'), state = q.get('tutor');
  if (!page || !state) return;
  const was = JSON.parse(sessionStorage.getItem('tutor-signin') ?? 'null') as { v: string; state: string; at: string } | null;
  sessionStorage.removeItem('tutor-signin');
  history.replaceState(null, '', was?.at ?? '/');
  if (!code || was?.state !== state) return;
  const r = await fetch('https://openrouter.ai/api/v1/auth/keys', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code, code_verifier: was.v, code_challenge_method: 'S256' }) }).catch(() => null);
  const key = r?.ok ? ((await r.json()) as { key?: string }).key : undefined;
  if (key) { await saveKey('openrouter', key); sessionStorage.setItem('tutor-open', '1'); }
}

/* ---- Chats, kept in this browser */
interface Msg { role: string; content?: string | null; tool_calls?: Call[]; tool_call_id?: string }
interface Call { id: string; type: 'function'; function: { name: string; arguments: string }; [k: string]: unknown }
interface Room { thread: Thread; log: StoredEv[]; msgs: Msg[]; ears: Set<(e: StoredEv) => void>; off?: AbortController; screen?: string }
const rooms = new Map<string, Room>(), id = (p: string) => p + crypto.randomUUID().slice(0, 12);
for (const r of read<Omit<Room, 'ears'>[]>('tutor-chats', [])) rooms.set(r.thread.id, { ...r, thread: { ...r.thread, status: 'idle' }, ears: new Set() });
const keep = () => write('tutor-chats', [...rooms.values()].sort((a, b) => b.thread.updated.localeCompare(a.thread.updated)).slice(0, 30).map(({ thread, log, msgs, screen }) => ({ thread, log, msgs, screen })));
const get = (t: string) => { const r = rooms.get(t); if (!r) throw new ChatError('That chat is not here any more.'); return r; };
const emit = (r: Room, ev: Ev) => { const e = { seq: (r.log.at(-1)?.seq ?? 0) + 1, ev }; r.log.push(e); r.thread = { ...r.thread, updated: new Date().toISOString(), ...(ev.t === 'title' && { title: ev.text }) }; r.ears.forEach((f) => f(e)); };
const SAYS: Record<string, string> = { screen: 'Looking at your page', search: 'Searching your record', read: 'Reading the question', progress: 'Reading your progress', show: 'Drawing', act: 'Working in the app' };
const local = (o?: RequestInit) => fetch('/api/page/tutor', { ...o, headers: { ...whose() } }).then((r) => r.json());

async function turn(r: Room) {
  const way = WAYS.find((w) => w.id === r.thread.provider) ?? ROUTER, key = keys()[way.id];
  if (!key) throw new ChatError('This AI is not connected.', 'Connect it again.');
  const t = await local() as { system: string; tools: { name: string; description: string; schema: unknown }[]; locked: string | null };
  if (t.locked) throw new ChatError(t.locked);
  const toolset = t.tools.map((x) => ({ type: 'function', function: { name: x.name, description: x.description, parameters: x.schema } }));
  for (let step = 0; step < 14; step++) {
    const res = await fetch(way.url, { method: 'POST', signal: r.off!.signal, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${key}`, ...way.headers },
      body: JSON.stringify({ model: r.thread.model, stream: true, messages: [{ role: 'system', content: t.system }, ...r.msgs], tools: toolset }) });
    if (!res.ok || !res.body) throw await refused(res, way);
    const said = id('x'), calls: Call[] = []; let text = '', buf = '';
    const rd = res.body.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) {
      const { value, done } = await rd.read(); if (done) break;
      buf += value; const lines = buf.split('\n'); buf = lines.pop()!;
      for (const l of lines) {
        if (!l.startsWith('data:') || l.includes('[DONE]')) continue;
        const j = JSON.parse(l.slice(5)) as { error?: { message?: string }; choices?: { delta?: { content?: string; tool_calls?: (Partial<Call> & { index?: number })[] } }[] };
        if (j.error) throw new ChatError(j.error.message ?? 'The AI stopped.', 'Try again, or pick another model.');
        const d = j.choices?.[0]?.delta; if (d?.content) { text += d.content; emit(r, { t: 'text', id: said, delta: d.content }); }
        for (const c of d?.tool_calls ?? []) { const i = c.index ?? calls.length, { index: _, function: f, ...rest } = c; const at = (calls[i] ??= { id: id('c'), type: 'function', function: { name: '', arguments: '' } }); Object.assign(at, Object.fromEntries(Object.entries(rest).filter(([, v]) => v))); at.function.name += f?.name ?? ''; at.function.arguments += f?.arguments ?? ''; }
      }
    }
    const asked = calls.filter(Boolean);
    r.msgs.push({ role: 'assistant', content: text || null, ...(asked.length && { tool_calls: asked }) });
    if (!asked.length) return;
    for (const c of asked) {
      const name = c.function.name, label = SAYS[name] ?? name; let args: Record<string, unknown> = {}; try { args = JSON.parse(c.function.arguments || '{}'); } catch { /* the tool says what is missing */ }
      emit(r, { t: 'tool', id: c.id, name, label, state: 'running' });
      const out = await local({ method: 'POST', body: JSON.stringify({ name, args, thread: r.thread.id, screen: r.screen }) }) as { text: string; failed?: boolean; show?: never };
      emit(r, { t: 'tool', id: c.id, name, label, state: out.failed ? 'failed' : 'ok' });
      if (out.show) emit(r, { t: 'show', id: id('f'), spec: out.show, title: args.title as string | undefined });
      r.msgs.push({ role: 'tool', tool_call_id: c.id, content: out.text });
      if (name === 'act') dispatchEvent(new Event('tutor:acted'));
    }
  }
}
async function refused(res: Response, way: Way) {
  const m = await res.json().then((j) => (Array.isArray(j) ? j[0] : j)?.error?.message as string | undefined, () => undefined);
  if (res.status === 401 || res.status === 403) return new ChatError(`${way.name} did not accept the key.`, 'Connect it again in Settings.', res.status);
  if (res.status === 402) return new ChatError(`Your ${way.name} account is out of credit.`, 'Pick a free model, or add credit there.', 402);
  if (res.status === 429) return new ChatError('That is all the free messages for now, or this model is busy.', 'Pick another model, or wait a minute.', 429);
  return new ChatError(m ?? `${way.name} answered with an error (${res.status}).`, 'Try again, or pick another model.', res.status);
}
function go(r: Room) {
  r.off = new AbortController(); r.thread = { ...r.thread, status: 'running' };
  emit(r, { t: 'turn', id: id('t'), thread: r.thread.id, provider: r.thread.provider, model: r.thread.model });
  void turn(r).then(() => emit(r, { t: 'end', why: 'done' }), (e: Error & { fix?: string }) => emit(r, r.off!.signal.aborted ? { t: 'end', why: 'stopped' } : { t: 'end', why: 'error', error: { message: e.message, fix: e.fix } }))
    .finally(() => { r.thread = { ...r.thread, status: 'idle' }; keep(); });
}
const say = (r: Room, m: { text: string; screen?: string; message_id: string }) => {
  emit(r, { t: 'user', id: m.message_id, text: m.text }); if (r.log.length < 4) emit(r, { t: 'title', text: m.text.slice(0, 60) });
  r.msgs.push({ role: 'user', content: (m.screen && m.screen !== r.screen ? `[On screen: ${m.screen.slice(0, 300)}]\n` : '') + m.text }); r.screen = m.screen ?? r.screen; go(r);
};
export const pageApi: ChatApi = {
  providers: async (): Promise<Provider[]> => { const k = keys(); return WAYS.map((w) => ({ id: w.id, name: w.name, installed: true, signed_in: !!k[w.id], models: w.models.map(([i, n]) => ({ id: i, name: n })), default: w.models[0]?.[0], note: 'Runs on your own account. Chats are kept in this browser.' })).filter((p) => p.models.length); },
  threads: async () => [...rooms.values()].map((r) => r.thread),
  thread: async (t) => { const r = get(t); return { thread: r.thread, events: r.log }; },
  create: async (t: NewThread) => { const r: Room = { thread: { ...t, id: id('p-'), title: t.title ?? 'New chat', status: 'idle', updated: new Date().toISOString() } as Thread, log: [], msgs: [], ears: new Set() }; rooms.set(r.thread.id, r); return r.thread; },
  patch: async (t, p) => { const r = get(t); r.thread = { ...r.thread, ...p } as Thread; keep(); return r.thread; },
  send: async (t, m) => say(get(t), m),
  stop: async (t) => get(t).off?.abort(),
  answer: async () => {},
  retry: async (t) => { const r = get(t); while (r.msgs.length && r.msgs.at(-1)!.role !== 'user') r.msgs.pop(); go(r); },
  edit: async (t, m, text) => { const r = get(t); emit(r, { t: 'rewind', id: m }); const n = r.log.filter((e) => e.ev.t === 'user').findIndex((e) => (e.ev as { id: string }).id === m); let i = -1; r.msgs = r.msgs.filter((x) => { if (x.role === 'user') i++; return i < n; }); say(r, { text, message_id: id('m') }); },
  events: (t, after, on: { event(e: StoredEv): void; state(s: Connection): void }) => { const r = get(t); on.state('live'); r.log.filter((e) => e.seq > after).forEach(on.event); r.ears.add(on.event); return () => { r.ears.delete(on.event); }; },
};
