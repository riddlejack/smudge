// @vitest-environment happy-dom
/* First run, walked: nothing starts by itself, an outline says so before anyone settles on it, and a name we do not have leads somewhere. */
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../../api/client';
import type { ExamRow, State } from '../../api/types';
import { AppState } from '../../shell/app-state';
import { FirstRun } from './FirstRun';

const e = (id: string, name: string, more: Partial<ExamRow> = {}): ExamRow => ({ id, name, full_name: name, group: 'Law', family: null, aliases: [], status: 'outline', questions: 0, year: null, own: false, ...more });
const cpa = { id: 'cpa', name: 'CPA Exam' };
const state = { profile: null, exam: null, today: '2026-12-26', sample: false, exams: [e('lsat', 'LSAT', { status: 'ready', questions: 497 }), e('nclex-rn', 'NCLEX-RN', { group: 'Medicine and health', aliases: ['nursing'] }),
  e('cpa-far', 'CPA FAR', { family: cpa, status: 'starter', questions: 38, group: 'Accounting' }), e('cpa-aud', 'CPA AUD', { family: cpa, status: 'starter', questions: 35, group: 'Accounting' }), e('cpa-bar', 'CPA BAR', { family: cpa, group: 'Accounting' })] } as unknown as State;
let root: Root, sent: unknown[];
beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  document.body.innerHTML = '<div id="root"></div>';
  root = createRoot(document.getElementById('root')!);
  sent = [];
  vi.spyOn(api, 'onboard').mockImplementation(async (b) => { sent.push(b); return state; });
  vi.spyOn(api, 'startSet').mockImplementation(async () => { throw new Error('a set was started'); });
  vi.spyOn(api, 'exam').mockResolvedValue({ links: [{ name: 'Test plan', what: '', url: 'https://example.org', free: true }] } as never);
  act(() => root.render(<AppState state={state} setState={() => {}}><FirstRun /></AppState>));
});
afterEach(() => { act(() => root.unmount()); vi.restoreAllMocks(); });
const words = () => document.body.textContent ?? '';
const press = async (name: string) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent!.startsWith(name)); expect(b, name).toBeTruthy(); await act(async () => { b!.click(); }); };
const type = async (text: string) => { const i = document.querySelector<HTMLInputElement>('input[type=search]')!; await act(async () => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(i, text); i.dispatchEvent(new Event('input', { bubbles: true })); }); };

test('a beginner with no date lands on what the test is, and no set is started', async () => {
  expect(words()).not.toContain('NCLEX-RN');      // no questions, so no tile
  await press('LSAT'); await press('No date yet');
  await press('Just starting');
  expect(sent).toMatchObject([{ exam: 'lsat', stage: 'starting', test_date: null }]);
  expect(location.pathname).toBe('/about');
  expect(api.startSet).not.toHaveBeenCalled();
});

test('the CPA is one choice, then its parts, and the ones without questions say so', async () => {
  await press('CPA Exam');
  expect(document.querySelector('.ex-none')!.textContent).toContain('CPA BAR');
  expect(document.querySelector('.ex-none')!.textContent).not.toContain('CPA FAR');
  await press('CPA FAR');
  expect(words()).toContain('small starting set of 38 questions');
});

test('an outline is found by what people call it, and says it has no questions first', async () => {
  await type('nursing');
  await press('NCLEX-RN');
  expect(words()).toContain('no questions here yet');
  expect(document.querySelector('a[href="https://example.org"]')).toBeTruthy();
  expect(sent).toEqual([]);
});

test('a name we do not have can be added', async () => {
  await type('Notary public');
  expect(words()).toContain('We do not have "Notary public" yet.');
  await press('Add "Notary public"');
  expect(document.querySelector<HTMLInputElement>('form input')!.value).toBe('Notary public');
});
