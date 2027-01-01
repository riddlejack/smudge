/* The tutor on the web, answered by the Claude or ChatGPT plan the student is already signed in to on this computer.
   Their agent runs one line (`smudge tutor CODE --for SITE`), and this page finds it on this computer: src/smudge/chat/remote.py. Replies come from there.
   The record stays in this page, so when the tutor wants a tool, it is run here. */
import { whose } from '../api/client';
import { httpApi, type ChatApi } from '../chatkit/core/api';
import type { Provider } from '../chatkit/types';
import brand from '../../../src/smudge/brand.json';
import { page } from '../here';
import { pageApi, WAYS } from './page';

const PORTS = [8764, 8774, 8784], KEPT = 'tutor-link';
interface Kept { code: string; asked?: boolean; met?: boolean }
const kept = (): Kept => { try { const k = JSON.parse(localStorage.getItem(KEPT) ?? 'null') as Kept | null; if (k?.code) return k; } catch { /* made again below */ } const k = { code: [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, '0')).join('') }; localStorage.setItem(KEPT, JSON.stringify(k)); return k; };
const keep = (x: Partial<Kept>) => localStorage.setItem(KEPT, JSON.stringify({ ...kept(), ...x }));

/** Was it set up in this browser before? Then only the last step is needed. */
export const met = () => !!kept().met;
/** The last step, for a terminal or an agent. */
export const startLine = () => `${brand.slug} tutor ${kept().code} --for ${location.origin}`;
const SOURCE = `https://github.com/${brand.repo.replace(/^https:\/\/github\.com\//, '')}`, PACK = `${SOURCE}/archive/refs/heads/main.tar.gz`;
/** What the student gives their agent. It says what it does, because a careful agent asks. */
export const message = () => met()
  ? `Start the tutor for ${brand.name}, my study app, on this computer. Run: ${startLine()}\n(If the command is not found, it is in ~/.local/bin.)`
  : `Set up the tutor for ${brand.name}, my study app, on this computer. It lets the page I have open use the plan I am signed in to here. It only listens on this computer, and only that page can use it. The code is at ${SOURCE}

1. If uv is missing, install it: https://docs.astral.sh/uv/getting-started/installation/
2. Run: uv tool install --reinstall ${PACK}
3. Run: ${startLine()}

If a command is not found, look in ~/.local/bin. If step 3 says no AI is signed in, help me sign in to Claude Code or Codex in a terminal, then run step 3 again. Then tell me to go back to the page.`;

let port = 0, api: ChatApi | null = null, work: EventSource | null = null, looking: Promise<boolean> | null = null;
const at = (p = port) => `http://127.0.0.1:${p}`, head = () => ({ 'X-Tutor-Code': kept().code });
const answers = async (p: number) => { try { const r = await fetch(`${at(p)}/api/page/hello`, { headers: head(), signal: AbortSignal.timeout(p === PORTS[0] ? 60_000 : 2500) }); return r.ok && ((await r.json()) as { app?: string }).app === brand.slug; } catch { return false; } };      // the first may wait on the browser's own question

/** Look for it on this computer. The browser asks the student first, so this waits until they have said they want it. */
export function look(): Promise<boolean> {
  if (!page || !kept().asked) return Promise.resolve(false);
  return looking ??= (async () => {
    if (port && await answers(port)) return true;
    port = 0; api = null; work?.close(); work = null;
    for (const p of PORTS) if (await answers(p)) { port = p; break; }
    if (!port) return false;
    keep({ met: true });
    api = httpApi(`${at()}/api/chat`, { pauseHidden: true, headers: { get 'X-Record'() { return whose()['X-Record'] ?? ''; }, ...head() }, query: () => `record=${whose()['X-Record'] ?? ''}&code=${kept().code}` });
    work = new EventSource(`${at()}/api/page/work?code=${kept().code}`);
    work.onmessage = (m) => { const w = JSON.parse(m.data as string) as { id?: string; record: string; method: string; args: unknown[] }; if (w.id) void run(w as Required<typeof w>); };
    return true;
  })().finally(() => { looking = null; });
}
async function run(w: { id: string; record: string; method: string; args: unknown[] }) {
  const out = await fetch('/api/page/tutor', { method: 'POST', headers: { 'X-Record': w.record }, body: JSON.stringify({ method: w.method, args: w.args }) })
    .then(async (r) => (await r.json()) as object, () => ({ error: { status: 500, message: 'The page could not do that.' } }));
  await fetch(`${at()}/api/page/done`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...head() }, body: JSON.stringify({ id: w.id, ...out }) }).catch(() => {});
  if (w.method === 'call' && w.args[0] === 'act') dispatchEvent(new Event('tutor:acted'));
}
/** Stop using this computer's AI. The small program there stays until it restarts, but this page no longer calls it. */
export function leave() { keep({ asked: false }); work?.close(); work = null; api = null; port = 0; }
/** They want it: look until it is there, or `stop` says so. */
export async function wait(stop: AbortSignal): Promise<boolean> {
  keep({ asked: true });
  while (!stop.aborted) { if (await look()) return true; await new Promise((r) => setTimeout(r, 2000)); }
  return false;
}

/* Two places a reply can come from: this computer, or an AI company's own address with the student's key (page.ts). A chat stays where it was started. */
const OURS = new Set(WAYS.map((w) => w.id));
const far = async () => { if (!api && !await look()) throw Object.assign(new Error('Your computer is not answering.'), { fix: `Start it again: ${startLine()}` }); return api!; };
const of = async (id: string) => (id.startsWith('p-') ? pageApi : far());
export const webApi: ChatApi = {
  providers: async () => { const here = await pageApi.providers(), there: Provider[] = (await look()) ? await api!.providers().catch(() => []) : []; return [...there, ...here.filter((p) => p.signed_in || !there.length)]; },
  threads: async () => [...((await look()) ? await api!.threads().catch(() => []) : []), ...await pageApi.threads()].sort((a, b) => b.updated.localeCompare(a.updated)),
  create: async (t) => (OURS.has(t.provider) ? pageApi : await far()).create(t),
  thread: async (id) => (await of(id)).thread(id), patch: async (id, p) => (await of(id)).patch(id, p), send: async (id, m) => (await of(id)).send(id, m), stop: async (id) => (await of(id)).stop(id),
  answer: async (id, a, v) => (await of(id)).answer(id, a, v), retry: async (id) => (await of(id)).retry(id), edit: async (id, m, t) => (await of(id)).edit(id, m, t),
  events: (id, after, on) => { let end = () => {}, gone = false; void of(id).then((c) => { if (!gone) end = c.events(id, after, on); }, () => on.state('offline')); return () => { gone = true; end(); }; },
};
