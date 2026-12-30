/* Events in, messages out. Pure, so a reload replays to exactly the same thread. */
import type { AskOption, AssistantMessage, Ev, Message, Part, StoredEv, Usage, UserMessage } from '../types';

export interface ThreadState {
  /** The highest event applied. Reconnect from here. */
  seq: number;
  log: StoredEv[];
  messages: Message[];
  running: boolean;
  usage: Usage | null;
  title: string | null;
}

export const emptyState: ThreadState = { seq: -1, log: [], messages: [], running: false, usage: null, title: null };

/** What the running reply waits for, if anything. */
export function openAsk(messages: Message[]): Extract<Part, { type: 'ask' }> | undefined {
  const m = messages.findLast((x) => x.role === 'assistant');
  return m?.role === 'assistant' ? m.parts.findLast((p): p is Extract<Part, { type: 'ask' }> => p.type === 'ask' && p.answer === undefined && !p.closed) : undefined;
}

export function replay(events: StoredEv[]): ThreadState {
  return applyAll(emptyState, events);
}

export function applyAll(state: ThreadState, events: StoredEv[]): ThreadState {
  let s = state;
  let run: StoredEv[] = [];   // in-order events, added to the log in one go
  const flush = () => { if (run.length) { s = { ...s, log: s.log.concat(run) }; run = []; } };
  for (const e of events) {
    if (e.seq > s.seq) {
      s = { ...fold(s, e.ev), seq: e.seq };
      run.push(e);
    } else {
      flush();
      s = apply(s, e);
    }
  }
  flush();
  return s;
}

/** Repeats are dropped. A late event is put in its place and the thread is built again. */
export function apply(state: ThreadState, e: StoredEv): ThreadState {
  if (e.seq > state.seq) return { ...fold(state, e.ev), seq: e.seq, log: [...state.log, e] };
  const at = lowerBound(state.log, e.seq);
  if (state.log[at]?.seq === e.seq) return state;
  const pending = state.messages.filter((m) => m.role === 'user' && m.pending);
  const next = replay([...state.log.slice(0, at), e, ...state.log.slice(at)]);
  return { ...next, messages: [...next.messages, ...pending.filter((p) => !next.messages.some((m) => m.id === p.id))] };
}

function lowerBound(log: StoredEv[], seq: number): number {
  let lo = 0, hi = log.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (log[mid]!.seq < seq) lo = mid + 1; else hi = mid;
  }
  return lo;
}

/** Shows what the person sent before the server confirms it. The stored `user` event with the same id replaces it. */
export function addPending(state: ThreadState, m: UserMessage): ThreadState {
  return { ...state, messages: [...state.messages, { ...m, pending: true }] };
}

export function dropPending(state: ThreadState, id: string): ThreadState {
  return { ...state, messages: state.messages.filter((m) => !(m.role === 'user' && m.pending && m.id === id)) };
}

function fold(s: ThreadState, ev: Ev): ThreadState {
  switch (ev.t) {
    case 'user': {
      const m: UserMessage = { role: 'user', id: ev.id, text: ev.text, attachments: ev.attachments ?? [], ...(ev.at ? { at: ev.at } : {}) };
      const i = s.messages.findIndex((x) => x.id === ev.id);
      if (i >= 0) return { ...s, messages: s.messages.map((x, j) => (j === i ? m : x)) };
      return { ...s, messages: [...s.messages, m] };
    }
    case 'turn': {
      if (s.messages.some((m) => m.id === ev.id)) return s;
      const m: AssistantMessage = { role: 'assistant', id: ev.id, provider: ev.provider, model: ev.model, parts: [], status: 'running', ...(ev.at ? { at: ev.at } : {}) };
      // A turn that starts while another is open means the first never got its `end`.
      return { ...s, running: true, messages: [...s.messages.map((x) => (x.role === 'assistant' && x.status === 'running' ? close(x, 'stopped') : x)), m] };
    }
    case 'rewind': {
      const i = s.messages.findIndex((m) => m.id === ev.id);
      return i < 0 ? s : { ...s, running: false, messages: s.messages.slice(0, i) };
    }
    case 'title':
      return { ...s, title: ev.text };
    case 'usage': {
      const usage: Usage = { prompt: ev.prompt, cached: ev.cached, output: ev.output, ...(ev.window ? { window: ev.window } : {}) };
      return { ...withTurn(s, (m) => ({ ...m, usage })), usage };
    }
    case 'end':
      return { ...withTurn(s, (m) => ({ ...close(m, ev.why), ...(ev.error ? { error: ev.error } : {}) })), running: false };
    case 'think':
      return withPart(s, ev.id, 'think', (p, turn) => {
        const was = p?.type === 'think' ? p : null;
        const done = ev.done ?? was?.done ?? turn.status !== 'running';
        const ms = ev.ms ?? was?.ms;
        return { type: 'think', id: p?.id ?? ev.id, text: (was?.text ?? '') + (ev.delta ?? ''), done, ...(ms != null ? { ms } : {}) };
      });
    case 'text':
      return withPart(s, ev.id, 'text', (p) => ({ type: 'text', id: p?.id ?? ev.id, text: (p?.type === 'text' ? p.text : '') + ev.delta }));
    case 'tool':
      return withPart(s, ev.id, 'tool', (p, turn) => {
        const was = p?.type === 'tool' ? p : null;
        const settled = was && was.state !== 'running' && was.state !== 'stopped';
        const state = ev.state === 'running' && settled ? was.state : ev.state === 'running' && turn.status !== 'running' ? 'stopped' : ev.state;
        const ms = ev.ms ?? was?.ms;
        return {
          type: 'tool', id: p?.id ?? ev.id, name: ev.name || was?.name || '', label: ev.label || was?.label || ev.name, state,
          input: ev.input ?? was?.input, output: ev.output ?? was?.output, ...(ms != null ? { ms } : {}),
        };
      });
    case 'show':
      return withPart(s, ev.id, 'show', (p) => ({ type: 'show', id: p?.id ?? ev.id, spec: ev.spec, ...(ev.title ? { title: ev.title } : {}) }));
    case 'ask':
      return withPart(s, ev.id, 'ask', (p, turn) => {
        const was = p?.type === 'ask' ? p : null;
        const options = (ev.options ?? (ev.kind === 'approve' ? [{ id: 'yes', label: 'Allow' }, { id: 'no', label: 'Not now' }] : [])).map(option);
        return {
          type: 'ask', id: p?.id ?? ev.id, kind: ev.kind, title: ev.title, options, multi: ev.multi ?? false,
          free: ev.free ?? (ev.kind === 'question'), ...(ev.detail ? { detail: ev.detail } : {}),
          ...(was?.answer !== undefined ? { answer: was.answer } : {}), ...(turn.status !== 'running' ? { closed: true } : {}),
        };
      });
    case 'answered': {
      // The ask may sit in an earlier turn, or not have arrived yet.
      const messages = s.messages.map((m) => (m.role === 'assistant' && m.parts.some((p) => p.type === 'ask' && p.id === ev.id)
        ? { ...m, parts: m.parts.map((p) => (p.type === 'ask' && p.id === ev.id ? { ...p, answer: ev.value } : p)) } : m));
      return { ...s, messages };
    }
    default:
      return s; // an event from a newer server
  }
}

const option = (o: AskOption) => (typeof o === 'string' ? { id: o, label: o } : o);

function close(m: AssistantMessage, why: 'done' | 'stopped' | 'error'): AssistantMessage {
  return {
    ...m,
    status: why,
    parts: m.parts.map((p): Part =>
      p.type === 'think' && !p.done ? { ...p, done: true }
      : p.type === 'tool' && p.state === 'running' ? { ...p, state: 'stopped' }
      : p.type === 'ask' && p.answer === undefined ? { ...p, closed: true } : p),
  };
}

function lastTurn(s: ThreadState): number {
  for (let i = s.messages.length - 1; i >= 0; i--) if (s.messages[i]!.role === 'assistant') return i;
  return -1;
}

function withTurn(s: ThreadState, f: (m: AssistantMessage) => AssistantMessage): ThreadState {
  const i = lastTurn(s);
  if (i < 0) return s;
  const messages = s.messages.slice();
  messages[i] = f(messages[i] as AssistantMessage);
  return { ...s, messages };
}

/** Finds the part this event belongs to. A server that reuses one text id around a tool gets a new block after it. */
function withPart(s: ThreadState, id: string, type: Part['type'], f: (p: Part | undefined, turn: AssistantMessage) => Part): ThreadState {
  if (lastTurn(s) < 0) return s;
  return withTurn(s, (m) => {
    const flow = type === 'text' || type === 'think';
    let i = -1;
    for (let j = m.parts.length - 1; j >= 0; j--) {
      const p = m.parts[j]!;
      if (p.type === type && (p.id === id || p.id.startsWith(`${id}~`))) { i = j; break; }
    }
    if (i >= 0 && flow && i < m.parts.length - 1 && m.status === 'running' && id === m.id) i = -1;
    if (i >= 0) {
      const parts = m.parts.slice();
      parts[i] = f(parts[i], m);
      return { ...m, parts };
    }
    const taken = m.parts.filter((p) => p.type === type && (p.id === id || p.id.startsWith(`${id}~`))).length;
    // Reasoning is over once something else begins.
    const before = m.parts.map((p): Part => (p.type === 'think' && !p.done && type !== 'think' ? { ...p, done: true } : p));
    return { ...m, parts: [...before, { ...f(undefined, m), id: taken ? `${id}~${taken}` : id }] };
  });
}

/** Plain text of a reply, for copy. */
export function plain(m: Message): string {
  return m.role === 'user' ? m.text : m.parts.flatMap((p) => (p.type === 'text' ? [p.text] : [])).join('\n\n');
}
