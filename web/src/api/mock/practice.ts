/* Made-up answers for Practice, the player, results, Review and Words. One question of every response kind. Owner: web-practice. */
import type * as T from '../types';
import type { Handlers } from './index';
import { ago, gone, keep } from './keep';

type Full = T.Question & T.Reveal;
const source: T.Source = { name: 'Sample', origin: 'original', licence: 'CC BY 4.0' };
const computed: T.Reveal['key_origin'] = { method: 'computed', detail: 'Worked out exactly, then checked a second way.' };
const solved: T.Reveal['key_origin'] = { method: 'blind_solves', detail: 'Three solvers who could not see the key all chose it.' };
const abc = (...t: string[]): T.Choice[] => t.map((text, i) => ({ id: 'ABCDEFG'[i]!, text }));
const base = { exam: 'gre' as const, difficulty: 2, difficulty_basis: 'guess' as const, source, choices: [] as T.Choice[] };
const passage: T.Passage = {
  id: 'demo-tides', kind: 'prose', title: null, parts: [], source,
  body: 'Harbor pilots once kept tide tables in their heads, and many distrusted the printed kind. When the port of Ellery began to publish hourly predictions, the pilots did not object that the numbers were wrong. [They objected that the numbers were right only on average.]{#m1} A table could not know that a week of north wind had held the water out of the bay.\n\nThe port kept both. Predictions went on the wall, and beside each one a pilot chalked what the water had actually done. Within a year the chalk marks had become a second table, one that recorded how the wind changed the first.',
};
const BANK: Full[] = [
  { ...base, id: 'demo-one', section: 'quant', type: 'quant.algebra', subtype: 'inequalities', topic_name: 'Inequalities', response: { kind: 'one' }, stem: 'If $x^2 < x$, which of the following must be true?', choices: abc('$x < 0$', '$0 < x < 1$', '$x > 1$', '$x < 1$ or $x > 2$', '$x = 0$'), key: 'B', key_origin: computed, explanation: { key_step: 'Squaring shrinks only numbers between 0 and 1.', trap: 'Trying whole numbers alone suggests nothing works.', full: '$x^2 < x$ means $x(x - 1) < 0$. The two factors have opposite signs exactly when $0 < x < 1$.', per_choice: { A: 'If $x$ is negative, $x^2$ is positive and larger.', C: 'Above 1, squaring makes a number larger.' } } },
  { ...base, id: 'demo-qc', section: 'quant', type: 'quant.arithmetic', topic_name: 'Arithmetic', response: { kind: 'many' }, directions: 'Pick all that apply.', stem: 'If $n$ is an integer and $n^2$ is divisible by 12, which of these must divide $n$?', choices: abc('2', '3', '4', '6'), key: ['A', 'B', 'D'], key_origin: computed, explanation: { key_step: '12 has one 3 and two 2s, so $n$ needs one of each.', trap: 'Taking 4 because $n^2$ has 4 in it.', full: '$n = 6$ works, since $36 = 3 \\times 12$. So 4 need not divide $n$, while 2, 3 and 6 must.' } },
  { ...base, id: 'demo-number', section: 'quant', type: 'quant.data_analysis', topic_name: 'Data analysis', response: { kind: 'number', form: 'fraction' }, stem: 'Two fair coins are tossed. At least one lands heads. What is the probability that both do?', figure: { kind: 'table', columns: ['First', 'Second'], rows: [['H', 'H'], ['H', 'T'], ['T', 'H'], ['T', 'T']] }, key: { value: '1/3' }, key_origin: computed, explanation: { key_step: 'Three of the four outcomes have a head, and one of those is two heads.', trap: 'Answering 1/2 by picturing the second coin alone.', full: 'The outcomes left are HH, HT and TH. One of the three is HH.' } },
  { ...base, id: 'demo-blanks', section: 'verbal', type: 'verbal.tc_multi', topic_name: 'Text completion', response: { kind: 'blanks', slots: [{ id: 'i', choices: abc('terse', 'ornate', 'candid') }, { id: 'ii', choices: abc('economy', 'excess', 'warmth') }] }, stem: 'Though her letters were famously {{i}}, often a single line, friends never mistook their {{ii}} for coldness.', key: { i: 'A', ii: 'A' }, key_origin: solved, explanation: { key_step: '"Often a single line" defines the first blank, and the second names the same thing.', trap: 'Choosing "warmth" because of "coldness".', full: 'A single line is terse. What could be mistaken for coldness is that economy, not warmth.' } },
  { ...base, id: 'demo-se', section: 'verbal', type: 'verbal.se', topic_name: 'Sentence equivalence', response: { kind: 'many', pick: 2 }, directions: 'Pick the two that give the sentence the same meaning.', stem: 'The committee, usually quick to agree, was surprisingly ____ about the minor change.', choices: abc('divided', 'elated', 'split', 'indifferent', 'thorough', 'brief'), key: ['A', 'C'], key_origin: solved, explanation: { key_step: '"Usually quick to agree" and "surprisingly" call for the opposite.', full: '"Divided" and "split" both mean the group did not agree.' } },
  { ...base, id: 'demo-rc1', section: 'verbal', type: 'verbal.rc', topic_name: 'Reading comprehension', response: { kind: 'one' }, passage, focus: 'm1', stem: 'The marked sentence mainly serves to', choices: abc('say the predictions were badly made', 'state what the pilots thought the tables missed', 'explain why the port stopped using tables', 'show that the pilots had better instruments', 'suggest that averages are useless'), key: 'B', key_origin: solved, explanation: { key_step: 'The next sentence gives the example: a week of wind.', trap: 'Reading a complaint about averages as a claim that the tables were wrong.', full: 'The pilots grant that the numbers are right on average. Their point is what an average leaves out.' } },
  { ...base, id: 'demo-rc2', section: 'verbal', type: 'verbal.rc', topic_name: 'Reading comprehension', response: { kind: 'one', in_passage: true }, passage, stem: 'Select the sentence that says what the chalk marks came to be.', choices: abc('Predictions went on the wall, and beside each one a pilot chalked what the water had actually done.', 'Within a year the chalk marks had become a second table, one that recorded how the wind changed the first.'), key: 'B', key_origin: solved, explanation: { key_step: 'Look for "became".', full: 'The last sentence says the marks had become a second table.' } },
  { ...base, id: 'demo-grid', section: 'quant', type: 'quant.algebra', topic_name: 'Algebra', response: { kind: 'grid', slots: [{ id: 'm', label: 'Maya' }, { id: 'r', label: 'Ravi' }] }, stem: 'Maya and Ravi have 30 stamps in all, and Maya has twice as many as Ravi. Pick how many each has.', choices: abc('10', '15', '20'), key: { m: 'C', r: 'A' }, key_origin: computed, explanation: { key_step: 'Three equal shares make 30.', full: 'One share is 10. Maya has two of them.' } },
  // the other exams, one of each layout the player has to draw
  { ...base, exam: 'lsat', id: 'demo-lr', section: 'lr', type: 'lr.flaw', topic_name: 'Flaw', response: { kind: 'one' }, stem: 'Columnist: Every town that closed its main street to cars last year saw shop sales rise. Sales in our town have been flat for a decade. So if we close our main street to cars, our shop sales will rise too.\n\nThe columnist\'s reasoning is most open to criticism because it', choices: abc('treats a rise in sales as if it were the only aim a town could have', 'overlooks the possibility that those towns closed their streets because sales were already rising', 'assumes that what is true of a town as a whole is true of each shop in it', 'relies on the opinions of shop owners, who are not experts on traffic', 'concludes that sales will fall unless the street is closed'), key: 'B', key_origin: solved, explanation: { key_step: 'Closing came with rising sales. That does not say which came first.', trap: 'A sounds fair, but the columnist never says sales are the only aim.', full: 'The evidence is that two things happened together. If growing towns were the ones with the money and the crowds to close a street, the closing did not cause the growth, and copying it may do nothing here.', per_choice: { A: 'Criticises an aim, not the reasoning.', C: 'No claim about single shops is made.', D: 'No owner is quoted.', E: 'The columnist says sales will rise if it closes, not that they will fall otherwise.' } } },
  { ...base, exam: 'lsat', id: 'demo-compare', section: 'rc', type: 'rc.comparative', topic_name: 'Comparative', response: { kind: 'one' }, passage: { id: 'demo-pair', kind: 'paired', title: null, body: '', source, parts: [{ id: 'a', label: 'Passage A', body: 'A repaired bowl is worth less than a whole one, and most museums hide the join. The case for hiding it is that a visitor came to see the bowl, not its accident. A visible crack pulls the eye, and the eye does not go back.\n\nThere is also a duty to the maker, who did not make a cracked bowl.' }, { id: 'b', label: 'Passage B', body: 'To hide a repair is to lie politely. The bowl was dropped in 1840 and mended by someone who cared enough to do it well; that is part of what the bowl is. A museum that keeps the glaze and erases the mending has chosen one owner over all the others.' }] }, stem: 'The authors would be most likely to disagree about whether', choices: abc('a visible repair changes what a visitor looks at', 'what happened to an object after it was made belongs in how it is shown', 'most museums hide repairs', 'old repairs were done with care', 'whole bowls are worth more than mended ones'), key: 'B', key_origin: solved, explanation: { key_step: 'A owes a duty to the maker alone. B counts the mender and later owners.', full: 'For A the accident is not the bowl. For B it is part of what the bowl is.' } },
  { ...base, exam: 'gmat', id: 'demo-msr', section: 'di', type: 'di.msr', topic_name: 'Multi-source reasoning', response: { kind: 'grid', slots: [{ id: '1', label: 'The spring order cost more than the autumn order.' }, { id: '2', label: 'Rate B applied to the autumn order.' }] }, directions: 'For each statement, choose Yes or No.', passage: { id: 'demo-tabs', kind: 'tabs', title: null, body: '', source, parts: [{ id: 'mail', label: 'Email', body: 'From the stock manager: we order twice a year. In spring we took **400** crates. In autumn we took **650**, because the festival moved.' }, { id: 'rates', label: 'Rates', body: 'Rate A is for orders under 500 crates. Rate B is for 500 or more.', figure: { kind: 'table', columns: ['Rate', 'Per crate'], rows: [['A', '$9.00'], ['B', '$6.00']] } }] }, stem: 'Does each statement follow from the sources?', choices: [{ id: 'Y', text: 'Yes' }, { id: 'N', text: 'No' }], key: { 1: 'N', 2: 'Y' }, key_origin: computed, explanation: { key_step: 'Spring is 400 × \\$9 = \\$3,600. Autumn is 650 × \\$6 = \\$3,900.', trap: 'Comparing the price of a crate and not the whole order.', full: 'Autumn passed 500 crates, so Rate B applied, and the order still cost \\$300 more.' } },
  { ...base, exam: 'sat', id: 'demo-spr', section: 'math', type: 'math.advanced_math', topic_name: 'Advanced math', response: { kind: 'number', form: 'decimal' }, stem: 'The graph of $y = x^2 - 6x + c$ touches the $x$-axis at exactly one point. What is the value of $c$?', figure: { kind: 'plot', functions: [{ expr: 'x^2 - 6x + 9' }], x: { min: -1, max: 7 }, y: { min: -1, max: 9 } }, key: { value: '9' }, key_origin: computed, explanation: { key_step: 'One point means a discriminant of zero: $36 - 4c = 0$.', trap: 'Answering 3, which is the $x$ of the point.', full: '$x^2 - 6x + 9 = (x - 3)^2$, which is zero only at $x = 3$.' } },
  { ...base, exam: 'act', id: 'demo-english', section: 'english', type: 'english.conventions', topic_name: 'Conventions', response: { kind: 'one' }, passage: { id: 'demo-ferry', kind: 'prose', title: 'The Last Ferry', parts: [], source, body: 'The ferry left at nine, or it did not leave at all. My grandfather, who had run the engine for thirty [years, he said]{#u1} the river decided. On still nights we could hear the bell from the far bank before we saw the light.' }, focus: 'u1', stem: 'Which choice is best for the underlined words?', choices: abc('NO CHANGE', 'years, said', 'years said', 'years; he said'), key: 'B', key_origin: solved, explanation: { key_step: '"My grandfather" is already the subject, so "he" repeats it.', trap: 'Dropping the comma that closes "who had run the engine for thirty years".', full: 'The clause between the commas can be lifted out: "My grandfather said the river decided."' } },
  { ...base, exam: 'gre', id: 'demo-write', section: 'verbal', type: 'verbal.rc', topic_name: 'Writing', response: { kind: 'text' }, stem: 'In two sentences, say what would weaken the claim that the port\'s tables were useless.', key: { value: 'Any evidence that pilots used the printed times and adjusted them.' }, key_origin: solved, explanation: { key_step: 'Show the tables being used and being right enough to matter.', full: 'For example: pilots checked the printed time first and changed it only for wind.' } },
];
const pub = ({ key: _k, explanation: _e, key_origin: _o, ...q }: Full): T.Question => q;
const rev = (q: Full): T.Reveal => ({ key: q.key, explanation: q.explanation, key_origin: q.key_origin });
const full = (id: string): Full => BANK.find((q) => q.id === id) ?? gone('That question');
const same = (g: T.Given | null, k: T.Key): boolean => {
  const n = (s: string) => { const [a, b] = s.split('/').map(Number); return b ? a! / b : a!; };
  if (g === null) return false;
  if (typeof k === 'object' && 'value' in k && typeof k.value === 'string') return Math.abs(n(String(g)) - n(k.value)) < 1e-9;
  if (Array.isArray(k)) return Array.isArray(g) && [...g].sort().join() === [...k].sort().join();
  return typeof k === 'string' ? g === k : Object.entries(k).every(([s, v]) => (g as Record<string, string>)[s] === v);
};

const WORDS: [string, string, string][] = [['laconic', 'using few words', 'His laconic reply was one word long.'], ['equivocal', 'open to more than one reading', 'The results were equivocal, so they ran it again.'], ['obdurate', 'refusing to change', 'She stayed obdurate through every appeal.'], ['prosaic', 'ordinary, without imagination', 'The cause turned out to be prosaic: a loose wire.']];
const db = keep('practice', () => ({
  sets: {} as Record<string, T.PracticeSet & { blind: Record<number, T.Given | null> }>,
  done: 0,
  misses: BANK.slice(0, 4).map((q, i): T.Miss => ({ id: `m${i}`, question_id: q.id, scope: q.type, topic_name: q.topic_name, title: q.stem.slice(0, 70), missed_at: ago(i + 1), times: i === 0 ? 2 : 1, state: i === 0 ? 'resting' : 'due', due_at: ago(i - 1), cause: i === 1 ? 'CONSTRAINT_MISSED' : null, cause_label: i === 1 ? 'Missed a condition' : null, note: null, playable: true, url: null })),
  words: WORDS.map(([word, meaning, ex], i): T.Word => ({ id: `gre:${word}`, word, pos: 'adj', meaning, examples: [ex], near: [], list: 'Common 1', origin: 'pack', state: i < 2 ? 'learning' : 'new', due_at: i < 2 ? ago(0) : null })),
}));
const LEFT = 33;
const next = (scope: string): T.NextStep[] => [{ do: 'new', scope: 'quant', label: '33 new in Quant', n: 33 }, { do: 'redo', scope, label: 'Redo 4 misses', n: 4 }, { do: 'make', scope, label: 'Make 5 new ones', n: 5 }];
const deal = (title: string, b: Partial<T.StartSet>, qs: Full[], section: T.Section | null): T.PracticeSet => {
  const s = {
    id: b.request ?? `set${Date.now()}`, title, scope: b.scope ?? null, intent: b.intent ?? 'new', opened_at: ago(0), closed_at: null, short: 0, next: [], section, blind: {},
    cards: qs.map((q, pos): T.Card => ({ pos, question: pub(q), state: 'waiting', met: b.intent === 'redo' ? { at: ago(3), correct: false } : null, passage_met: false, given: null, correct: null, reveal: null, flagged: false, struck: [], marks: [], seconds: 0 })),
  };
  db.v.sets[s.id] ??= s;
  db.save();
  return view(s.id);
};
const get = (id?: string) => db.v.sets[id!] ?? gone('That set');
const view = (id?: string): T.PracticeSet => { const { blind: _, ...s } = get(id); if (s.section) s.section.now = ago(0); return s; };
const result = (id?: string): T.Result => {
  const s = get(id);
  const right = s.cards.filter((c) => same(c.given, full(c.question.id).key)).length;
  const answered = s.cards.filter((c) => c.given !== null).length;
  const left = Math.max(0, LEFT - db.v.done);
  const by = Map.groupBy(s.cards, (c) => c.question.type);
  return {
    set: { id: s.id, title: s.title, scope: s.scope, intent: s.intent, closed_at: s.closed_at }, right, answered, total: s.cards.length, seconds: s.cards.reduce((n, c) => n + c.seconds, 0),
    timed: s.section ? { right, blind_right: s.section.state === 'done' && Object.keys(s.blind).length ? s.cards.filter((c) => same(s.blind[c.pos] ?? c.given, full(c.question.id).key)).length : null, allowed: s.section.seconds } : null,
    topics: [...by].map(([scope, cs]) => ({ scope, name: cs[0]!.question.topic_name, right: cs.filter((c) => same(c.given, full(c.question.id).key)).length, answered: cs.length })),
    cards: s.cards.map((c) => ({ pos: c.pos, question_id: c.question.id, correct: c.given === null ? null : same(c.given, full(c.question.id).key), seconds: c.seconds, flagged: c.flagged, answer_id: c.given === null ? null : `a${c.pos}`, ...(s.section ? { blind_correct: same(s.blind[c.pos] ?? c.given, full(c.question.id).key) } : {}) })),
    more: left ? { scope: 'quant.algebra', n: 10, left, label: `10 more new, Algebra (${left} left)` } : null, next: next('quant.algebra'),
  };
};
const card = (id: string, front: string, back: string, due: boolean): T.StudyCard => ({ id, scope: 'quant.algebra', topic_name: 'Algebra', kind: 'rule', front, back, example: null, state: due ? 'learning' : 'new', due_at: due ? ago(1) : null, due });
const CARDS = [card('c1', 'What is $a^0$ when $a \\ne 0$?', '$1$', true), card('c2', 'What does dividing by a negative do to an inequality?', 'It turns the sign around.', false)];
const topic = (scope: string, name: string, n: number, right: number, answered: number, children: T.Topic[] = []): T.Topic => ({ scope, name, section: scope.split('.')[0]!, new: n, variant: 12, redo: 4, again: answered, right, answered, make: scope.startsWith('quant') ? 'instant' : 'ai', ways: [{ way: 'timed' }, { way: 'tutor' }], children });

export const practice: Handlers = {
  'GET /api/ways': () => ({ cards: { total: 2, due: 1, new: 1, learning: 1, known: 0 }, days: [] }),
  'GET /api/ways/cards': (): T.StudyCards => ({ scope: '', name: 'GRE', counts: { total: 2, due: 1, new: 1, learning: 1, known: 0 }, next_due: null, cards: CARDS }),
  'POST /api/ways/cards/:id/grade': (p): T.StudyCard => ({ ...CARDS.find((c) => c.id === p.id)!, state: 'learning', due: false, due_at: ago(-3) }),
  'GET /api/ways/spot': (): T.SpotRound => ({ round: `r${Date.now()}`, scope: 'quant.algebra', name: 'Algebra', ask: 'Which tool fits first?', options: [{ id: 'factor', name: 'Factor' }, { id: 'substitute', name: 'Substitute' }], best: null, items: [{ id: 'sp1', text: '$x^2 - 9 = 0$', met: null }, { id: 'sp2', text: '$y = 2x$ and $x + y = 12$', met: ago(4) }] }),
  'POST /api/ways/spot/:id': (p, b): T.SpotChecked => { const answer = p.id === 'sp1' ? 'factor' : 'substitute'; return { correct: b.given === answer, answer, why: 'The shape of it says so.', best: null }; },
  'POST /api/ways/lesson': (_, b) => deal('Lesson', { ...b, intent: 'pick' }, BANK.slice(0, 3), null),
  'POST /api/sets/:id/step': (): T.Guide => gone('That step'),
  'POST /api/ways/build/count': () => ({ n: 8, by: {} }),
  'POST /api/ways/build': (_, b) => deal('Your set', { ...b, intent: b.intent }, BANK.slice(0, Math.min(8, b.n)), null),
  'POST /api/tests': () => ({ id: 'own-demo' }),
  'DELETE /api/tests/:id': () => ({ ok: true }),
  'GET /api/ways/test': (): T.TestOffer => ({ sections: 4, questions: 54, minutes: 88, short: [] }),
  'GET /api/topics/:scope': (p): T.TopicPage => ({ topic: topic(String(p.scope), 'Algebra', 20, 12, 18), about: 'What a topic is about, in a line.', method: ['Read it', 'Name it', 'Solve it'], lessons: [], parent: null, section_name: 'Quant', siblings: [], pace: { yours: 92, test: 105 },
    looks: Array.from({ length: 18 }, (_, i) => ({ at: ago(20 - i), correct: i % 3 > 0, seconds: 90, timed: false })), traps: [], trap_cards: [],
    questions: BANK.slice(0, 5).map((q, i) => ({ id: q.id, scope: q.type, name: q.topic_name, level: q.difficulty, state: i < 2 ? 'right' : 'new', title: i < 2 ? q.stem : null, passage: null, official: false, at: i < 2 ? ago(i) : null, seconds: i < 2 ? 80 : null, timed: false, helped: false, answer_id: null })) }),
  'GET /api/practice': (): T.Practice => ({
    sections: [
      { id: 'quant', name: 'Quantitative Reasoning', topics: [topic('quant.algebra', 'Algebra', 33, 26, 40, [topic('quant.algebra.inequalities', 'Inequalities', 23, 9, 18), topic('quant.algebra.linear', 'Linear equations', 10, 17, 22)]), topic('quant.arithmetic', 'Arithmetic', 41, 47, 52), topic('quant.data_analysis', 'Data analysis', 28, 8, 11)] },
      { id: 'verbal', name: 'Verbal Reasoning', topics: [topic('verbal.tc_multi', 'Text completion', 38, 30, 44), topic('verbal.se', 'Sentence equivalence', 36, 0, 0), topic('verbal.rc', 'Reading comprehension', 0, 2, 3)] },
    ],
    cards: { total: 0, due: 0, new: 0, learning: 0, known: 0 },
    open: Object.values(db.v.sets).filter((s) => !s.closed_at).map((s) => ({ id: s.id, title: s.title, left: s.cards.filter((c) => c.state !== 'answered').length, total: s.cards.length, opened_at: s.opened_at, timed: !!s.section })),
  }),
  'GET /api/tests': () => ({ tests: [{ id: 'ets-pt1', name: 'ETS Practice Test 1', source: { ...source, name: 'ETS', origin: 'official' }, ours: false, sections: [{ id: 'q1', section: 'quant', name: 'Quant 1', minutes: 35, questions: 25, taken_at: null, right: null }, { id: 'v1', section: 'verbal', name: 'Verbal 1', minutes: 30, questions: 25, taken_at: ago(9), right: 18 }] } satisfies T.WholeTest] }),
  'POST /api/practice/make': () => ({ job: 'mock-make' }),      // home.ts answers the job
  'GET /api/sets': () => ({ sets: [] }),
  'POST /api/sets': (_, b: T.StartSet) => b.scope === 'verbal.rc' && b.intent === 'new'
    ? { id: '', title: 'Reading comprehension', scope: b.scope, intent: b.intent, opened_at: ago(0), closed_at: null, cards: [], short: b.n ?? 10, next: next(b.scope), section: null } satisfies T.PracticeSet
    : deal(b.intent === 'first' ? 'First set' : b.intent === 'redo' ? 'Redo' : BANK.find((q) => b.scope && q.type.startsWith(b.scope))?.topic_name ?? 'Mixed', b, b.ids ? b.ids.map(full) : BANK.slice(0, b.n ?? 8), null),
  'GET /api/sets/:id': (p) => view(p.id),
  'POST /api/sets/:id/shown': (p, b) => { const c = get(p.id).cards[b.pos]!; if (c.state === 'waiting') c.state = 'shown'; db.save(); return { ok: true }; },
  'POST /api/sets/:id/answer': (p, b: T.SendAnswer): T.Checked => {
    const s = get(p.id), c = s.cards[b.pos]!, q = full(c.question.id), live = s.section && s.section.state !== 'done';
    const given = b.given ?? (b.clear ? null : c.given);
    if (s.section?.state === 'blind') s.blind[b.pos] = c.blind_given = given;
    else Object.assign(c, { given, seconds: b.seconds, state: 'answered', answer_id: `a${b.pos}` });
    if (!live) { Object.assign(c, { correct: same(given, q.key), reveal: rev(q) }); db.v.done++; }
    db.save();
    const k = q.key as Record<string, string>, g = b.given as Record<string, string>;
    return { saved: true, answer_id: `a${b.pos}`, correct: live ? null : c.correct, parts: !live && 'slots' in q.response ? Object.fromEntries(q.response.slots.map((x) => [x.id, g?.[x.id] === k[x.id]])) : {}, reveal: live ? null : c.reveal, left: s.cards.filter((x) => x.state !== 'answered').length };
  },
  'POST /api/sets/:id/reveal': (p, b) => { const c = get(p.id).cards[b.pos]!; c.reveal = rev(full(c.question.id)); db.save(); return c.reveal; },
  'PATCH /api/sets/:id/cards/:pos': (p, b) => { Object.assign(get(p.id).cards[Number(p.pos)]!, b); db.save(); return { ok: true }; },
  'POST /api/sets/:id/close': (p) => { get(p.id).closed_at = ago(0); db.save(); return result(p.id); },
  'GET /api/sets/:id/result': (p) => result(p.id),
  'POST /api/sections': (_, b: T.StartSection) => deal('Timed section', { request: b.request, intent: 'test' }, BANK, { id: b.request, section: b.section, name: 'Timed section', state: 'ready', seconds: 720, now: ago(0), deadline_at: null, tools: ['calculator', 'graphing'] }),
  'POST /api/sections/:id/start': (p) => { const s = get(p.id).section!; if (s.state === 'ready') Object.assign(s, { state: 'running', now: ago(0), deadline_at: ago(-s.seconds / 86400) }); db.save(); return s; },
  'POST /api/sections/:id/finish': (p, b) => {
    const s = get(p.id);
    s.section!.state = b.blind ? 'blind' : 'done';
    if (!b.blind) { s.closed_at = ago(0); for (const c of s.cards) { const q = full(c.question.id); Object.assign(c, { reveal: rev(q), correct: c.given === null ? null : same(c.given, q.key) }); } }
    db.save();
    return view(p.id);
  },
  'POST /api/review/prove': (_, b): T.PracticeSet => { const start = practice['POST /api/sets']!; return start({}, { intent: 'new', n: b.n, request: b.request }, new URLSearchParams()) as T.PracticeSet; },
  'GET /api/review': (_, __, q): T.Review => {
    const want = q.get('state') ?? 'due', n = (s: string) => db.v.misses.filter((m) => m.state === s).length;
    return { due: n('due'), resting: n('resting'), closed: n('closed'), misses: db.v.misses.filter((m) => want === 'all' || m.state === want), patterns: [{ cause: 'CONSTRAINT_MISSED', label: 'Missed a condition', n: 3 }] };
  },
  'GET /api/review/:id': (p) => { const miss = db.v.misses.find((m) => m.id === p.id) ?? gone('That miss'); return { miss, page: page(miss.question_id) }; },
  'PATCH /api/review/:id': (p, b) => { const m = db.v.misses.find((x) => x.id === p.id) ?? gone('That miss'); Object.assign(m, b); db.save(); return m; },
  'GET /api/questions/:id': (p) => page(p.id!),
  'POST /api/questions/:id/like': (_, b) => ({ set: deal('One like it', { request: b.request, intent: 'pick' }, [BANK[7]!], null) }),
  'GET /api/words': (): T.Words => ({ counts: { due: 2, new: 2, learning: 2, known: 0 }, lists: [{ name: 'Common 1', total: 4, known: 0 }], words: db.v.words, total: db.v.words.length }),
  'POST /api/words': (_, b) => { const words = b.words.map((w: { word: string }): T.Word => ({ pos: null, meaning: null, examples: [], near: [], list: b.list ?? null, origin: 'you', state: 'new', due_at: null, ...w, id: `gre:${w.word}` })); db.v.words.push(...words); db.save(); return { added: words.length, already: 0, words }; },
  'GET /api/words/next': () => ({ words: db.v.words.filter((w) => w.state !== 'known') }),
  'POST /api/words/:id/grade': (p, b) => { const w = db.v.words.find((x) => x.id === p.id) ?? gone('That word'); w.state = b.grade === 'good' ? 'known' : 'learning'; db.save(); return w; },
  'PATCH /api/words/:id': (p, b) => { const w = db.v.words.find((x) => x.id === p.id) ?? gone('That word'); Object.assign(w, b); db.save(); return w; },
};
const page = (id: string): T.QuestionPage => ({ question: pub(full(id)), reveal: null, history: [{ answer_id: 'a0', at: ago(3), given: null, correct: false, seconds: 96, timed: false }], notes: [], hidden: 'redo_due' });
