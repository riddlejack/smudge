/* One chat screen's state: the thread list, the open thread, the queue. No React in here. */
import type { AskValue, Attachment, Message, NewThread, Provider, Sent, Skill, StoredEv, Thread, ThreadPatch, Usage } from '../types';
import { addPending, applyAll, dropPending, emptyState, openAsk, replay, type ThreadState } from './reducer';
import { ChatError, type ChatApi, type Connection } from './api';

export interface Draft { id: string; text: string; attachments: Attachment[]; screen?: string; /** Why it did not go out. */ error?: string }

export interface Choice { provider: string; model: string; effort?: string }

export interface Chat {
  ready: boolean;
  providers: Provider[];
  threads: Thread[];
  skills: Skill[];
  active: string | null;
  thread: Thread | null;
  messages: Message[];
  running: boolean;
  queue: Draft[];
  connection: Connection;
  error: string | null;
  usage: Usage | null;
  /** The open thread is still being read. */
  loading: boolean;
  /** The open thread could not be read. `open` it again to try once more. */
  failed: boolean;
  /** The last "on screen" line this chat was sent. */
  lastScreen: string | null;
  /** Changes when another chat is opened, not when a new chat gets its id. A key for the transcript. */
  view: number;
  /** Provider, model and effort in use, also before the chat exists. */
  choice: Choice;
  skillsOn: string[];

  open(id: string | null): void;
  send(text: string, attachments?: Attachment[], opts?: { screen?: string }): void;
  unqueue(id: string): void;
  /** Send what is waiting now, such as after a stop. */
  flush(): void;
  stop(): void;
  retry(): void;
  /** False when the server refused, so the words can stay in their box. */
  edit(messageId: string, text: string): Promise<boolean>;
  answer(askId: string, value: AskValue): void;
  side(messageId: string, quote?: string): void;
  setModel(c: Choice): void;
  setSkills(ids: string[]): void;
  rename(id: string, title: string): void;
  archive(id: string): void;
  refresh(): void;
  upload?: (file: File) => Promise<Attachment>;
  sent?: (messageId: string) => Promise<Sent>;
  setDefaults(t: Partial<NewThread>): void;
  clearError(): void;
}

type Data = Omit<Chat, { [K in keyof Chat]-?: NonNullable<Chat[K]> extends (...a: never[]) => unknown ? K : never }[keyof Chat]>;

export const uid = () => (typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`);

const words = (e: unknown) => (e instanceof ChatError ? [e.message, e.fix].filter(Boolean).join(' ') : e instanceof Error ? e.message : 'Something went wrong. Try again.');

const nextFrame = (f: () => void) => {
  if (typeof document === 'undefined' || document.hidden || typeof requestAnimationFrame === 'undefined') setTimeout(f, 30);
  else { // a tab hidden before the frame comes never gets one
    let ran = false;
    const once = () => { if (!ran) { ran = true; clearTimeout(late); cancelAnimationFrame(frame); f(); } };
    const late = setTimeout(once, 100), frame = requestAnimationFrame(once);
  }
};

export class ChatStore {
  private listeners = new Set<() => void>();
  private state: ThreadState = emptyState;
  private cache = new Map<string, ThreadState>();
  private queues = new Map<string, Draft[]>();
  private screens = new Map<string, string>();
  private defaults: Partial<NewThread> = {};
  private newSkills: string[] = [];
  private side_of: Thread['side_of'] | undefined;
  private picked: Choice | null = null;
  private unlisten: (() => void) | null = null;
  private inbox: StoredEv[] = [];
  private flushing = false;
  /** Threads with a send on its way, by thread id or `new:<view>`: 'posting' until the server took it, 'sent' until the reply begins. */
  private busy = new Map<string, 'posting' | 'sent'>();
  /** Stop was pressed before the server had the message. */
  private halt = new Set<string>();
  /** Asks of this turn that have their answer on its way. Ids repeat in later turns. */
  private answered = new Set<string>();
  /** Queues that wait for the person, after a stop or an error elsewhere. */
  private held = new Set<string>();
  private checking = new Set<string>();
  private poll: ReturnType<typeof setInterval> | undefined;
  private stopBg: (() => void)[] = [];
  private data: Data = {
    ready: false, providers: [], threads: [], skills: [], active: null, thread: null, messages: [], running: false, queue: [],
    connection: 'connecting', error: null, usage: null, loading: false, failed: false, lastScreen: null, view: 0, choice: { provider: '', model: '' }, skillsOn: [],
  };
  private snap: Chat;

  constructor(private api: ChatApi, private first: string | null = null, private memory = 'chatkit') {
    this.recover();
    this.data.queue = this.queues.get('') ?? [];
    this.snap = this.build();
  }

  // ---- React's side
  subscribe = (f: () => void) => {
    this.listeners.add(f);
    if (this.listeners.size === 1) this.start();
    return () => { this.listeners.delete(f); if (!this.listeners.size) this.end(); };
  };
  get = () => this.snap;

  private actions = {
    open: (id: string | null) => this.open(id),
    send: (text: string, attachments: Attachment[] = [], opts: { screen?: string } = {}) => this.send({ id: uid(), text, attachments, ...opts }),
    unqueue: (id: string) => this.setQueue(this.data.queue.filter((d) => d.id !== id)),
    flush: () => { this.held.delete(this.data.active ?? ''); this.next(true); },
    stop: () => {
      const id = this.data.active, at = this.place();
      if (this.busy.get(at) === 'posting') this.halt.add(at); // there is nothing to stop yet, so it follows the message
      else if (id) this.run(this.api.stop(id));
    },
    retry: () => void this.fork((id) => this.api.retry(id)),
    edit: (m: string, text: string) => this.fork((id) => this.api.edit(id, m, text)),
    answer: (ask: string, value: AskValue) => { const id = this.data.active; if (!id) return; this.answered.add(ask); this.run(this.api.answer(id, ask, value).catch((e) => { this.answered.delete(ask); throw e; })); },
    side: (message_id: string, quote?: string) => this.side(message_id, quote),
    setModel: (c: Choice) => this.setModel(c),
    setSkills: (ids: string[]) => { if (this.data.active) this.patch(this.data.active, { skills: ids }); else { this.newSkills = ids; this.set({}); } },
    rename: (id: string, title: string) => this.patch(id, { title }),
    archive: (id: string) => { this.patch(id, { archived: true }); if (this.data.active === id) this.open(null); },
    refresh: () => this.refresh(false, true),
    setDefaults: (t: Partial<NewThread>) => { this.defaults = t; },
    clearError: () => this.set({ error: null }),
  };

  private build(): Chat {
    const { api } = this;
    return {
      ...this.data, ...this.actions,
      ...(api.upload ? { upload: (f: File) => api.upload!(f) } : {}),
      ...(api.sent ? { sent: (m: string) => api.sent!(this.data.active!, m) } : {}),
    };
  }

  private set(p: Partial<Data>) {
    const d = { ...this.data, ...p };
    d.thread = d.active ? (d.threads.find((t) => t.id === d.active) ?? (this.data.thread?.id === d.active ? this.data.thread : null)) : null;
    d.messages = this.state.messages;
    d.running = this.state.running || this.busy.has(d.active ?? `new:${d.view}`);
    d.lastScreen = this.screens.get(d.active ?? '') ?? null;
    d.usage = this.state.usage;
    d.queue = this.queues.get(d.active ?? '') ?? [];
    d.skillsOn = d.thread ? (d.thread.skills ?? []) : this.newSkills;
    d.choice = d.thread ? { provider: d.thread.provider, model: d.thread.model, ...(d.thread.effort ? { effort: d.thread.effort } : {}) } : this.newChoice(d.providers);
    this.data = d;
    this.snap = this.build();
    this.listeners.forEach((f) => f());
  }

  private place() { return this.data.active ?? `new:${this.data.view}`; }

  private run(p: Promise<unknown>) { p.catch((e) => this.set({ error: words(e) })); }

  // ---- life
  private start() {
    this.refresh(true);
    if (this.first && !this.data.active) this.open(this.first);
    else if (this.data.active) this.listen(this.data.active);
    if (this.api.watch) this.stopBg.push(this.api.watch((threads) => this.setThreads(threads)));
    // Signed in or installed in a terminal meanwhile: ask again who can answer, as long as nobody can.
    const wake = () => { if (!document.hidden) this.refresh(false, !this.data.providers.some((p) => p.installed && p.signed_in)); };
    document.addEventListener('visibilitychange', wake);
    this.stopBg.push(() => document.removeEventListener('visibilitychange', wake));
  }
  private end() {
    this.unlisten?.(); this.unlisten = null;
    this.stopBg.splice(0).forEach((f) => f());
    clearInterval(this.poll); this.poll = undefined;
  }

  private refresh(first = false, models = first) {
    const threads = this.api.threads().then((t) => this.setThreads(t));
    const providers = models ? this.api.providers().then((providers) => this.set({ providers })) : null;
    if (!first) { this.run(Promise.all([threads, providers])); return; }
    this.api.skills?.().then((skills) => this.set({ skills }), () => {});
    Promise.all([threads, providers]).then(() => this.set({ ready: true }), (e) => this.set({ ready: true, error: words(e) }));
  }

  private setThreads(threads: Thread[]) {
    const active = this.data.active;
    const here = threads.find((t) => t.id === active);
    if (here?.unread && !document.hidden) { // it is being read right now
      this.api.patch(here.id, { unread: false }).catch(() => {});
      threads = threads.map((t) => (t === here ? { ...t, unread: false } : t));
    }
    // A chat made a moment ago may not be in an answer that was already on its way.
    if (active && !here && this.data.thread) threads = [this.data.thread, ...threads];
    this.set({ threads });
    this.background();
  }

  private update(id: string, p: Partial<Thread>) {
    this.set({ threads: this.data.threads.map((t) => (t.id === id ? { ...t, ...p } : t)) });
  }

  private patch(id: string, p: ThreadPatch) {
    const was = this.data.threads.find((t) => t.id === id);
    this.update(id, p);
    this.api.patch(id, p).then((t) => { if (t?.id === id) this.update(id, t); }, (e) => { if (was) this.update(id, was); this.set({ error: words(e) }); });
  }

  // ---- the open thread
  private open(id: string | null) {
    const { active, view } = this.data, at = this.place();
    if (id === active && id !== null && !this.data.failed) return;
    if (active && !this.data.loading && !this.data.failed) this.cache.set(active, this.settled());
    if (!active && this.busy.has(at)) this.move('', `making:${view}`); // these belong to the chat being made
    if (this.busy.get(at) === 'sent') this.busy.delete(at);
    this.unlisten?.(); this.unlisten = null;
    this.inbox = [];
    this.answered.clear();
    this.side_of = undefined;
    this.state = (id && this.cache.get(id)) || emptyState;
    const known = !!id && this.cache.has(id);
    this.set({ active: id, error: null, loading: !!id && !known, failed: false, connection: 'connecting', view: view + 1 });
    if (!id) return;
    const here = () => this.data.view === view + 1;
    if (this.data.threads.find((t) => t.id === id)?.unread) this.patch(id, { unread: false });
    if (known) { this.listen(id); this.resume(); return; }
    this.api.thread(id).then(({ thread, events }) => {
      if (!here()) return;
      this.state = replay(events);
      if (events.length) this.busy.delete(id);
      const threads = this.data.threads.some((t) => t.id === id) ? this.data.threads.map((t) => (t.id === id ? { ...thread, unread: false } : t)) : [thread, ...this.data.threads];
      this.set({ loading: false, threads });
      this.listen(id);
      this.resume();
    }, (e) => { if (here()) this.set({ loading: false, failed: true, error: words(e) }); });
  }

  private settled(): ThreadState {
    if (this.inbox.length) { this.state = applyAll(this.state, this.inbox); this.inbox = []; }
    return this.state;
  }

  private listen(id: string) {
    this.unlisten?.();
    this.unlisten = this.api.events(id, this.state.seq, {
      event: (e) => {
        if (this.data.active !== id) return;
        this.inbox.push(e);
        if (this.flushing) return;
        this.flushing = true;
        nextFrame(() => { this.flushing = false; this.drain(id); });
      },
      state: (connection) => { if (this.data.active === id && connection !== this.data.connection) this.set({ connection }); },
    });
  }

  private drain(id: string) {
    if (this.data.active !== id || !this.inbox.length) return;
    const events = this.inbox;
    const was = this.state.running;
    this.settled();
    if (events.some((e) => e.ev.t === 'turn' || e.ev.t === 'end')) this.busy.delete(id);
    if (events.some((e) => e.ev.t === 'turn')) this.answered.clear();
    const last = [...events].reverse().find((e) => e.ev.t === 'end')?.ev;
    const ended = !this.state.running && (was || !!last);
    const asks = !!openAsk(this.state.messages);
    const title = this.state.title;
    this.set({
      threads: this.data.threads.map((t) => (t.id === id ? {
        ...t, ...(title && events.some((e) => e.ev.t === 'title') ? { title } : {}),
        status: this.state.running ? (asks ? 'needs-you' : 'running') : last?.t === 'end' && last.why === 'error' ? 'error' : ended ? 'idle' : t.status,
      } : t)),
    });
    if (ended && last) {
      if (last.t === 'end' && last.why === 'done') this.next();
      this.run(this.api.threads().then((t) => this.setThreads(t)));
    }
  }

  // ---- sending
  private setQueue(q: Draft[], id = this.data.active ?? '') { this.queues.set(id, q); this.held.delete(id); this.keep(); this.set({}); this.background(); }

  private move(from: string, to: string) {
    const q = this.queues.get(from);
    this.queues.delete(from);
    if (q?.length) this.queues.set(to, [...(this.queues.get(to) ?? []), ...q]);
  }

  /** What waits survives a reload, in this tab. */
  private keep() {
    const all: Record<string, Draft[]> = {};
    for (const [k, q] of this.queues) if (q.length) (all[k.startsWith('making:') ? '' : k] ??= []).push(...q.map((d) => ({ ...d, attachments: d.attachments.map(({ url, ...a }) => (url && !url.startsWith('blob:') ? { ...a, url } : a)) })));
    try { if (Object.keys(all).length) sessionStorage.setItem(`${this.memory}.queue`, JSON.stringify(all)); else sessionStorage.removeItem(`${this.memory}.queue`); } catch { /* private window */ }
  }
  private recover() {
    try { for (const [k, q] of Object.entries(JSON.parse(sessionStorage.getItem(`${this.memory}.queue`) ?? '{}') as Record<string, Draft[]>)) if (Array.isArray(q)) this.queues.set(k, q); } catch { /* nothing kept */ }
  }

  /** Sends the next one when the last reply ended well, also when that happened while nobody was looking. */
  private resume() {
    const last = this.state.messages.at(-1), q = this.data.queue;
    const fresh = q.filter((d) => !this.state.messages.some((m) => m.id === d.id)); // another tab may have sent it
    if (fresh.length < q.length) this.setQueue(fresh);
    if (!this.data.running && last?.role === 'assistant' && last.status === 'done') this.next();
  }

  private next(byHand = false) {
    const [d, ...rest] = this.data.queue;
    if (!d || (d.error && !byHand) || (this.data.running && !this.asking())) return;
    this.queues.set(this.data.active ?? '', rest);
    this.keep();
    const { error: _, ...clean } = d;
    void this.send(clean, !byHand);
  }

  /** Queues of chats this tab is not listening to. The thread list says when a reply is over, the thread itself says how it ended. */
  private background() {
    const wait = [...this.queues].filter(([id, q]) => id && !id.startsWith('making:') && q[0] && !q[0].error && !this.held.has(id) && (id !== this.data.active || (typeof document !== 'undefined' && document.hidden)));
    if (!wait.length) { clearInterval(this.poll); this.poll = undefined; return; }
    if (!this.listeners.size) return;
    this.poll ??= setInterval(() => { this.api.threads().then((t) => this.setThreads(t), () => {}); }, 4000);
    for (const [id] of wait) {
      if (this.data.threads.find((t) => t.id === id)?.status !== 'idle' || this.busy.has(id) || this.checking.has(id)) continue;
      this.checking.add(id);
      this.api.thread(id).then(({ events }) => {
        if (id === this.data.active) {
          if (this.data.loading) return;
          this.settled();
          this.state = applyAll(this.state, events);
          this.set({});
          this.resume();
          return;
        }
        const s = replay(events), last = s.messages.at(-1);
        const q = (this.queues.get(id) ?? []).filter((d) => !s.messages.some((m) => m.id === d.id));
        this.queues.set(id, q);
        if (s.running || last?.role !== 'assistant' || !q[0] || q[0].error || this.busy.has(id)) return;
        if (last.status !== 'done') { this.held.add(id); return; }
        this.queues.set(id, q.slice(1));
        this.keep();
        this.busy.set(id, 'posting');
        return this.post(id, q[0]).catch((e) => this.unsent(id, q[0]!, e));
      }).catch(() => {}).finally(() => this.checking.delete(id));
    }
  }

  private asking() {
    const a = this.state.running ? openAsk(this.state.messages) : undefined;
    return a && a.kind === 'question' && a.free && !this.answered.has(a.id) ? a : undefined;
  }

  private async post(id: string, d: Draft) {
    const screen = d.screen && this.screens.get(id) !== d.screen ? d.screen : undefined;
    await this.api.send(id, { text: d.text, attachments: d.attachments.map((a) => a.id), message_id: d.id, ...(screen ? { screen } : {}) });
    if (screen) this.screens.set(id, screen);
    if (this.halt.delete(id)) this.run(this.api.stop(id));
    if (this.busy.get(id) === 'posting') { if (this.data.active === id) this.busy.set(id, 'sent'); else this.busy.delete(id); }
    this.set({});
  }

  /** It did not go out: the words wait in the queue of the chat they were written in, wherever the person is now. */
  private unsent(id: string, d: Draft, e: unknown) {
    this.busy.delete(id); this.halt.delete(id);
    const here = (this.data.active ?? '') === id;
    if (here) this.state = dropPending(this.state, d.id);
    else {
      const was = this.cache.get(id);
      if (was) this.cache.set(id, dropPending(was, d.id));
      const name = this.data.threads.find((t) => t.id === id)?.title;
      this.set({ error: `A message${name ? ` in “${name}”` : ''} was not sent. It is waiting there.` });
    }
    this.setQueue([{ ...d, error: words(e) }, ...(this.queues.get(id) ?? [])], id);
  }

  private async send(d: Draft, auto = false) {
    const ask = this.asking();
    let id = this.data.active;
    if (id && ask && d.text) { // the reply is waiting for exactly this
      this.answered.add(ask.id);
      if (d.attachments.length) this.setQueue([...this.data.queue, { ...d, id: uid(), text: '' }]);
      const to = id;
      this.api.answer(id, ask.id, d.text).catch((e) => { this.answered.delete(ask.id); this.unsent(to, { ...d, attachments: [] }, e); });
      return;
    }
    if (this.data.running) { this.setQueue([...this.data.queue, d]); return; }
    const { view } = this.data, at = this.place(), here = () => this.data.view === view;
    this.busy.set(at, 'posting');
    this.state = addPending(this.state, { role: 'user', id: d.id, text: d.text, attachments: d.attachments, ...(auto ? { auto } : {}) });
    this.set({ error: null });
    try {
      if (!id) {
        const thread = await this.api.create({ ...this.defaults, ...this.newChoice(this.data.providers), ...(this.newSkills.length ? { skills: this.newSkills } : {}), ...(this.side_of ? { side_of: this.side_of } : {}) });
        id = thread.id;
        this.busy.delete(at); this.busy.set(id, 'posting');
        if (this.halt.delete(at)) this.halt.add(id);
        this.move(here() ? '' : `making:${view}`, id);
        this.keep();
        if (here()) { // or moved to another chat meanwhile: it still goes out
          this.newSkills = [];
          this.side_of = undefined;
          this.data = { ...this.data, active: id };
        }
        this.set({ threads: [thread, ...this.data.threads.filter((t) => t.id !== id)] });
        if (here()) this.listen(id);
      }
      await this.post(id, d);
    } catch (e) {
      this.busy.delete(at); this.halt.delete(at);
      if (!id) { this.move(`making:${view}`, ''); if (here()) this.state = dropPending(this.state, d.id); }
      this.unsent(id ?? '', d, e);
    }
  }

  private fork(f: (id: string) => Promise<{ thread?: string } | void>): Promise<boolean> {
    const id = this.data.active, { view } = this.data;
    if (!id || this.data.running) return Promise.resolve(false);
    this.busy.set(id, 'posting');
    this.set({ error: null });
    return f(id).then((r) => {
      const other = r && r.thread && r.thread !== id ? r.thread : null;
      if (this.halt.delete(id)) this.run(this.api.stop(other ?? id));
      if (this.busy.get(id) === 'posting') { if (other || this.data.active !== id) this.busy.delete(id); else this.busy.set(id, 'sent'); }
      if (other) { this.refresh(); if (this.data.view === view) this.open(other); else this.set({}); }
      return true;
    }, (e) => { this.busy.delete(id); this.halt.delete(id); this.set({ error: words(e) }); return false; });
  }

  private side(message_id: string, quote?: string) {
    const from = this.data.thread;
    if (!from) return;
    const side_of = { thread: from.id, message_id, ...(quote ? { quote } : {}) };
    const foreign = !!from.source || from.can_change === false;
    const choice = foreign ? this.newChoice(this.data.providers) : this.data.choice;
    this.api.create({ ...this.defaults, ...choice, title: 'Side chat', side_of }).then((t) => {
      this.set({ threads: [t, ...this.data.threads.filter((x) => x.id !== t.id)] });
      this.open(t.id);
    }, (e) => this.set({ error: words(e) }));
  }

  // ---- models
  private newChoice(providers: Provider[]): Choice {
    const ready = providers.filter((p) => p.installed && p.signed_in);
    const want = [this.picked, this.recall(), this.defaults.provider ? { provider: this.defaults.provider, model: this.defaults.model ?? '', ...(this.defaults.effort ? { effort: this.defaults.effort } : {}) } : null];
    for (const c of want) {
      const p = c && ready.find((x) => x.id === c.provider);
      if (p && p.models.some((m) => m.id === c.model)) return c;
    }
    const p = ready[0] ?? providers[0];
    if (!p) return { provider: '', model: '' };
    const m = p.models.find((x) => x.id === p.default) ?? p.models[0];
    return { provider: p.id, model: m?.id ?? '', ...(m?.default_effort ? { effort: m.default_effort } : {}) };
  }

  private recall(): Choice | null {
    try { return JSON.parse(localStorage.getItem(`${this.memory}.model`) ?? 'null'); } catch { return null; }
  }

  private setModel(c: Choice) {
    this.picked = c;
    try { localStorage.setItem(`${this.memory}.model`, JSON.stringify(c)); } catch { /* private window */ }
    if (this.data.active) this.patch(this.data.active, { provider: c.provider, model: c.model, ...(c.effort ? { effort: c.effort } : {}) });
    else this.set({});
  }
}
