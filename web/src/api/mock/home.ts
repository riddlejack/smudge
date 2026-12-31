/* Made-up answers for the shell, first run, Today, Progress, Sources and Settings. Owner: web-home. */
import brand from '../../brand';
import type * as T from '../types';
import type { Handlers } from './index';
import { ago, day, gone, isFresh, job, keep } from './keep';

const exam = (id: string, name: string, full_name: string, group: string, questions = 0, more: Partial<T.ExamRow> = {}): T.ExamRow => ({ id, name, full_name, group, questions, family: null, aliases: [], status: questions ? 'ready' : 'outline', year: null, own: false, ...more });
const OUTLINE: T.OutlineRead = { id: 'o1', from: 'pasted text', words: 12, start: 'Brewing 60%\n  Grind size\nMilk 40%\n  Steaming', cut: false, outline: { name: 'Barista', minutes: null, questions: 50, pass: null, areas: [{ name: 'Brewing', percent: 60, topics: ['Grind size'] }, { name: 'Milk', percent: 40, topics: ['Steaming'] }] } };
const EXAMS: State['exams'] = [
  exam('lsat', 'LSAT', 'Law School Admission Test', 'Law', 392), exam('gre', 'GRE', 'Graduate Record Examinations', 'Graduate school', 703),
  exam('gmat', 'GMAT', 'Graduate Management Admission Test', 'Graduate school', 410), exam('sat', 'SAT', 'Digital SAT', 'College', 520), exam('act', 'ACT', 'ACT', 'College', 540),
  exam('cpa-far', 'CPA FAR', 'Financial Accounting and Reporting', 'Accounting and tax', 30, { status: 'starter', family: { id: 'cpa', name: 'CPA Exam', order: 2 } }),
  exam('cpa-aud', 'CPA AUD', 'Auditing and Attestation', 'Accounting and tax', 30, { status: 'starter', family: { id: 'cpa', name: 'CPA Exam', order: 1 } }),
  exam('series-63', 'Series 63', 'Uniform Securities Agent State Law Examination', 'Finance', 0, { aliases: ['nasaa', 'blue sky'] }),
];
type State = T.State;
export const GRE: T.Exam = {
  id: 'gre', name: 'GRE', full_name: 'Graduate Record Examinations',
  sections: [
    { id: 'quant', name: 'Quantitative Reasoning', short: 'Quant', minutes: 47, seconds_per_question: 104, scored_questions_per_test: 27, tools: ['calculator'] },
    { id: 'verbal', name: 'Verbal Reasoning', short: 'Verbal', minutes: 41, seconds_per_question: 91, scored_questions_per_test: 27 },
  ],
  types: [
    { id: 'quant.algebra', section: 'quant', name: 'Algebra', test_weight: 7, subtypes: [{ id: 'inequalities', name: 'Inequalities' }, { id: 'linear', name: 'Linear equations' }] },
    { id: 'quant.arithmetic', section: 'quant', name: 'Arithmetic', test_weight: 7.5 }, { id: 'quant.data_analysis', section: 'quant', name: 'Data analysis', test_weight: 5.5 },
    { id: 'verbal.tc_multi', section: 'verbal', name: 'Text completion', test_weight: 5.5 }, { id: 'verbal.se', section: 'verbal', name: 'Sentence equivalence', test_weight: 5.4 },
    { id: 'verbal.rc', section: 'verbal', name: 'Reading comprehension', test_weight: 13 },
  ],
  causes: [
    { id: 'CONSTRAINT_MISSED', label: 'Missed a condition', stage: 'reading', sections: ['quant'], description: 'Overlooked integer, positive, distinct or nonzero.' },
    { id: 'SETUP_TRANSLATION', label: 'Set it up wrong', stage: 'setup', sections: ['quant'], description: 'The equation did not say what the words said.' },
    { id: 'HALF_RIGHT', label: 'Took a half-right choice', stage: 'evaluating_choices', sections: ['verbal'], description: 'Part of the choice fits and part does not.' },
  ],
};
const settings: T.Settings = { theme: 'light', time_factor: 1, provider: null, model: null, effort: null, chat_open: false, predict: null, data_dir: `~/.${brand.slug}` };
const profile: T.Profile = { exam: 'gre', test_date: day(47), stage: 'own', site: null, goal: '325', hours: 8, timezone: 'America/Chicago' };
const db = keep('home', () => ({
  state: { version: '0', name: brand.name, profile: isFresh ? null : profile, exam: isFresh ? null : GRE, exams: EXAMS, today: day(0), days_left: isFresh ? null : 47, sample: false, settings } as State,
  scores: [{ id: 's1', date: day(-30), name: 'POWERPREP 1', total: 314, sections: { quant: 158, verbal: 156 } }, { id: 's2', date: day(-6), name: 'POWERPREP 2', total: 319, sections: { quant: 162, verbal: 157 } }] as T.Score[],
  notes: [{ id: 'n1', kind: 'learned', text: 'Checks positive whole numbers first and forgets negatives.', by: 'tutor', question_id: 'demo-qc', answer_id: null, topic: 'quant.algebra', thread_id: null, created_at: ago(3) }] as T.Note[],
  sources: [
    { id: 'ets-pt1', exam: 'gre', name: 'Practice Test 1', publisher: 'ETS', what: '70 questions with keys', how: 'fetch', url: 'https://www.ets.org/gre/test-takers/general-test/prepare/practice-tests.html', terms_url: 'https://www.ets.org/legal.html', state: 'none', job: null, questions: 0, error: null, when: 'Weeks 4 to 8, as timed sections' },
    { id: 'powerprep', exam: 'gre', name: 'POWERPREP 2', publisher: 'ETS', what: 'A full scored test', how: 'link', url: 'https://www.ets.org/gre/test-takers/general-test/prepare/powerprep.html', terms_url: null, state: 'none', job: null, questions: 0, error: null, when: 'Two weeks before the test' },
  ] as T.OfficialSource[],
  imports: [] as T.ImportDraft[],
}));
/** Eight weeks of made-up answers, the same ones each time. */
function record(): T.Everything {
  const out: T.Everything = { answers: [], misses: [], new: {}, enough: 10 };
  if (isFresh || db.v.state.profile?.exam !== 'gre') return out;
  for (let k = 0; k < 280; k++) {
    const r = (n: number) => ((k * 7919 + n * 104729) % 997) / 997, t = GRE.types[Math.floor(r(1) * 6)]!, at = Math.floor(k / 5) - 55, right = r(2) < (t.id === 'quant.algebra' ? .45 : .8);
    out.answers.push([`a${k}`, `demo-${k}`, t.id, day(at), right ? 1 : 0, Math.round(50 + r(3) * 110), r(4) < .3 ? 1 : 0, 1 + Math.floor(r(5) * 4), 1, 0]);
    if (right) continue;
    const state = at > -2 ? 'resting' : r(6) < .5 ? 'closed' : r(6) < .75 ? 'prove' : 'due';
    out.misses.push({ id: `a${k}`, question_id: `demo-${k}`, scope: t.id, day: day(at), state, closed_on: state === 'closed' ? day(Math.min(0, at + 4)) : null, due_on: state === 'closed' ? null : day(at + 2), set: null, times: 1, cause: r(7) < .6 ? GRE.causes.filter((c) => c.sections.includes(t.section))[0]!.id : null, here: true, redo: state === 'due' });
    out.new[t.id] = 6;
  }
  return out;
}
const patch = (b: any): State => {
  const s = db.v.state;
  for (const k of Object.keys(b)) {
    if (k in s.settings) (s.settings as any)[k] = b[k];
    else s.profile = { ...(s.profile ?? { ...profile, test_date: null, goal: null }), [k]: b[k] };
  }
  if (s.profile) {
    s.exam = { ...GRE, id: s.profile.exam, name: EXAMS.find((e) => e.id === s.profile!.exam)!.name };
    s.days_left = s.profile.test_date ? Math.round((Date.parse(s.profile.test_date) - Date.parse(s.today)) / 864e5) : null;
  }
  db.save();
  return s;
};
const r = (mid: number, low: number, high: number): T.Range => ({ mid, low, high });
const draft = (id: string, name: string): T.ImportDraft => ({
  id, name, state: 'draft', created_at: ago(0), rows: 42, columns: ['Date', 'Question type', 'Result', 'Time'], sample: [{ Date: '12/20/2026', 'Question type': 'Algebra', Result: 'Wrong', Time: '1:42' }],
  mapping: { columns: { at: 'Date', type: 'Question type', correct: 'Result', seconds: 'Time' }, values: { type: { Algebra: 'quant.algebra' }, correct: { Wrong: 'false', Right: 'true' } } },
  ready: 40, missed: 9, already: 0, unclear: [{ row: 12, field: 'type', value: 'Mixed', why: 'Not a question type we know.' }, { row: 31, field: 'correct', value: '', why: 'Empty.' }], added: 0,
});
const start = { intent: 'new' as const, scope: 'quant.algebra', n: 10 };

const exported: T.ChatExport = { id: 'x1', source: 'Claude', skipped: 0, chats: [
  { id: 'c1', title: 'Why is C wrong here', at: ago(2), messages: 14, first: 'I keep picking the choice that sounds strongest.', study: true, have: false },
  { id: 'c2', title: 'Inequalities with absolute value', at: ago(5), messages: 9, first: 'Can you go over when to flip the sign?', study: true, have: true },
  { id: 'c3', title: 'Dinner for six', at: ago(6), messages: 4, first: 'What can I make with chickpeas?', study: false, have: false },
] };

export const home: Handlers = {
  'GET /api/state': () => db.v.state,
  'POST /api/onboarding': (_, b) => patch(b),
  'PATCH /api/settings': (_, b) => patch(b),
  'POST /api/sample': (_, b) => { const s = db.v.state; s.sample = b.on; if (b.on) { if (!s.profile) patch(profile); } else if (isFresh) { s.profile = null; s.exam = null; s.days_left = null; } db.save(); return s; },
  'GET /api/mine': () => ({ live: [], changes: [], trying: null, draft: null }),
  'POST /api/mine/page': () => ({ ok: true }),
  'GET /api/mine/:id': () => ({}),
  'POST /api/mine/:id/:do': () => ({}),
  'GET /api/exams': () => ({ exams: EXAMS }),
  'GET /api/exams/:id': () => ({ ...GRE, sources: '# Sources', counts: {}, cards: 0 }),
  'POST /api/exams/outline': () => OUTLINE,
  'POST /api/exams/outline/file': () => OUTLINE,
  'POST /api/exams/outline/:id/map': () => ({ job: 'mock-map' }),
  'POST /api/exams/outline/:id/save': () => exam('own-barista', 'Barista', 'Barista', 'Added by you', 0, { own: true }),
  'POST /api/exams/:id/write': () => ({ job: 'mock-write' }),
  'DELETE /api/exams/:id': () => ({ ok: true }),
  'GET /api/jobs/:id': (p) => job(p.id!, p.id === 'mock-map' ? { outline: OUTLINE.outline, notes: ['The outline does not say how long it is, so that is left empty.'], made_by: 'A made-up AI' } : p.id === 'mock-write' ? { made: 14, kept: 12, cards: 8, turned_away: ['Two choices were right.', 'Two choices were right.'], areas: [{ id: 'exam.brewing', name: 'Brewing', kept: 7, made: 7 }, { id: 'exam.milk', name: 'Milk', kept: 5, made: 7 }], written_by: 'A made-up AI', checked_by: 'Another made-up AI', fresh_eyes: true } : p.id === 'mock-make' ? { made: 5, scope: 'quant.algebra' } : p.id === 'mock-chats' ? exported : p.id === 'mock-kept' ? { threads: 2, notes: 0 } : { questions: 70 }),
  'GET /api/today': (): T.Today => ({
    date: day(0), days_left: db.v.state.days_left, why: 'Algebra costs you the most: about 2 misses a test.',
    main: { id: 'a', kind: 'set', title: '10 new Algebra questions', meta: 'about 15 min, untimed', button: 'Start', done: false, start },
    more: [
      { id: 'b', kind: 'redo', title: 'Redo 4 misses', meta: 'about 6 min, rested two days', button: 'Redo', done: false, start: { intent: 'redo', n: 4 } },
      { id: 'c', kind: 'words', title: '20 words', meta: '12 due, 8 new', button: 'Review', done: false, to: '/words' },
      { id: 'd', kind: 'section', title: 'Timed Quant section', meta: '12 questions, 21 min', button: 'Start', done: true, section: { section: 'quant' } },
    ],
    week: { answered: 64, right: 45, days: [-6, -5, -4, -3, -2, -1, 0].map((d, i) => ({ date: day(d), answered: [12, 0, 20, 10, 0, 22, 0][i]! })) },
  }),
  'GET /api/plan': (): T.Plan => ({ test_date: db.v.state.profile?.test_date ?? null, weeks: ['Learn the big leaks', 'Learn the big leaks', 'Timed sections', 'Timed sections', 'Full test', 'Taper'].map((title, i) => ({ start: day(i * 7 - 7), title, now: i === 1, items: [{ text: 'Algebra, 40 new', done: i < 1 }, { text: 'One timed Quant section', done: i < 1 }] })) }),
  'GET /api/answers': (): T.Everything => record(),
  'GET /api/answers/named': (_, __, q): { answers: T.NamedAnswer[] } => ({ answers: (q.get('ids') ?? '').split(',').flatMap((id) => {
    const r = record(), a = r.answers.find((x) => x[0] === id), m = r.misses.find((x) => x.id === id);
    return a ? [{ id, question_id: a[1], scope: a[2], topic_name: GRE.types.find((t) => t.id === a[2])!.name, title: `A made-up question, number ${id.slice(1)}`, missed_at: `${a[3]}T18:00:00Z`, times: 1, state: m?.state ?? null, due_at: m?.due_on ? `${m.due_on}T18:00:00Z` : null, closed_at: m?.closed_on ? `${m.closed_on}T18:00:00Z` : null, cause: m?.cause ?? null, cause_label: GRE.causes.find((c) => c.id === m?.cause)?.label ?? null, note: null, playable: true, url: null, correct: !!a[4], seconds: a[5], timed: !!a[6] }] : [];
  }) }),
  'GET /api/progress': (): T.Progress => ({
    answered: 212, need: 0, misses_a_test: r(14, 11, 18), rule: 'A gap closes on new questions, right on different days, at least one on the clock. A redo never closes one.',
    topics: [
      { scope: 'quant.algebra', name: 'Algebra', section: 'quant', right: 26, answered: 40, accuracy: r(.65, .5, .78), misses_a_test: r(2.4, 1.5, 3.5), need: 0, pace: { yours: 128, test: 104 }, state: 'open', closes: 'Closes with 3 new ones right on 2 days, one timed.', open_misses: 6 },
      { scope: 'verbal.tc_multi', name: 'Text completion', section: 'verbal', right: 30, answered: 44, accuracy: r(.68, .53, .8), misses_a_test: r(1.8, 1.1, 2.6), need: 0, pace: { yours: 74, test: 91 }, state: 'open', closes: 'Closes with 2 new ones right on 2 days.', open_misses: 4 },
      { scope: 'quant.arithmetic', name: 'Arithmetic', section: 'quant', right: 47, answered: 52, accuracy: r(.9, .79, .96), misses_a_test: r(.7, .3, 1.6), need: 0, pace: { yours: 88, test: 104 }, state: 'secure', closes: null, open_misses: 0 },
      { scope: 'verbal.rc', name: 'Reading comprehension', section: 'verbal', right: 2, answered: 3, accuracy: null, misses_a_test: null, need: 7, pace: null, state: 'new', closes: null, open_misses: 1 },
    ],
    weeks: [31, 40, 28, 49, 64].map((answered, i) => ({ start: day(i * 7 - 28), answered, right: Math.round(answered * (.6 + i * .025)) })), scores: db.v.scores,
  }),
  'POST /api/scores': (_, b) => { const s = { total: null, sections: {}, ...b, id: `s${Date.now()}` }; db.v.scores.push(s); db.save(); return s; },
  'DELETE /api/scores/:id': (p) => { db.v.scores = db.v.scores.filter((s) => s.id !== p.id); db.save(); return { ok: true }; },
  'GET /api/notes': (_, __, q) => ({ notes: db.v.notes.filter((n) => !q.get('kind') || n.kind === q.get('kind')) }),
  'POST /api/notes': (_, b) => { const n = { kind: 'note', by: 'you', question_id: null, answer_id: null, topic: null, thread_id: null, ...b, id: `n${Date.now()}`, created_at: ago(0) }; db.v.notes.unshift(n); db.save(); return n; },
  'PATCH /api/notes/:id': (p, b) => { const n = db.v.notes.find((x) => x.id === p.id) ?? gone('That note'); n.text = b.text; db.save(); return n; },
  'DELETE /api/notes/:id': (p) => { db.v.notes = db.v.notes.filter((n) => n.id !== p.id); db.save(); return { ok: true }; },
  'GET /api/feedback': () => ({ feedback: [] }),
  'POST /api/feedback': (_, b): T.Feedback => ({ question_id: null, ...b, id: 'f1', created_at: ago(0), issue_url: `${brand.repo}/issues/new` }),
  'GET /api/sites': (): T.PrepSites => ({ checked: day(0), sites: [
    { id: 'example', name: 'Example Prep', url: 'https://prep.example', ways: ['paste', 'extension', 'shots', 'type'], why: null, steps: ['Open your history.', 'Copy the list and paste it here.'], comes: ['Right or wrong, topic and time'], missing: ['The date'], terms_url: null, tried: false, listed: true, last_at: ago(16), answers: 240, upto: ago(17) },
    { id: 'closed', name: 'Closed Prep', url: 'https://closed.example', ways: ['type'], why: 'Its terms ban copying. Type your totals.', steps: ['Open your progress page.', 'Type right and total for each topic.'], comes: ['Right and total for each topic'], missing: ['Single questions'], terms_url: null, tried: false, listed: true, last_at: null, answers: 0, upto: null },
  ] }),
  'POST /api/sites/key': () => ({ key: 'made-up-key' }),
  'POST /api/log/totals': (_, b) => ({ added: b.rows.reduce((n: number, x: any) => n + x.n, 0), missed: b.rows.reduce((n: number, x: any) => n + x.n - x.right, 0), lower: [], import_id: 'i0' }),
  'POST /api/imports/file': () => { const d = draft(`i${Date.now()}`, 'File'); db.v.imports.unshift(d); db.save(); return { draft: d }; },
  'POST /api/imports/paste': (_, b) => { const d = { ...draft(`i${Date.now()}`, 'Pasted'), source: b.source, undated: true }; db.v.imports.unshift(d); db.save(); return { draft: d }; },
  'GET /api/imports/reader': () => ({ name: 'Claude' }),
  'POST /api/imports/look': () => ({ job: 'mock-fetch' }),
  'GET /api/imports/:id': (p) => db.v.imports.find((x) => x.id === p.id) ?? gone('That import'),
  'POST /api/log': (_, b) => ({ added: b.answers.length, missed: b.answers.filter((a: T.LogOne) => !a.correct).length }),
  'GET /api/imports': () => ({ imports: db.v.imports }),
  'POST /api/imports': (_, b) => { const d = draft(`i${Date.now()}`, b.name); db.v.imports.unshift(d); db.save(); return d; },
  'POST /api/imports/:id/check': (p, b) => { const d = db.v.imports.find((x) => x.id === p.id) ?? gone('That import'); d.mapping = b.mapping; db.save(); return d; },
  'POST /api/imports/:id/save': (p) => { const d = db.v.imports.find((x) => x.id === p.id) ?? gone('That import'); Object.assign(d, { state: 'saved', added: d.ready }); db.save(); return d; },
  'DELETE /api/imports/:id': (p) => { db.v.imports = db.v.imports.filter((x) => x.id !== p.id); db.save(); return { ok: true }; },
  'GET /api/sources': (): T.Sources => ({ official: db.v.sources, sites: [{ name: 'Any prep site', url: '', note: 'Log results, or bring a file.' }] }),
  'POST /api/sources/:id/fetch': (p) => { const s = db.v.sources.find((x) => x.id === p.id) ?? gone('That test'); Object.assign(s, { state: 'ready', questions: 70 }); db.save(); return { job: 'mock-fetch' }; },
  'POST /api/sources/:id/file': () => ({ job: 'mock-fetch' }),
  'DELETE /api/sources/:id': (p) => { const s = db.v.sources.find((x) => x.id === p.id); if (s) Object.assign(s, { state: 'none', questions: 0 }); db.save(); return { ok: true }; },
  'GET /api/connect': (): T.Connect => ({
    clients: [
      { id: 'claude-code', name: 'Claude Code', installed: true, connected: true, last_used_at: ago(1), steps: [{ text: 'Run this once.', command: `claude mcp add ${brand.slug} -- uvx ${brand.slug} mcp` }] },
      { id: 'codex', name: 'Codex', installed: true, connected: false, last_used_at: null, steps: [{ text: 'Run this once.', command: `codex mcp add ${brand.slug} -- uvx ${brand.slug} mcp` }] },
      { id: 'claude-desktop', name: 'Claude app', installed: false, connected: false, last_used_at: null, steps: [{ text: 'Open this file. Claude asks to install it.', file: '/api/connect/claude-desktop/file' }] },
    ],
    chats: [],
  }),
  'POST /api/connect/chats': () => ({ job: 'mock-chats' }),
  'POST /api/connect/chats/:id/keep': () => ({ job: 'mock-kept' }),
  'DELETE /api/connect/chats/:id': () => ({ ok: true }),
};
