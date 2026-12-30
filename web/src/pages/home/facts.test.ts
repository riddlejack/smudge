import { expect, test } from 'vitest';
import type { Everything, Exam, MissRow } from '../../api/types';
import { clear } from '../../ui/charts';
import { bests, cut, findings, flow, goalOf, pace, place, provable, proving, range, read, spots, stationOf, trend, weeksOf } from './facts';

const exam = { id: 'lsat', sections: [{ id: 'lr', short: 'LR', name: 'LR', seconds_per_question: 80 }], types: [{ id: 'lr.flaw', section: 'lr', name: 'Flaw', test_weight: 8 }, { id: 'lr.weaken', section: 'lr', name: 'Weaken', test_weight: 5, subtypes: [{ id: 'cause', name: 'Cause' }] }], causes: [] } as unknown as Exam;
const row = (i: number, day: string, right: 0 | 1, o: { scope?: string; s?: number | null; timed?: 0 | 1; first?: 0 | 1; undated?: 0 | 1 } = {}): Everything['answers'][number] => [`a${i}`, `q${i}`, o.scope ?? 'lr.flaw', day, right, o.s === undefined ? 80 : o.s, o.timed ?? 0, 2, o.first ?? 1, o.undated ?? 0];
const all = (answers: Everything['answers']) => read({ answers, misses: [], new: {}, enough: 10 }, exam);
const many = (n: number, day: string, right: (k: number) => boolean, from = 0, o = {}) => Array.from({ length: n }, (_, k) => row(from + k, day, right(k) ? 1 : 0, o));

test('a sub-topic belongs to its topic, an unknown topic is left out, and pace is against the test', () => {
  const [a, ...rest] = all([row(1, '2026-12-01', 1, { scope: 'lr.weaken.cause', s: 120 }), row(2, '2026-12-01', 1, { scope: 'gone.topic' })]);
  expect([a!.type, a!.pace, rest.length]).toEqual(['lr.weaken', 1.5, 0]);
});
test('better or worse is only said when luck is unlikely, and never from a few answers', () => {
  const before = many(30, '2026-11-10', (k) => k % 2 === 0), now = (right: (k: number) => boolean, n = 30) => all([...before, ...many(n, '2026-12-10', right, 100)]);
  expect(trend(now(() => true), '2026-12-22').way).toBe('up');
  expect(trend(now((k) => k % 5 > 1), '2026-12-22').way).toBe('flat');
  expect(trend(now(() => true, 9), '2026-12-22').way).toBe('thin');
});
test('weeks run Monday to Sunday with the quiet ones kept, and redos count as work but not as a rate', () => {
  const w = weeksOf(all([row(1, '2026-12-06', 1), row(2, '2026-12-21', 0), row(3, '2026-12-21', 1, { first: 0 })]), '2026-12-22');
  expect(w.map((x) => [x.start, x.all.length, x.firsts.length])).toEqual([['2026-11-30', 1, 1], ['2026-12-07', 0, 0], ['2026-12-14', 0, 0], ['2026-12-21', 2, 1]]);
});
test('a topic is low or long, never slow or rushed, and under ten says neither', () => {
  const kind = (n: number, s: number) => spots(all([...many(40, '2026-12-01', () => true, 0, { scope: 'lr.weaken' }), ...many(n, '2026-12-01', (k) => k % 3 === 0, 100, { s })]), exam, 10).find((x) => x.type === 'lr.flaw')?.kind;
  expect([kind(12, 40), kind(12, 100), kind(7, 40), kind(4, 40)]).toEqual(['low', 'low', 'thin', undefined]);
});
test('every timed answer lands in one time group', () => {
  const a = all([40, 39, 80, 81, 120, 121, null].map((s, k) => row(k, '2026-12-01', 1, { s })));
  expect(cut(a, 'time').map((g) => g.share.n)).toEqual([1, 2, 2, 1]);
});
test('the clock is blamed only when the same topics are worse on it', () => {
  const half = (k: number) => k % 2 === 0, yes = () => true, id = (a: Everything['answers']) => findings(all(a), [], exam, '2026-12-22').map((f) => f.id);
  expect(id([...many(24, '2026-12-01', yes), ...many(24, '2026-12-01', half, 100, { timed: 1 })])).toContain('clock');
  expect(id([...many(24, '2026-12-01', yes), ...many(24, '2026-12-01', half, 100, { timed: 1, scope: 'lr.weaken' })])).not.toContain('clock');
  expect(findings(all(many(6, '2026-12-01', half)), [], exam, '2026-12-22')).toEqual([]);
});
test('a miss from another site cannot be redone, so it waits for a new one like it', () => {
  const m = (o: Partial<MissRow>) => ({ id: 'm', state: 'due', here: true, day: '2026-12-01', closed_on: null, ...o }) as MissRow;
  expect([stationOf(m({})), stationOf(m({ here: false })), stationOf(m({ state: 'prove' })), stationOf(m({ state: 'closed', here: false })), stationOf(m({ state: 'clock' }))]).toEqual(['redo', 'prove', 'prove', 'closed', 'clock']);
  const a = all([row(1, '2026-12-01', 0), row(2, '2026-12-02', 1), row(3, '2026-12-09', 0, { first: 0 })]), w = weeksOf(a, '2026-12-10');       // missed again in week two: week one keeps its miss
  expect(flow(a, [m({ state: 'closed', closed_on: '2026-12-08' })], w).map((x) => [x.missed.length, x.closed.length])).toEqual([[1, 0], [1, 1]]);
});
test('an answer with no day of its own says so', () => {
  expect(all([row(1, '2026-12-01', 1), row(2, '2026-12-01', 1, { undated: 1 })]).map((a) => a.undated)).toEqual([false, true]);
});
test('a goal is read however it is typed, and section scores are not a total', () => {
  expect(['700', '700+', '1,500', '700-720', '700 to 720', 'about 170', 'V165 Q165', '99th percentile', 'top 10%', '', null].map(goalOf)).toEqual([700, 700, 1500, 700, 700, 170, null, null, null, null, null]);
});
test('the pace of a new student counts only the days they have been here, and says nothing in week one', () => {
  expect(pace(all(many(40, '2026-12-20', () => true)), '2026-12-22')).toBe(null);
  expect(pace(all(many(40, '2026-12-13', () => true)), '2026-12-22')).toBe(4);
  expect(pace(all([...many(9, '2026-08-01', () => true), ...many(56, '2026-12-20', () => true, 50)]), '2026-12-22')).toBe(2);
  expect(pace([], '2026-12-22')).toBe(null);
});
test('a kind that always takes long is not called slow: time is read against their own usual time for that kind', () => {
  const long = (s: number) => findings(all([...many(60, '2026-12-01', (k) => k < 54), ...many(40, '2026-12-01', (k) => k < 20, 100, { s, scope: 'lr.weaken' })]), [], exam, '2026-12-22').map((x) => x.id);
  expect(long(160)).not.toContain('long');
});
test('an answer far over their own usual time is set beside the rest, with no advice we cannot back', () => {
  const at = (right: number) => findings(all([...many(60, '2026-12-01', (k) => k < 54), ...many(40, '2026-12-01', (k) => k < right, 100, { s: 160 })]), [], exam, '2026-12-22').find((x) => x.id === 'long')!.text;
  expect(at(10)).toContain('your usual time');
  expect(at(10)).not.toMatch(/guess|move on/);
});
test('a miss from today, or one whose new question waits in an open set, is not offered for proof', () => {
  const m = (id: string, day: string, set: string | null = null) => ({ id, state: 'prove', here: true, day, set }) as MissRow;
  const p = proving([m('a', '2026-12-01'), m('b', '2026-12-22'), m('c', '2026-12-01', 's1')], '2026-12-22');
  expect([p.ready, p.today, p.waiting].map((x) => x.map((y) => y.id))).toEqual([['a'], ['b'], ['c']]);
});
test('the button never promises more new questions than there are', () => {
  const m = (scope: string, n: number) => Array.from({ length: n }, () => ({ scope }));
  expect(provable([...m('lr.weaken', 3), ...m('lr.weaken.cause', 4)], { 'lr.weaken': 5, 'lr.weaken.cause': 3 }, exam)).toBe(5);
  expect(provable(m('lr.flaw', 2), {}, exam)).toBe(0);
});
test('a best week is a past one, so this week can beat it', () => {
  expect(bests(all([...many(3, '2026-12-01', () => true), ...many(5, '2026-12-21', () => true, 50)]), '2026-12-22')).toEqual({ week: { start: '2026-11-30', right: 3 }, thisWeek: 5, run: 8 });
});
test('a range holds the share and is wide when there is little', () => {
  const [a, b] = range({ right: 3, n: 3 }), [c, d] = range({ right: 80, n: 100 });
  expect(a < .5 && b === 1 && c > .7 && d < .88).toBe(true);
});
test('labels never touch each other, a dot or the edge, even when topics pile up', () => {
  const dots = Array.from({ length: 14 }, (_, i) => ({ x: 60 + ((i * 53) % 240), y: 40 + ((i * 31) % 90), r: 8, w: 70 + ((i * 17) % 90) })), area = { x: 40, y: 8, w: 300, h: 270 };
  const got = place(dots, area).filter((b) => b !== null), over = (a: typeof got[number], b: typeof a) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  expect(got.length).toBeGreaterThan(3);
  got.forEach((a, i) => { got.slice(i + 1).forEach((b) => expect(over(a, b)).toBe(false)); dots.forEach((d) => expect(over(a, { x: d.x - d.r, y: d.y - d.r, w: 16, h: 16 })).toBe(false)); expect(a.x >= area.x && a.x + a.w <= area.x + area.w).toBe(true); });
});
test('dates under a chart drop out before they touch, and the last one stays', () => {
  expect(clear([0, 30, 60, 90], 50)).toEqual([false, true, false, true]);
});
