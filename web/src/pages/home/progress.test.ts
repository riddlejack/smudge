import { expect, test } from 'vitest';
import { basis } from './Progress';

test('the estimate says what it is made of, and never calls a redo from today old', () => {
  expect(basis({ answered: 38, recent: { days: 45, answered: 38 } })).toBe('38 answers');
  expect(basis({ answered: 40, recent: { days: 45, answered: 38 } })).toBe('38 first tries in the last 45 days');
  expect(basis({ answered: 1204, recent: { days: 45, answered: 1003 } })).toBe('1,003 first tries in the last 45 days');
});
