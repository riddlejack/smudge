import { expect, test } from 'vitest';
import { stretches } from './Today';

test('the plan starts this week, and weeks with one aim are one line', () => {
  const w = (start: string, title: string, now = false) => ({ start, title, now, items: [{ text: 'One timed section', done: false }] });
  expect(stretches([w('2026-12-14', 'Learn'), w('2026-12-21', 'Learn', true), w('2026-12-28', 'Learn'), w('2027-01-04', 'Taper')])).toEqual([
    { from: '2026-12-21', weeks: 2, title: 'Learn', items: ['One timed section'], now: true },
    { from: '2027-01-04', weeks: 1, title: 'Taper', items: [], now: false },
  ]);
});
