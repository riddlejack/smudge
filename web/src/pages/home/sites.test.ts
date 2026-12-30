// @vitest-environment happy-dom
import { expect, test } from 'vitest';
import { ago, readPage } from './PrepSites';
import { typed } from './TotalsSheet';

const table = (body: string) => `<nav><ul><li>Home</li></ul></nav><table><tr><th>#</th><th>Type</th><th>Your answer</th><th>Correct answer</th><th></th></tr>${body}</table>`;
const row = (i: number, ok: boolean) => `<tr><td><a href="https://prep.example/q/${i}?token=secret#x">${i}</a></td><td>Flaw</td><td class="${ok ? 'correct' : 'incorrect'}">A</td><td class="correct">${ok ? 'A' : 'B'}</td><td><svg aria-label="${ok ? 'Correct' : 'Incorrect'}"></svg></td></tr>`;

test('a table with ticks drawn as icons', () => {
  const [t] = readPage(table([1, 2, 3, 4].map((i) => row(i, i % 2 === 0)).join(''))).tables;
  expect(t!.rows.map((r) => r.Result)).toEqual(['Incorrect', 'Correct', 'Incorrect', 'Correct']);
  expect(t!.rows[0]).toMatchObject({ '#': '1', Type: 'Flaw', Link: 'https://prep.example/q/1' });
});
test('the right answer coloured green does not make a miss right', () => {
  const [t] = readPage(table([1, 2, 3].map((i) => `<tr><td>${i}</td><td>Flaw</td><td>A</td><td class="correct">B</td><td></td></tr>`).join(''))).tables;
  expect(t!.columns).not.toContain('Result');
});
test('questions, hidden parts and what is typed in a form stay behind', () => {
  const long = 'Which one of the following, if true, most seriously weakens the argument above about swans?';
  const html = table([1, 2, 3].map((i) => `<tr><td>${i}</td><td>Flaw</td><td>${long}</td><td><input value="my password"></td><td hidden>secret</td></tr>`).join(''));
  const got = readPage(html);
  expect(JSON.stringify(got.tables)).not.toMatch(/swans|password|secret/);
});
test('a list that is not a table', () => {
  const html = `<div>${[1, 2, 3, 4].map((i) => `<div class="card is-wrong"><span>${i}</span><span>Weaken</span><span>1:0${i}</span></div>`).join('')}</div>`;
  const [t] = readPage(html).tables;
  expect(t!.rows).toHaveLength(4);
  expect(t!.rows[0]).toMatchObject({ 'Column 2': 'Weaken', Result: 'Incorrect' });
});
test('a column lined up on the right is not a right answer, and hidden tables stay hidden', () => {
  const rows = [1, 2, 3].map((i) => `<tr><td>${i}</td><td>Flaw</td><td class="right">1:0${i}</td></tr>`).join('');
  expect(readPage(table(rows)).tables[0]!.columns).not.toContain('Result');
  expect(readPage(`<div style="display:none">${table(rows)}</div>`).tables).toEqual([]);
  expect(JSON.stringify(readPage(table(rows.replace('Flaw', '<div contenteditable>typing</div>'))).tables)).not.toContain('typing');
});
test('typed totals', () => {
  expect(typed({ a: { right: '7', n: '10' }, b: { right: '', n: '' }, c: { right: '5', n: '4' }, d: { right: '1', n: '' } })).toEqual({ ready: [{ scope: 'a', right: 7, n: 10 }], bad: ['c', 'd'] });
});
test('how long ago', () => {
  const now = Date.parse('2026-12-22T12:00:00Z');
  expect([ago('2026-12-22T01:00:00Z', now), ago('2026-12-21T10:00:00Z', now), ago('2026-12-06T10:00:00Z', now)]).toEqual(['today', 'yesterday', '16 days ago']);
});
const plain = (rows: string[][]) => `<table>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</table>`;
test('a list with no headings keeps its first row', () => {
  const [t] = readPage(plain([['Flaw', 'Correct', 'Hard'], ['Weaken', 'Incorrect', 'Easy'], ['Paradox', 'Incorrect', 'Medium']])).tables;
  expect(t!.columns).toEqual(['Column 1', 'Column 2', 'Column 3']);
  expect(t!.rows).toHaveLength(3);
  expect(readPage(plain([['Topic', 'Correct', 'Difficulty'], ['Flaw', 'Correct', 'Easy'], ['Weaken', 'Incorrect', 'Hard']])).tables[0]!.columns).toEqual(['Topic', 'Correct', 'Difficulty']);
});
test('a tick drawn under "Wrong" is not a point', () => {
  const page = (i: number) => `<tr><td>${i}</td><td>Flaw</td><td>${i % 2 ? '<i class="correct"></i>' : ''}</td></tr>`;
  const [t] = readPage(`<table><tr><th>#</th><th>Topic</th><th>Got it wrong?</th></tr>${[1, 2, 3].map(page).join('')}</table>`).tables;
  expect(t!.columns).not.toContain('Result');
});
