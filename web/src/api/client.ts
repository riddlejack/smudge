/* One typed function per route in docs/API.md. Pages import `api` and never call fetch. Chat has its own client in chatkit. */
import brand from '../brand';
import type * as T from './types';

export class ApiError extends Error {
  constructor(public status: number, message: string, public fix?: string, public code?: string, /** A page to go to, and the exam it belongs to. */ public to?: string, public exam?: string) { super(message); }
}

type Send = (method: string, path: string, body?: unknown, site?: string) => Promise<any>;

/** Whose record this tab shows. Another tab may be looking at the made-up student. */
let record: string | null = null;
try { record = sessionStorage.getItem('record'); } catch { /* no storage: the server's last choice stands */ }
export const whose = (): Record<string, string> => (record ? { 'X-Record': record } : {});
/** What starts the app again. Kept here, because it is needed when nothing answers. */
export const startCommand = (): string => { try { return localStorage.getItem('start') ?? brand.slug; } catch { return brand.slug; } };
/** What the server just sent decides, and this tab keeps it through a reload. */
const know = (s: T.State): T.State => {
  record = s.sample ? 'sample' : 'own';
  try { sessionStorage.setItem('record', record); if (s.start) localStorage.setItem('start', s.start); } catch { /* the same */ }
  return s;
};

const http: Send = async (method, path, body, site) => {
  const raw = body instanceof Blob, text = raw || body === undefined ? undefined : JSON.stringify(body);
  let r: Response;
  try {
    r = await fetch(path, {
      method,
      headers: { ...whose(), ...(raw ? { 'Content-Type': body.type || 'application/octet-stream', 'X-Filename': encodeURIComponent(body instanceof File ? body.name : 'file'), ...(site && { 'X-Site': encodeURIComponent(site) }) }
        : body === undefined ? {} : { 'Content-Type': 'application/json' }) },
      body: raw ? body : text,
      keepalive: method === 'PATCH' && !!text && text.length < 20_000,      // the last save as a tab closes still goes out
    });
  } catch {
    throw new ApiError(0, 'The app is not running.', 'Open a terminal, run this, then try again.', 'offline');
  }
  const out = await r.json().catch(() => null);
  if (out?.error?.code === 'record') { record = null; try { sessionStorage.removeItem('record'); } catch { /* nothing kept */ } location.assign('/'); }      // the made-up student was put away elsewhere: start from their own
  if (!r.ok) throw new ApiError(r.status, out?.error?.message ?? 'Something went wrong here.', out?.error?.fix, out?.error?.code, out?.error?.to, out?.error?.exam);
  return out;
};

let mock: Promise<{ send: Send }> | undefined;
const send: Send = async (...a) => __MOCK__ ? (await (mock ??= import('./mock'))).send(...a) : http(...a);

const q = (o: Record<string, string | number | undefined>) => {
  const s = new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)])).toString();
  return s && `?${s}`;
};
const id = encodeURIComponent;
/** A fresh id for one tap. Keep it across retries of that tap. */
export const once = (): string => crypto.randomUUID();

type Page = { limit?: number; offset?: number };
type Ok = { ok: true };

export const api = {
  // state
  state: (): Promise<T.State> => send('GET', '/api/state').then(know),
  onboard: (b: { exam: T.ExamId; stage: T.Profile['stage']; test_date: string | null; timezone: string; site?: string; goal?: string; hours?: number }): Promise<T.State> => send('POST', '/api/onboarding', b).then(know),
  /** An API key for the tutor, null to remove it. It stays on this computer and is never sent back. */
  providerKey: (id: string, key: string | null): Promise<unknown> => send('POST', `/api/chat/providers/${id}/key`, { key }),
  settings: (b: Partial<Omit<T.Settings, 'data_dir'> & T.Profile>): Promise<T.State> => send('PATCH', '/api/settings', b).then(know),
  sample: (on: boolean, exam?: string): Promise<T.State> => send('POST', '/api/sample', { on, exam }).then(know),
  job: (j: string): Promise<T.JobState> => send('GET', `/api/jobs/${id(j)}`),

  // exams
  exams: (): Promise<{ exams: T.ExamRow[] }> => send('GET', '/api/exams'),
  exam: (e: T.ExamId): Promise<T.Exam> => send('GET', `/api/exams/${id(e)}`),
  outline: (b: { url: string } | { text: string }): Promise<T.OutlineRead> => send('POST', '/api/exams/outline', b),
  outlineFile: (file: File): Promise<T.OutlineRead> => send('POST', '/api/exams/outline/file', file),
  mapOutline: (o: string, name: string): Promise<T.Job> => send('POST', `/api/exams/outline/${id(o)}/map`, { name }),
  saveOutline: (o: string, b: { outline: T.OwnOutline; by_ai: boolean }): Promise<T.ExamRow> => send('POST', `/api/exams/outline/${id(o)}/save`, b),
  writeExam: (e: T.ExamId, b: { n: number; notes?: string; type?: string; request: string }): Promise<T.Job> => send('POST', `/api/exams/${id(e)}/write`, b),
  dropExam: (e: T.ExamId): Promise<Ok> => send('DELETE', `/api/exams/${id(e)}`),

  // today, practice
  today: (): Promise<T.Today> => send('GET', '/api/today'),
  plan: (): Promise<T.Plan> => send('GET', '/api/plan'),
  practice: (): Promise<T.Practice> => send('GET', '/api/practice'),
  tests: (): Promise<{ tests: T.WholeTest[] }> => send('GET', '/api/tests'),
  make: (b: { scope: T.Scope; n: number; request: string }): Promise<T.Job> => send('POST', '/api/practice/make', b),

  // ways to study
  topic: (scope: T.Scope): Promise<T.TopicPage> => send('GET', `/api/topics/${id(scope)}`),
  studyCards: (o: { scope?: string; n?: number; all?: 1 } = {}): Promise<T.StudyCards> => send('GET', `/api/ways/cards${q(o)}`),
  gradeCard: (c: string, b: { grade: 'again' | 'hard' | 'good'; ms?: number; request: string }): Promise<T.StudyCard> => send('POST', `/api/ways/cards/${id(c)}/grade`, b),
  spotRound: (scope: T.Scope): Promise<T.SpotRound> => send('GET', `/api/ways/spot${q({ scope })}`),
  checkSpot: (i: string, b: { given: string; ms: number; round: string; request: string }): Promise<T.SpotChecked> => send('POST', `/api/ways/spot/${id(i)}`, b),
  lesson: (b: { scope: T.Scope; request: string }): Promise<T.PracticeSet> => send('POST', '/api/ways/lesson', b),
  step: (s: string, b: { pos: number; step: number; given: number }): Promise<T.Guide> => send('POST', `/api/sets/${id(s)}/step`, b),
  buildCount: (b: T.BuildSet): Promise<{ n: number; deal: number; by: Record<string, number> }> => send('POST', '/api/ways/build/count', b),
  build: (b: T.BuildSet & { request: string }): Promise<T.PracticeSet> => send('POST', '/api/ways/build', b),
  testOffer: (): Promise<T.TestOffer> => send('GET', '/api/ways/test'),
  buildTest: (request: string): Promise<{ id: string }> => send('POST', '/api/tests', { request }),
  dropTest: (t: string): Promise<Ok> => send('DELETE', `/api/tests/${id(t)}`),

  // sets
  openSets: (): Promise<{ sets: T.OpenSet[] }> => send('GET', '/api/sets?open=1'),
  startSet: (b: T.StartSet): Promise<T.PracticeSet> => send('POST', '/api/sets', b),
  set: (s: string): Promise<T.PracticeSet> => send('GET', `/api/sets/${id(s)}`),
  shown: (s: string, pos: number): Promise<Ok> => send('POST', `/api/sets/${id(s)}/shown`, { pos }),
  answer: (s: string, b: T.SendAnswer): Promise<T.Checked> => send('POST', `/api/sets/${id(s)}/answer`, b),
  reveal: (s: string, pos: number): Promise<T.Reveal> => send('POST', `/api/sets/${id(s)}/reveal`, { pos }),
  card: (s: string, pos: number, b: T.CardPatch): Promise<Ok> => send('PATCH', `/api/sets/${id(s)}/cards/${pos}`, b),
  closeSet: (s: string): Promise<T.Result> => send('POST', `/api/sets/${id(s)}/close`, {}),
  result: (s: string): Promise<T.Result> => send('GET', `/api/sets/${id(s)}/result`),
  newSection: (b: T.StartSection): Promise<T.PracticeSet> => send('POST', '/api/sections', b),
  startSection: (s: string): Promise<T.Section> => send('POST', `/api/sections/${id(s)}/start`, {}),
  finishSection: (s: string, blind: boolean): Promise<T.PracticeSet> => send('POST', `/api/sections/${id(s)}/finish`, { blind }),

  // review, progress, words
  answers: (): Promise<T.Everything> => send('GET', '/api/answers'),
  named: (ids: string[]): Promise<{ answers: T.NamedAnswer[] }> => send('GET', `/api/answers/named?ids=${ids.map(id).join(',')}`),
  prove: (b: { ids: string[]; n: number; request: string }): Promise<T.PracticeSet> => send('POST', '/api/review/prove', b),
  review: (o: { state?: 'due' | 'resting' | 'prove' | 'clock' | 'closed' | 'elsewhere' | 'all'; scope?: T.Scope } & Page = {}): Promise<T.Review> => send('GET', `/api/review${q(o)}`),
  miss: (m: string): Promise<{ miss: T.Miss; page: T.QuestionPage }> => send('GET', `/api/review/${id(m)}`),
  saveMiss: (m: string, b: { cause?: string | null; note?: string | null }): Promise<T.Miss> => send('PATCH', `/api/review/${id(m)}`, b),
  question: (x: string): Promise<T.QuestionPage> => send('GET', `/api/questions/${id(x)}`),
  like: (x: string, request: string): Promise<{ set: T.PracticeSet } | T.Job> => send('POST', `/api/questions/${id(x)}/like`, { request }),
  progress: (): Promise<T.Progress> => send('GET', '/api/progress'),
  mine: (): Promise<T.Mine> => send('GET', '/api/mine'),
  minePage: (path: string, outline: string): Promise<unknown> => send('POST', '/api/mine/page', { path, outline }),
  mineDo: (id: string, what: 'try' | 'keep' | 'undo'): Promise<unknown> => send('POST', `/api/mine/${id}/${what}`, {}),
  addScore: (b: { date: string; name: string; total?: number; sections?: Record<string, number> }): Promise<T.Score> => send('POST', '/api/scores', b),
  dropScore: (s: string): Promise<Ok> => send('DELETE', `/api/scores/${id(s)}`),
  words: (o: { state?: string; list?: string; q?: string } & Page = {}): Promise<T.Words> => send('GET', `/api/words${q(o)}`),
  nextWords: (o: { n?: number; list?: string } = {}): Promise<{ words: T.Word[] }> => send('GET', `/api/words/next${q(o)}`),
  gradeWord: (w: string, b: { grade: 'again' | 'hard' | 'good'; ms?: number; request: string }): Promise<T.Word> => send('POST', `/api/words/${id(w)}/grade`, b),
  addWords: (b: { words: { word: string; meaning?: string; examples?: string[] }[]; list?: string }): Promise<{ added: number; already: number; words: T.Word[] }> => send('POST', '/api/words', b),
  editWord: (w: string, b: { meaning?: string; examples?: string[]; list?: string; hidden?: boolean }): Promise<T.Word> => send('PATCH', `/api/words/${id(w)}`, b),

  // notes, feedback
  notes: (o: { kind?: 'note' | 'learned'; question_id?: string; scope?: T.Scope; limit?: number } = {}): Promise<{ notes: T.Note[] }> => send('GET', `/api/notes${q(o)}`),
  addNote: (b: { text: string; kind?: 'note' | 'learned'; question_id?: string; answer_id?: string; topic?: T.Scope }): Promise<T.Note> => send('POST', '/api/notes', b),
  editNote: (n: string, text: string): Promise<T.Note> => send('PATCH', `/api/notes/${id(n)}`, { text }),
  dropNote: (n: string): Promise<Ok> => send('DELETE', `/api/notes/${id(n)}`),
  feedback: (): Promise<{ feedback: T.Feedback[] }> => send('GET', '/api/feedback'),
  addFeedback: (b: { kind: 'question' | 'app'; text: string; question_id?: string; screen?: string }): Promise<T.Feedback> => send('POST', '/api/feedback', b),

  // a record, sources, connect
  log: (answers: T.LogOne[]): Promise<{ added: number; missed: number }> => send('POST', '/api/log', { answers }),
  sites: (): Promise<T.PrepSites> => send('GET', '/api/sites'),
  extensionKey: (): Promise<{ key: string }> => send('POST', '/api/sites/key', {}),
  logTotals: (b: { site: string; rows: { scope: string; right: number; n: number }[]; at: string; so_far: boolean; timed: boolean; minutes?: number }): Promise<{ added: number; missed: number; import_id?: string; lower: { scope: string; name: string; have: number; have_right: number }[] }> => send('POST', '/api/log/totals', b),
  bringFile: (f: File, site?: string): Promise<T.Brought> => send('POST', '/api/imports/file', f, site),
  bringPaste: (b: { text: string; tables?: unknown[]; source?: string }): Promise<T.Brought> => send('POST', '/api/imports/paste', b),
  imageReader: (): Promise<{ name: string | null }> => send('GET', '/api/imports/reader'),
  lookAt: (f: File, site?: string): Promise<T.Job> => send('POST', '/api/imports/look', f, site),
  oneImport: (i: string): Promise<T.ImportDraft> => send('GET', `/api/imports/${id(i)}`),
  imports: (): Promise<{ imports: T.ImportDraft[] }> => send('GET', '/api/imports'),
  readFile: (b: { name: string; text: string; source?: string }): Promise<T.ImportDraft> => send('POST', '/api/imports', b),
  checkImport: (i: string, mapping: T.Mapping): Promise<T.ImportDraft> => send('POST', `/api/imports/${id(i)}/check`, { mapping }),
  saveImport: (i: string, mapping: T.Mapping, replace?: boolean): Promise<T.ImportDraft> => send('POST', `/api/imports/${id(i)}/save`, { mapping, ...(replace && { replace }) }),
  undoImport: (i: string): Promise<Ok> => send('DELETE', `/api/imports/${id(i)}`),
  sources: (): Promise<T.Sources> => send('GET', '/api/sources'),
  fetchSource: (s: string): Promise<T.Job> => send('POST', `/api/sources/${id(s)}/fetch`, {}),
  giveSource: (s: string, file: File): Promise<T.Job> => send('POST', `/api/sources/${id(s)}/file`, file),
  dropSource: (s: string): Promise<Ok> => send('DELETE', `/api/sources/${id(s)}`),
  connect: (): Promise<T.Connect> => send('GET', '/api/connect'),
  /** The job's result is a ChatExport. Then they tick, then keepChats. */
  importChats: (file: File): Promise<T.Job> => send('POST', '/api/connect/chats', file),
  keepChats: (i: string, ids: string[]): Promise<T.Job> => send('POST', `/api/connect/chats/${id(i)}/keep`, { ids }),
  dropChats: (i: string): Promise<Ok> => send('DELETE', `/api/connect/chats/${id(i)}`),
};

/** Poll a job until it ends. Throws its error. `tick` gets each state for a progress line. */
export async function finish<R = unknown>(job: string, tick?: (j: T.JobState) => void): Promise<R> {
  for (let wait = 250; ; wait = Math.min(wait * 1.4, 2000)) {
    const j = await api.job(job);
    tick?.(j);
    if (j.state === 'done') return j.result as R;
    if (j.state === 'failed') throw new ApiError(500, j.error?.message ?? 'That did not finish.', j.error?.fix, 'job');
    await new Promise((r) => setTimeout(r, wait));
  }
}
