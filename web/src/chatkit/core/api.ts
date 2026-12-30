/* How the page talks to a server. httpApi is the shared HTTP and SSE contract; any object of this shape works. */
import type { AskValue, Attachment, Ev, NewThread, Provider, Sent, Skill, StoredEv, Thread, ThreadPatch } from '../types';

export type Connection = 'live' | 'connecting' | 'offline';

export interface ChatApi {
  providers(): Promise<Provider[]>;
  threads(): Promise<Thread[]>;
  thread(id: string): Promise<{ thread: Thread; events: StoredEv[] }>;
  create(t: NewThread): Promise<Thread>;
  patch(id: string, p: ThreadPatch): Promise<Thread>;
  send(id: string, m: { text: string; attachments: string[]; screen?: string; message_id: string }): Promise<void>;
  stop(id: string): Promise<void>;
  answer(id: string, askId: string, value: AskValue): Promise<void>;
  retry(id: string): Promise<{ thread?: string } | void>;
  edit(id: string, messageId: string, text: string): Promise<{ thread?: string } | void>;
  events(id: string, after: number, on: { event(e: StoredEv): void; state(s: Connection): void }): () => void;
  upload?(file: File): Promise<Attachment>;
  skills?(): Promise<Skill[]>;
  sent?(id: string, turnId: string): Promise<Sent>;
  watch?(on: (threads: Thread[]) => void): () => void;
}

/** An error the server explained. `fix` says what to do next. */
export class ChatError extends Error {
  constructor(message: string, public fix?: string, public status?: number) { super(message); }
}

/** A browser gives one local server six connections for all tabs together. So the thread list has one stream per browser,
 *  shared by its tabs, and a tab in the background lets go of its chat and picks it up where it was. `pauseHidden: false` keeps a hidden tab's chat live. */
export function httpApi(base: string, init?: { headers?: Record<string, string>; pauseHidden?: boolean; /** For streams, which cannot carry headers: "record=own". Read each time one opens. */ query?: () => string }): ChatApi {
  const pause = init?.pauseHidden ?? true;
  const stream = (path: string) => { const q = init?.query?.(); return url(path) + (q ? `?${q}` : ''); };
  const url = (path: string) => base.replace(/\/$/, '') + path;
  const at = (id: string, rest = '') => `/threads/${encodeURIComponent(id)}${rest}`;

  async function call<T>(method: string, path: string, body?: unknown, raw?: { data: File; name: string }): Promise<T> {
    let r: Response;
    try {
      r = await fetch(url(path), {
        method,
        headers: {
          ...(raw ? { 'Content-Type': raw.data.type || 'application/octet-stream', 'X-Filename': encodeURIComponent(raw.name) } : body !== undefined ? { 'Content-Type': 'application/json' } : {}),
          ...init?.headers,
        },
        ...(raw ? { body: raw.data } : body !== undefined ? { body: JSON.stringify(body) } : {}),
      });
    } catch {
      throw new ChatError('The app is not answering.', 'Check that it is still running, then try again.');
    }
    const text = await r.text();
    let data: unknown;
    try { data = text ? JSON.parse(text) : undefined; } catch { data = undefined; }
    if (!r.ok) {
      const e = (data as { error?: unknown } | undefined)?.error;
      if (e && typeof e === 'object') throw new ChatError(String((e as { message?: unknown }).message ?? r.statusText), (e as { fix?: string }).fix, r.status);
      throw new ChatError(typeof e === 'string' ? e : `The app answered with an error (${r.status}).`, undefined, r.status);
    }
    return data as T;
  }

  const list = <T>(key: string) => (d: unknown): T[] => (Array.isArray(d) ? d : ((d as Record<string, T[]> | undefined)?.[key] ?? []));

  return {
    providers: () => call('GET', '/providers').then(list<Provider>('providers')),
    threads: () => call('GET', '/threads').then(list<Thread>('threads')),
    thread: (id) => call('GET', at(id)),
    create: (t) => call('POST', '/threads', t),
    patch: (id, p) => call('PATCH', at(id), p),
    send: (id, m) => call('POST', at(id, '/send'), m),
    stop: (id) => call('POST', at(id, '/stop'), {}),
    answer: (id, ask_id, value) => call('POST', at(id, '/answer'), { ask_id, value }),
    retry: (id) => call('POST', at(id, '/retry'), {}),
    edit: (id, message_id, text) => call('POST', at(id, '/edit'), { message_id, text }),
    upload: (file) => call('POST', '/attachments', undefined, { data: file, name: file.name }),
    skills: () => call('GET', '/skills').then(list<Skill>('skills')).catch((e) => { if (e instanceof ChatError && e.status === 404) return []; throw e; }),
    sent: (id, turn) => call('GET', at(id, `/sent/${encodeURIComponent(turn)}`)),
    events: (id, after, on) => listen(stream(at(id, '/events')), after, (seq, data) => on.event({ seq, ev: data as Ev }), on.state, pause),
    watch: (on) => shared(stream('/events'), (data) => on(list<Thread>('threads')(data))),
  };
}

/** One stream for every tab. The tab that holds the lock listens and tells the others; when it goes, the next one takes over. */
function shared(url: string, on: (data: unknown) => void): () => void {
  if (typeof BroadcastChannel === 'undefined' || !navigator.locks) return listen(url, null, (_s, d) => on(d), () => {}, true);
  const name = `chatkit ${url}`, all = new BroadcastChannel(name);
  all.onmessage = (m) => on(m.data);
  let quit: AbortController | null = null;
  const lead = () => {
    const mine = quit = new AbortController();
    navigator.locks.request(name, { signal: mine.signal }, () => new Promise<void>((done) => {
      if (mine.signal.aborted) return done();
      const stop = listen(url, null, (_s, d) => { on(d); all.postMessage(d); }, () => {});
      mine.signal.addEventListener('abort', () => { stop(); done(); });
    })).catch(() => {});
  };
  const leave = () => quit?.abort(), back = (e: PageTransitionEvent) => { if (e.persisted) lead(); };
  lead();
  window.addEventListener('pagehide', leave);
  window.addEventListener('pageshow', back);
  return () => { leave(); all.close(); window.removeEventListener('pagehide', leave); window.removeEventListener('pageshow', back); };
}

/** EventSource with our own reconnect: it resumes from the last event even when the browser gave up. */
function listen(url: string, after: number | null, onData: (seq: number, data: unknown) => void, onState: (s: Connection) => void, pauseHidden = false): () => void {
  let es: EventSource | null = null, last = after, tries = 0, opened = false, closed = false, paused = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const connect = () => {
    if (closed || paused) return;
    clearTimeout(timer);
    onState('connecting');
    es = new EventSource(last === null ? url : `${url}${url.includes('?') ? '&' : '?'}after=${last}`);
    es.onopen = () => { tries = 0; opened = true; onState('live'); };
    es.onmessage = (m) => {
      let data: unknown;
      try { data = JSON.parse(m.data); } catch { return; }
      const seq = Number(m.lastEventId);
      if (last !== null && Number.isFinite(seq) && m.lastEventId !== '') last = Math.max(last, seq);
      onData(last === null ? 0 : seq, data);
    };
    es.onerror = () => {
      es?.close();
      tries++;
      if (last === null && !opened && tries > 1) return; // an optional stream the server does not have
      onState(tries > 2 ? 'offline' : 'connecting');
      timer = setTimeout(connect, Math.min(500 * 2 ** (tries - 1), 10_000));
    };
  };
  // A page the browser keeps for the Back button would hold its connection for ever, so it always lets go.
  const pause = () => { if (paused || closed) return; paused = true; clearTimeout(timer); es?.close(); };
  const wake = () => { if (closed) return; if (paused || es?.readyState === 2) { paused = false; tries = 0; connect(); } };
  const look = () => (document.visibilityState === 'hidden' ? pauseHidden && pause() : wake());
  if (pauseHidden && document.visibilityState === 'hidden') paused = true;
  connect();
  window.addEventListener('online', wake);
  window.addEventListener('pagehide', pause);
  window.addEventListener('pageshow', look);
  document.addEventListener('visibilitychange', look);
  return () => {
    closed = true;
    clearTimeout(timer);
    es?.close();
    window.removeEventListener('online', wake);
    window.removeEventListener('pagehide', pause);
    window.removeEventListener('pageshow', look);
    document.removeEventListener('visibilitychange', look);
  };
}

/** Several servers behind one chat, told apart by the start of the thread id. '' is the default and serves new chats. */
export function joinApis(apis: Record<string, ChatApi>): ChatApi {
  const prefixes = Object.keys(apis).sort((a, b) => b.length - a.length);
  const main = apis['']!;
  const of = (id: string) => apis[prefixes.find((p) => id.startsWith(p)) ?? ''] ?? main;
  const all = Object.values(apis);
  const gather = async <T>(f: (a: ChatApi) => Promise<T[]>): Promise<T[]> => {
    const got = await Promise.allSettled(all.map(f));
    if (got.every((g) => g.status === 'rejected')) throw (got[0] as PromiseRejectedResult).reason;
    return got.flatMap((g) => (g.status === 'fulfilled' ? g.value : []));
  };
  return {
    providers: () => main.providers(),
    threads: () => gather((a) => a.threads()),
    thread: (id) => of(id).thread(id),
    create: (t) => main.create(t),
    patch: (id, p) => of(id).patch(id, p),
    send: (id, m) => of(id).send(id, m),
    stop: (id) => of(id).stop(id),
    answer: (id, a, v) => of(id).answer(id, a, v),
    retry: (id) => of(id).retry(id),
    edit: (id, m, t) => of(id).edit(id, m, t),
    events: (id, after, on) => of(id).events(id, after, on),
    ...(main.upload ? { upload: (f: File) => main.upload!(f) } : {}),
    ...(main.skills ? { skills: () => main.skills!() } : {}),
    sent: (id, t) => { const a = of(id); return a.sent ? a.sent(id, t) : Promise.reject(new ChatError('This app does not keep what was sent.')); },
    ...(all.some((a) => a.watch) ? {
      watch: (on: (threads: Thread[]) => void) => {
        const seen = new Map<ChatApi, Thread[]>();
        const push = () => on([...seen.values()].flat());
        const got = (a: ChatApi, t: Thread[]) => { seen.set(a, t); if (seen.size === all.length) push(); };
        const stops = all.map((a) => { // a stream may say nothing until something changes
          a.threads().then((t) => { if (!seen.has(a)) got(a, t); }, () => { if (!seen.has(a)) got(a, []); });
          return a.watch?.((t) => got(a, t)) ?? (() => {});
        });
        return () => stops.forEach((f) => f());
      },
    } : {}),
  };
}
