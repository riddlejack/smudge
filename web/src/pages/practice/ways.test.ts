import { split } from './parts';
import { describe, expect, it, test } from 'vitest';
import type { Topic } from '../../api/types';
import { about, firstWay, pageOf } from './parts';

test('every scope has its own address', () => {
  expect([pageOf('lr'), pageOf('lr.weaken'), pageOf('lr.weaken.other_cause')]).toEqual(['/practice/lr', '/practice/lr.weaken', '/practice/lr.weaken/other_cause']);
});
test('points a beginner at the lesson, a shaky topic at a quick round, a strong one at the clock', () => {
  const t = (right: number, answered: number, done_at: string | null = null): Topic => ({ scope: 'lr.weaken', name: 'Weaken', section: 'lr', new: 9, variant: 0, redo: 0, again: 0, right, answered, make: null, children: [], ways: [{ way: 'lesson', done_at }, { way: 'spot' }, { way: 'timed' }] });
  expect([firstWay(t(0, 0)), firstWay(t(3, 10, '2026-12-01')), firstWay(t(9, 10))]).toEqual(['lesson', 'spot', 'timed']);
});
test('a way that opens another place says which', () => {
  const of = (scope: string, name: string) => ({ way: 'lesson' as const, scope, of: name, done_at: null });
  expect(about(of('m.tea.black', 'Black tea'), 'm.tea')).toBe('Next: Black tea');
  expect(about({ ...of('m.tea.black', 'Black tea'), done_at: '2026-12-01T12:00:00Z' }, 'm.tea')).toBe('All done. Black tea was longest ago');
  expect(about(of('m.tea', 'Tea'), 'm.tea.white')).toBe('The method for Tea. Watch one, share two, then alone');
  expect(about({ way: 'lesson', scope: 'm.tea', done_at: null }, 'm.tea')).toBe('Watch one, share two, then alone');
});

describe('a long list under headings', () => {
  it('keeps every topic once, and puts the unnamed ones last', () => {
    const t = (scope: string) => ({ scope }) as Topic;
    expect(split([t('a'), t('b'), t('c')], [{ name: 'One', scopes: ['c', 'a'] }]).map(([n, l]) => [n, l.map((x) => x.scope)])).toEqual([['One', ['a', 'c']], ['Other', ['b']]]);
    expect(split([t('a')])).toEqual([['', [t('a')]]]);
  });
});
