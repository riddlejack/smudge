import { expect, test } from 'vitest';
import { clock, count, longDay, shortDay, tenth } from './format';

test('a day stays on its day in any time zone', () => {
  expect(shortDay('2026-12-22')).toBe('Dec 22');
  expect(longDay('2027-02-06')).toBe('Saturday, February 6');
});
test('numbers read as people say them', () => {
  expect(clock(104)).toBe('1:44');
  expect(clock(60)).toBe('1:00');
  expect(count(1, 'day')).toBe('1 day');
  expect(count(1200, 'answer')).toBe('1,200 answers');
  expect(tenth(2.44)).toBe('2.4');
  expect(tenth(14.4)).toBe('14');
});
