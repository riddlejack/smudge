/* The tutor's transport: the server's /api/chat, or a made-up tutor on made-up data. Everything about events is chatkit's. */
import { whose } from '../api/client';
import { page } from '../here';
import { webApi } from './link';
import { httpApi, type ChatApi } from '../chatkit';
export type { Provider } from '../chatkit';

const load = () => import('../api/mock/chat').then((m) => m.chat);
const later = <K extends keyof ChatApi>(k: K) => (async (...a: unknown[]) => ((await load())[k] as (...a: unknown[]) => unknown)(...a)) as ChatApi[K];
const mock: ChatApi = {
  providers: later('providers'), threads: later('threads'), thread: later('thread'), create: later('create'), patch: later('patch'), send: later('send'),
  stop: later('stop'), answer: later('answer'), retry: later('retry'), edit: later('edit'), upload: later('upload'), skills: later('skills'), sent: later('sent'),
  events: (id, after, on) => { let end = () => {}, gone = false; void load().then((c) => { if (!gone) end = c.events(id, after, on); }); return () => { gone = true; end(); }; },
};
export const chatApi: ChatApi = __MOCK__ ? mock : page ? webApi : httpApi('/api/chat', { pauseHidden: true, headers: { get 'X-Record'() { return whose()['X-Record'] ?? ''; } }, query: () => `record=${whose()['X-Record'] ?? ''}` });      // read at each call: it changes with the made-up student
