import { expect, test } from 'vitest';
import { withMarks } from './Rich';

test('blanks and marked words become links the kit can draw, and TeX is left alone', () => {
  expect(withMarks('She was {{i}} but {{ii}}.', ['i', 'ii'])).toBe('She was [i](#slot-i) but [ii](#slot-ii).');
  expect(withMarks('$\\frac{{a}}{b}$ and {{x}}', ['i'])).toBe('$\\frac{{a}}{b}$ and {{x}}');
  expect(withMarks('He was [quite sure]{#m1} of it.', [])).toBe('He was [quite sure](#mark-m1) of it.');
});
