// @vitest-environment happy-dom
/* Nothing is saved while there is something to ask, and the answer goes to the server as they gave it. */
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../../api/client';
import type { ImportAsk, ImportDraft, Mapping } from '../../api/types';
import { ImportSheet } from './ImportSheet';

vi.mock('../../shell/app-state', () => ({ useApp: () => ({ state: { today: '2026-12-22', exam: { id: 'lsat', sections: [], types: [] } } }) }));
vi.mock('./scopes', () => ({ ScopeOptions: () => null }));
vi.mock('./TotalsSheet', () => ({ Said: () => null }));

const draft = (more: Partial<ImportDraft> = {}): ImportDraft => ({
  id: 'i1', name: 'log.csv', state: 'draft', created_at: '2026-12-22T10:00:00Z', rows: 4, columns: ['Date', 'Topic', 'Got it wrong?', 'Guessed'], sample: [], ready: 0, waiting: 4, missed: 3, already: 0, unclear: [], added: 0,
  mapping: { columns: { at: 'Date', type: 'Topic', correct: 'Got it wrong?' }, values: { type: {}, correct: { Yes: 'false' } } }, ...more,
});
const wrong: ImportAsk = { kind: 'result', column: 'Got it wrong?', missed: 3, right: 1, empty: 0, reads: { missed: ['Yes'], right: ['No'] } };
let root: Root, sent: Mapping[];
beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  document.body.innerHTML = '<div id="root"></div>';
  root = createRoot(document.getElementById('root')!);
  sent = [];
});
afterEach(() => { act(() => root.unmount()); vi.restoreAllMocks(); });
const show = (first: ImportDraft, next = first) => {
  vi.spyOn(api, 'checkImport').mockImplementation(async (_, m) => { sent.push(m); return { ...next, mapping: m }; });
  act(() => root.render(<ImportSheet first={first} onClose={() => {}} />));
};
const words = () => document.body.textContent ?? '';
const button = (name: string) => [...document.querySelectorAll('button')].find((b) => b.textContent === name);
const press = async (name: string) => { await act(async () => { button(name)!.click(); }); };

test('asks with the real numbers, and the way round goes with it', async () => {
  show(draft({ asks: [wrong] }), draft({ ready: 4, waiting: 0, missed: 1, asks: [], result: { column: 'Got it wrong?', missed: 1, right: 3, asked: true, flip: true } }));
  expect(words()).toContain('3 missed, 1 right. Is that correct?');
  expect(words()).toContain('Under “Got it wrong?”, “Yes” is a miss, “No” is right.');
  expect(button('Answer the question first')!.disabled).toBe(true);
  await press('No, the other way round');
  expect(sent.at(-1)!.result).toEqual({ column: 'Got it wrong?', flip: true });
  expect(button('Add 4 answers')!.disabled).toBe(false);
  await press('Turn it round');
  expect(sent.at(-1)!.result).toEqual({ column: 'Got it wrong?', flip: false });
});
test('a column that can be read two ways shows both on their own rows, and nothing is added until one is picked', async () => {
  const ask = { kind: 'key' as const, column: 'Correct', given: 'Your answer', rows: [{ given: 'FALSE', correct: 'FALSE', key: true, mark: false }], key: { right: 3, missed: 2 }, mark: { right: 2, missed: 3 } };
  show(draft({ asks: [ask], ready: 0, waiting: 5 }), draft({ ready: 5, waiting: 0, asks: [] }));
  expect(words()).toContain('What does “Correct” tell you?');
  expect(words()).toContain('2 missed, 3 rightYou put FALSE, it says FALSE: right');
  expect(words()).toContain('3 missed, 2 rightYou put FALSE, it says FALSE: a miss');
  expect(button('Answer the question first')!.disabled).toBe(true);
  await press('Whether I was right');
  expect([sent.at(-1)!.correct_is, sent.at(-1)!.columns.correct, sent.at(-1)!.columns.key]).toEqual([{ column: 'Correct', as: 'mark' }, 'Correct', undefined]);
  expect(button('Add 5 answers')!.disabled).toBe(false);
});
test('another column forgets what was said about the first', async () => {
  show(draft({ ready: 4, mapping: { ...draft().mapping, result: { column: 'Got it wrong?', flip: true } } }));
  const pick = [...document.querySelectorAll('select')].find((s) => s.value === 'Got it wrong?')!;
  await act(async () => { pick.value = 'Guessed'; pick.dispatchEvent(new Event('change', { bubbles: true })); });
  expect(sent.at(-1)).toMatchObject({ columns: { correct: 'Guessed' }, values: { correct: {} } });
  expect(sent.at(-1)!.result).toBeUndefined();
});
test('dates and a list seen before', async () => {
  show(draft({ asks: [{ kind: 'dates', example: '01/12/2026', month: '2026-01-12', day: '2026-12-01' }, { kind: 'repeat', rows: 10, of: 12, at: '2026-12-01T10:00:00Z' }] }));
  await press('The same, leave them out');
  expect(sent.at(-1)!.again).toBe(false);
  const [jan, dec] = [...document.querySelectorAll('[aria-label="Which day"] button')] as HTMLButtonElement[];
  await act(async () => { dec!.click(); });
  expect(sent.at(-1)).toMatchObject({ day_first: true, dates_sure: true });
  await act(async () => { jan!.click(); });
  expect(sent.at(-1)).toMatchObject({ day_first: false, dates_sure: true });
});
test('says what was left out and why, and a picture shows what will be saved', () => {
  show(draft({ ready: 1, read_by: 'Claude', columns: ['Your answer', 'Right answer'], table: [{ 'Your answer': '-5', 'Right answer': '5' }, { 'Your answer': 'x', 'Right answer': 'y' }], reads: ['false', ''], left_out: [{ why: 'The two answers could not be compared.', rows: 1 }, { why: 'On the hidden tab “Old”.', rows: 4 }] }));
  expect(words()).toContain('5 rows left out');
  expect(words()).toContain('The two answers could not be compared.');
  expect([...document.querySelectorAll<HTMLSelectElement>('.check select')].map((s) => s.value)).toEqual(['false', '']);
});
test('a replace says nothing was lost', () => {
  show(draft({ state: 'saved', added: 6, replaced: { changed: 4, added: 0, kept: 2 } }));
  expect(words()).toContain('4 answers brought up to date');
  expect(words()).toContain('2 answers this reading could not place stayed as they were.');
  expect(button('Undo')).toBeUndefined();
});
test('the same file read another way updates the first import, and is never added beside it unless they did it again', async () => {
  const before = { id: 'i0', added: 6, at: '2026-12-20T10:00:00Z' };
  show(draft({ before, ready: 3, waiting: 0, already: 3 }));
  expect(button('Update the first import')!.className).toContain('primary');
  expect(words()).not.toContain('Add 3 new answers');
  act(() => root.unmount()); root = createRoot(document.getElementById('root')!);
  show(draft({ before, ready: 3, waiting: 0, mapping: { ...draft().mapping, again: true } }));
  expect(button('Add 3 new answers')!.disabled).toBe(false);
});
