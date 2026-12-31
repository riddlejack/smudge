import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { api, ApiError } from '../../api/client';
import type { Card, Checked, PracticeSet, Question, State } from '../../api/types';
import { AppState } from '../../shell/app-state';
import { compile, show } from './calc';
import { clock, drop, missing, pick, say, targets, tidy } from './given';
import { verdict } from './Explain';
import { add, clear, findText } from './marks';
import { countedOf, halvesOf, realOf, scoreOf } from './parts';
import { Player } from './Player';
import { second } from './Result';
import { merge, nextOpen, saver } from './run';
import { short } from './Text';
import { parseWords } from './Words';

const q = (r: Question['response'], more: Partial<Question> = {}): Question => ({ id: 'q', exam: 'gre', section: 'quant', type: 'quant.algebra', topic_name: 'Algebra', difficulty: 2, difficulty_basis: 'guess', response: r, stem: 'Which?', choices: ['A', 'B', 'C'].map((id) => ({ id, text: `choice ${id}` })), source: { name: 'x', origin: 'original' }, ...more });
const blanks = q({ kind: 'blanks', slots: [{ id: 'i', choices: [{ id: 'A', text: 'terse' }, { id: 'B', text: 'long' }] }, { id: 'ii', choices: [{ id: 'A', text: 'economy' }, { id: 'B', text: 'warmth' }] }] });

test('the ends of a scale are never called a likely range', () => {
  expect(scoreOf({ total: 163, sections: {}, low: 120, high: 180 })).toBe('Score 163 on a scale of 120 to 180');
});

test('a section says what the real one holds, and a short one says it is short', () => {
  const real = { questions: 27, minutes: 35, says: '4 passages with 5 to 8 questions each', unlike: [], full: true };
  expect(realOf(real, 27)).toEqual(['Like the real one: 27 questions in 35 minutes. 4 passages with 5 to 8 questions each.']);
  expect(realOf({ ...real, full: false, unlike: ['It adapts.'] }, 15)).toEqual([expect.stringMatching(/^This is shorter than the real one, which has 27 .* so this has 15 at the same pace\.$/), 'It adapts.']);
});
test('the unscored section is named at the end and left out of the total', () => {
  const x = (name: string, right: number, unscored = false) => ({ id: name, section: 'lr', name, minutes: 35, questions: 25, taken_at: 'x', right, ...(unscored && { unscored }) });
  expect(countedOf({ id: 't', name: 'T', ours: true, source: { name: 'T', origin: 'original' }, sections: [x('A', 20), x('B', 10, true), x('C', 15)] } as Parameters<typeof countedOf>[0])).toEqual({ right: 35, of: 50, extra: 'B' });
});
test('only a short text sits above its question on a phone', () => {
  const p = (n: number, kind: 'prose' | 'paired' | 'tabs' = 'prose') => ({ id: 'p', kind, body: 'word '.repeat(n), parts: [], source: { name: 'x', origin: 'original' as const } });
  expect([short(p(150)), short(p(160)), short(p(161)), short(p(40, 'tabs'))]).toEqual([true, true, false, false]);
  expect(short({ ...p(0, 'paired'), parts: [{ id: 'a', label: 'Text 1', body: 'word '.repeat(100) }, { id: 'b', label: 'Text 2', body: 'word '.repeat(100) }] })).toBe(false);
});

describe('answers', () => {
  test('a third pick on a pick-two question swaps, and says so', () => {
    expect(pick(q({ kind: 'many', pick: 2 }), ['A', 'B'], 'C')).toEqual({ given: ['B', 'C'], note: 'Two only, so A is off.' });
    expect(pick(q({ kind: 'many' }), ['A', 'B'], 'C').given).toEqual(['A', 'B', 'C']);
    expect(pick(q({ kind: 'many' }), ['A'], 'A').given).toBeNull();
  });
  test('what is missing is said in words', () => {
    expect(missing(q({ kind: 'one' }), null)).toBe('Pick an answer first.');
    expect(missing(q({ kind: 'many', pick: 2 }), ['A'])).toBe('Pick one more.');
    expect(missing(blanks, { i: 'A' })).toBe('One blank to fill.');
    expect(missing(blanks, { i: 'A', ii: 'B' })).toBeNull();
    expect(missing(q({ kind: 'number', form: 'fraction' }), '3/')).toBe('Fill both boxes.');
    for (const ok of ['3/4', '-2', '.75', '1,200', '-3/4']) expect(missing(q({ kind: 'number' }), ok)).toBeNull();
    for (const no of ['x', '.', '3//4']) expect(missing(q({ kind: 'number' }), no)).not.toBeNull();
  });
  test('blanks are lettered on across the blanks', () => {
    expect(targets(blanks).map((t) => t.letter + t.slot + t.id)).toEqual(['AiA', 'BiB', 'CiiA', 'DiiB']);
    expect(say(blanks, { i: 'B', ii: 'A' })).toBe('B, C');
    expect(say(q({ kind: 'number', before: '$' }), { value: '3/4' })).toBe('$3/4');
  });
  test('striking a pick drops it', () => {
    expect(drop(q({ kind: 'one' }), 'B', 'B')).toBeNull();
    expect(drop(blanks, { i: 'A', ii: 'B' }, 'A', 'i')).toEqual({ ii: 'B' });
  });
  test('small words', () => {
    expect([clock(119.7), clock(59.6), clock(3725)]).toEqual(['2:00', '1:00', '1:02:05']);
    expect(tidy('If $n$ is even and $n^2')).toBe('If $n$ is even…');
    expect(tidy('![A graph of y](/api/sources/x/files/1.png) Which line is it?')).toBe('A graph of y Which line is it?');
    expect(tidy('$-1 < x < 0$ | Quantity A | Quantity B | |:---:|:---:| | $x^3$ | $x^4$…')).toBe('$-1 < x < 0$ Compare $x^3$ and $x^4$…');
    expect(tidy('If $|x| < 5$, what is $x$?')).toBe('If $|x| < 5$, what is $x$?');
    expect(tidy('Letters were {{i}}, often sho')).toBe('Letters were ____, often…');
    expect(parseWords('laconic: using few words\nobdurate, terse\n\nwell-worn')).toEqual([{ word: 'laconic', meaning: 'using few words' }, { word: 'obdurate' }, { word: 'terse' }, { word: 'well-worn' }]);
  });
});

test('calculator', () => {
  const f = (s: string, x = 0) => show(compile(s)(x));
  expect([f('0.1+0.2'), f('2+3×4'), f('-2^2'), f('2(3+1)'), f('√(2)^2'), f('1,200÷4'), f('2x^2-1', 3), f('5!'), f('20%×50'), f('1/0'), f('2^-1')]).toEqual(['0.3', '14', '-4', '8', '2', '300', '17', '120', '10', 'No answer', '0.5']);
  for (const bad of ['', '2+', '(', '2)', 'zebra']) expect(() => compile(bad)).toThrow();
});

test('highlights join, split and find sentences', () => {
  expect(add([{ start: 0, end: 5 }, { start: 20, end: 25 }], { start: 4, end: 10 })).toEqual([{ start: 0, end: 10 }, { start: 20, end: 25 }]);
  expect(clear([{ start: 0, end: 10 }], { start: 3, end: 6 })).toEqual([{ start: 0, end: 3 }, { start: 6, end: 10 }]);
  const box = document.createElement('div');
  box.innerHTML = '<p>One went. <em>Two</em> stayed\n here.</p>';
  expect(findText(box, 'Two stayed here.')).toEqual({ start: 10, end: 27 });
  expect(findText(box, 'Three left.')).toBeNull();
});

test('a save waits out a lost server, keeps the newest, and gives up on a refusal', async () => {
  const seen: string[] = [], trouble: (number | null)[] = [];
  let down = true;
  const s = saver((e) => trouble.push(e ? e.status : null), 1);
  const send = (v: string, status = 0) => async () => { if (down || status) { down = false; throw new ApiError(status, 'no'); } seen.push(v); };
  s.push('a', send('old')); s.push('a', send('new')); s.push('b', send('late', 409));
  expect(await s.flush(500)).toBe(true);
  expect(seen).toEqual(['new']);
  expect(trouble).toContain(0);
  expect(trouble).toContain(409);
});

/* ---------- the player itself ---------- */
const card = (pos: number, more: Partial<Card> = {}): Card => ({ pos, question: q({ kind: 'one' }, { id: `q${pos}` }), state: 'waiting', met: null, passage_met: false, given: null, correct: null, reveal: null, flagged: false, struck: [], marks: [], seconds: 0, ...more });
const set = (more: Partial<PracticeSet> = {}): PracticeSet => ({ id: 's', title: 'Algebra', scope: 'quant.algebra', intent: 'new', opened_at: '', closed_at: null, cards: [card(0), card(1)], short: 0, next: [], section: null, ...more });
const checked = (correct: boolean): Checked => ({ saved: true, answer_id: 'a1', correct, parts: {}, left: 1, reveal: { key: 'B', explanation: { key_step: 'The step.' }, key_origin: { method: 'computed', detail: 'Worked out.' } } });
const state = { profile: { exam: 'gre' }, exam: { name: 'GRE', sections: [], causes: [], types: [] }, settings: { time_factor: 1 } } as unknown as State;
let root: Root, box: HTMLElement;
const draw = async (s: PracticeSet) => { vi.spyOn(api, 'set').mockResolvedValue(s); await act(async () => root.render(<AppState state={state} setState={() => {}}><Player id="s" /></AppState>)); };
const tap = (el: Element | null | undefined) => act(async () => { (el as HTMLElement).click(); });
const main = () => box.querySelector<HTMLButtonElement>('.pl-go')!;
const line = () => box.querySelector('.pl-line')!.textContent;
const key = (k: string, o: KeyboardEventInit = {}, on: Element = document.body) => act(async () => { on.dispatchEvent(new KeyboardEvent('keydown', { key: k, code: `Key${k.toUpperCase()}`, bubbles: true, cancelable: true, ...o })); });

describe('player', () => {
  beforeEach(() => {
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
    history.replaceState(null, '', '/set/s');
    Element.prototype.scrollTo ??= () => {}; Element.prototype.scrollBy ??= () => {};
    box = document.body.appendChild(document.createElement('div')); root = createRoot(box);
    vi.spyOn(api, 'shown').mockResolvedValue({ ok: true }); vi.spyOn(api, 'card').mockResolvedValue({ ok: true });
  });
  afterEach(async () => { await act(async () => root.unmount()); box.remove(); vi.restoreAllMocks(); });

  test('it asks once about an answer before the choices, and keeps what they said', async () => {
    const keep = vi.spyOn(api, 'settings').mockResolvedValue(state), wordy = (p: number) => card(p, { question: { ...q({ kind: 'one' }, { id: `w${p}` }), predict: true } });
    const pick = (t: string) => tap([...box.querySelectorAll('button')].find((b) => b.textContent === t));
    await draw(set({ cards: [wordy(0), wordy(1)] }));
    expect(box.querySelector('.pl-once')).not.toBeNull();
    expect(main().disabled).toBe(true);
    await key('a');
    expect(main().disabled).toBe(true);                                // no choice is picked behind the question
    await pick('No, just show the choices');
    expect(keep).toHaveBeenCalledWith({ predict: 'off' });
    expect(box.querySelector('.pl-once, .pl-expect')).toBeNull();
    expect(main().disabled).toBe(false);
  });
  test('Check without an answer says what is missing and sends nothing', async () => {
    const send = vi.spyOn(api, 'answer');
    await draw(set());
    await tap(main());
    expect(line()).toBe('Pick an answer first.');
    expect(send).not.toHaveBeenCalled();
  });
  test('a short set says what it is short of: misses in a redo, not new questions', async () => {
    await draw(set({ short: 8 }));
    expect(line()).toBe('Only 2 new questions left here.');
    await act(async () => root.unmount()); root = createRoot(box);
    await draw(set({ intent: 'redo', short: 8 }));
    expect(line()).toBe('Only 2 misses to redo now.');
  });
  test('Check becomes Next in the same place, and the choices lock', async () => {
    const send = vi.spyOn(api, 'answer').mockResolvedValue(checked(false));
    await draw(set());
    await tap(box.querySelectorAll('.ch-pick')[2]);
    const before = main();
    await tap(before);
    expect(main()).toBe(before);
    expect(before.textContent).toBe('Next');
    expect(line()).toBe('Missed. The answer is B.');
    expect(send.mock.calls[0]![1]).toMatchObject({ pos: 0, given: 'C' });
    expect([...box.querySelectorAll<HTMLButtonElement>('.ch-pick')].every((b) => b.disabled)).toBe(true);
    await tap(main());
    expect(box.querySelector('.pl-no')!.textContent).toContain('Question 2');
  });
  test('a failed check keeps the answer, says so, and sends the same request again', async () => {
    const send = vi.spyOn(api, 'answer').mockRejectedValueOnce(new ApiError(0, 'The app is not running.', 'Start it again.')).mockResolvedValue(checked(true));
    await draw(set());
    await key('b');
    await tap(main());
    expect(box.querySelector('[role=alert]')!.textContent).toContain('Not saved yet. The app is not running. Start it again');
    await tap(main());
    expect(send.mock.calls[0]![1].request).toBe(send.mock.calls[1]![1].request);
    expect(line()).toBe('Right.');
    expect(box.querySelector('[role=alert]')).toBeNull();
  });
  test('keys: a letter picks, Shift strikes out and drops the pick, Enter on a picked choice checks', async () => {
    const send = vi.spyOn(api, 'answer').mockResolvedValue(checked(true));
    await draw(set());
    await key('b');
    expect(box.querySelector('.ch[data-on]')!.textContent).toContain('choice B');
    await key('B', { shiftKey: true });
    expect(box.querySelector('.ch[data-on]')).toBeNull();
    expect(box.querySelector('.ch[data-out]')!.textContent).toContain('choice B');
    await key('b');
    expect(box.querySelector('.ch[data-out]')).toBeNull();
    await key('Enter', {}, box.querySelector('.ch[data-on] .ch-pick')!);
    expect(send).toHaveBeenCalledTimes(1);
  });
  test('a timed section shows no key, saves each pick, and turns the tutor off', async () => {
    const now = new Date().toISOString();
    const send = vi.spyOn(api, 'answer').mockResolvedValue({ ...checked(false), correct: null, reveal: null });
    await draw(set({ section: { id: 's', section: 'quant', name: 'Quant', state: 'running', seconds: 600, now, deadline_at: new Date(Date.now() + 6e5).toISOString(), tools: ['calculator'] } }));
    await key('a'); await key('c');
    expect(send.mock.calls.map((c) => c[1].given)).toEqual(['A', 'C']);
    expect(main().textContent).toBe('Next');
    expect(box.querySelector('.explain')).toBeNull();
    expect([...box.querySelectorAll('.pl-tool')].some((b) => b.textContent === 'Ask')).toBe(false);
    await tap(main()); await tap(main());
    expect(box.querySelector('h1')!.textContent).toBe('Finish the section?');
    expect(box.querySelector('.page-head p')!.textContent).toContain('1 of 2 answered');
  });
  test('turning pages sends the time and never an answer, so a second tab cannot wipe the first one', async () => {
    const now = new Date().toISOString();
    const send = vi.spyOn(api, 'answer').mockResolvedValue({ ...checked(false), correct: null, reveal: null });
    const running = { id: 's', section: 'quant', name: 'Quant', state: 'running' as const, seconds: 600, now, deadline_at: new Date(Date.now() + 6e5).toISOString(), tools: [] };
    await draw(set({ section: running }));
    const clock = vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 5000);
    await key('ArrowRight');
    clock.mockRestore();
    expect(send).toHaveBeenCalledTimes(1);
    expect(send.mock.calls[0]![1]).not.toHaveProperty('given');
    // Back in this tab: what the other one answered is here.
    vi.spyOn(api, 'set').mockResolvedValue(set({ section: running, cards: [card(0, { given: 'B' }), card(1, { given: 'A' })] }));
    await act(async () => { dispatchEvent(new Event('focus')); await new Promise((r) => setTimeout(r, 60)); });
    expect(box.querySelector('.ch[data-on]')!.textContent).toContain('choice A');
  });
  test('an answer not checked yet is saved, and comes back', async () => {
    const save = vi.spyOn(api, 'card').mockResolvedValue({ ok: true });
    await draw(set());
    await key('c');
    expect(save.mock.calls.at(-1)).toMatchObject(['s', 0, { given: 'C' }]);
    await act(async () => root.unmount());
    box.remove(); box = document.body.appendChild(document.createElement('div')); root = createRoot(box);
    await draw(set({ cards: [card(0, { given: 'C', state: 'shown', seconds: 15 }), card(1)] }));
    expect(box.querySelector('.ch[data-on]')!.textContent).toContain('choice C');
    expect(box.querySelector('.pl-clock')!.textContent).toBe('0:15');
  });
  test('a pick here is not lost to an older copy of the set', () => {
    const mine = set({ cards: [card(0, { given: 'A' }), card(1)] }), theirs = set({ cards: [card(0), card(1, { state: 'answered', given: 'B', correct: true })] });
    expect(merge(mine, theirs).cards.map((c) => c.given)).toEqual(['A', 'B']);
  });
  test('time up: nothing more can be answered', async () => {
    await draw(set({ section: { id: 's', section: 'quant', name: 'Quant', state: 'running', seconds: 600, now: new Date().toISOString(), deadline_at: new Date(Date.now() - 1000).toISOString(), tools: [] } }));
    expect(box.querySelector('h1')!.textContent).toBe('Time');
    expect(box.querySelector('.ch-pick')).toBeNull();
  });
  test('a reload opens the first question not done', async () => {
    await draw(set({ cards: [card(0, { state: 'answered', given: 'B', correct: true }), card(1)] }));
    expect(box.querySelector('.pl-no')!.textContent).toContain('Question 2');
    expect(nextOpen([card(0), card(1, { state: 'answered' })], 1, 'untimed')).toBe(0);
  });
});

describe('words that must not mislead', () => {
  const c = (correct: boolean | null, blind_correct: boolean | null) => ({ pos: 0, question_id: 'q', correct, blind_correct, seconds: 20, flagged: false, answer_id: null });
  test('the clock is blamed only for blank or rushed answers', () => {
    expect(second({ right: 1, blind_right: 2, allowed: 600, looked_again: 2, fixed: 1, rushed: 0 }, [c(false, true)])).toBe('You looked at 2 again and fixed 1.');
    expect(second({ right: 1, blind_right: 3, allowed: 600, looked_again: 2, fixed: 2, rushed: 2 }, [c(null, true), c(null, true)])).toContain('short of time');
    expect(second({ right: 1, blind_right: 1, allowed: 600, looked_again: 0, fixed: 0, rushed: 0 }, [])).toBe('You looked at none again.');
  });
  test('one key is one answer, even when several could be picked', () => {
    const r = (key: string | string[]) => ({ key, explanation: {}, key_origin: { method: 'computed' as const, detail: '' } });
    expect(verdict(q({ kind: 'many' }), { correct: false, given: ['A'], reveal: r(['C']) })).toBe('Missed. The answer is C.');
    expect(verdict(q({ kind: 'many' }), { correct: false, given: ['A'], reveal: r(['B', 'C']) })).toContain('The answers are');
  });
});

test('a full test shows multiple choice and simulations apart, and weighs them as the makers do', () => {
  const sec = (right: number, questions: number, sims?: { n: number; right: number; of: number; credit: number }) => ({ id: String(questions), section: 'far', name: 'x', minutes: 1, questions, taken_at: 'x', right, sims });
  const t = { id: 't', name: 'x', source: { name: 'x', origin: 'original' }, ours: true, sims_share: .5, sections: [sec(25, 25), sec(25, 25), sec(0, 2, { n: 2, right: 6, of: 12, credit: 1 })] } as never;
  expect(halvesOf(t)).toEqual({ choice: 1, sims: .5, both: .75 });
  expect(halvesOf({ ...(t as object), sections: [sec(3, 4)] } as never)).toBeNull();
});
