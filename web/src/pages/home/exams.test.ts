import { describe, expect, it } from 'vitest';
import type { ExamRow, Question } from '../../api/types';
import { rowRight } from '../../ui/FormAnswer';
import { missing, say } from '../practice/given';
import { choices, fields, find, inFamily, near, smallSet, stock, tiles } from './ExamPicker';
import { anyNew, canWrite, hours, official, until } from './facts';

const e = (id: string, name: string, group: string, more: Partial<ExamRow> = {}): ExamRow => ({ id, name, full_name: name, group, family: null, aliases: [], status: 'outline', questions: 0, year: null, own: false, ...more });
const cpa = (order: number) => ({ id: 'cpa', name: 'CPA Exam', order });
const ALL = [e('cpa-reg', 'CPA REG', 'Accounting and tax', { family: cpa(3) }), e('cpa-aud', 'CPA AUD', 'Accounting and tax', { family: cpa(1) }), e('sie', 'SIE', 'Finance', { aliases: ['securities industry essentials'] }),
  e('series-7', 'Series 7', 'Finance'), e('mcat', 'MCAT', 'Graduate school', { aliases: ['medical school'] }), e('own-x', 'Barista', 'Added by you', { own: true })];

describe('finding an exam', () => {
  it('by name, part, alias and without the space', () => {
    expect(find(ALL, 'cpa').map((x) => x.id)).toEqual(['cpa-aud', 'cpa-reg']);
    expect(find(ALL, 'series7')[0]!.id).toBe('series-7');
    expect(find(ALL, 'securities ind')[0]!.id).toBe('sie');
    expect(find(ALL, 'Medical School')[0]!.id).toBe('mcat');
    expect(find(ALL, 'bar exam')).toEqual([]);
  });
  it('puts one with questions over one with none', () => {
    expect(find(ALL, 'exam').map((x) => x.id)).toEqual(['cpa-aud', 'cpa-reg']);
    expect(find([e('a', 'Bar exam', 'Law'), e('b', 'Exam bar prep', 'Law', { questions: 4, status: 'starter' })], 'bar')[0]!.id).toBe('b');
  });
  it('guesses at a slip, and only when nothing matches', () => {
    expect(near(ALL, 'mcta')[0]!.id).toBe('mcat');
    expect(near(ALL, 'seires 7')[0]!.id).toBe('series-7');
    expect(near(ALL, 'real estate salesperson')).toEqual([]);
    expect(near(ALL, 'xyz')).toEqual([]);
    expect(near(ALL, 'mcat 2027').map((x) => x.id)).toEqual(['mcat']);
    expect(find([e('lsat', 'LSAT', 'Graduate school', { aliases: ['law school'] })], 'aws')).toEqual([]);
  });
  it('folds a family of two or more, and leaves one on its own', () => {
    const c = choices(ALL.filter((x) => x.group === 'Accounting and tax'));
    expect(c).toHaveLength(1);
    expect(c[0]!.kind === 'family' && c[0]!.parts.map((p) => p.id)).toEqual(['cpa-aud', 'cpa-reg']);
    expect(choices(ALL.filter((x) => x.id === 'cpa-aud'))[0]!.kind).toBe('one');
  });
  it('says which part of a family is only a small set, when another part puts it under full practice', () => {
    const f = { id: 'finra', name: 'FINRA and NASAA exams', order: 1 }, sie = e('sie', 'SIE', 'Finance', { family: f, status: 'ready', questions: 283 }), seven = e('series-7', 'Series 7', 'Finance', { family: f, status: 'starter', questions: 57 });
    expect(inFamily([sie, seven], f.name)).toBe('SIE, Series 7');
    expect(inFamily([seven, { ...seven, name: 'Series 63' }], f.name)).toBe('Series 7, Series 63');
    expect(inFamily([{ ...seven, name: 'Bar exam (UBE)' }, { ...seven, name: 'NextGen bar exam' }], 'Bar exam')).toBe('UBE, NextGen');
    expect(inFamily([{ ...seven, name: 'CPA AUD' }], 'CPA Exam')).toBe('AUD');
  });
  it('gives a tile only to exams with questions: theirs, then by what the exam is for', () => {
    const more = [...ALL, e('lsat', 'LSAT', 'Graduate school', { questions: 497, status: 'ready' }), e('cfa-1', 'CFA Level I', 'Finance', { questions: 79, status: 'starter' }), e('nclex', 'NCLEX', 'Medicine', { questions: 30 })];
    expect(tiles(more).map((g) => [g.id, g.list.map((c) => (c.kind === 'one' ? c.e.id : c.id))])).toEqual([['own', ['own-x']], ['graduate', ['lsat']], ['work', ['cfa-1']]]);      // the NCLEX ones are their AI's, not ours
    expect(fields(more)[0]!.group).toBe('Added by you');
    expect(fields(more)[1]!.group).toBe('Graduate school');
    expect(fields(more).flatMap((f) => f.exams)).toHaveLength(more.length);
  });
});

describe('a small set', () => {
  it('is called one, and a full bank is not', () => {
    expect(stock({ questions: 52, status: 'starter', own: false })).toBe('Starting set, 52');
    expect(stock({ questions: 30, status: 'outline', own: false })).toBe('30 by your AI');
    expect(canWrite({ status: 'outline' }) && !canWrite({ status: 'starter' })).toBe(true);
    expect(smallSet({ status: 'starter' }, 52)).toMatch(/small starting set of 52 questions, not a full course/);
    expect(smallSet({ status: 'ready' }, 900)).toBeNull();
    expect(smallSet({ status: 'starter', own: true })).toBeNull();
  });
});

describe('how long', () => {
  it('is said the way people say it', () => {
    expect([until('2026-12-26', '2027-01-14'), until('2026-12-26', '2027-02-20'), until('2026-12-26', '2026-12-27')]).toEqual(['19 days away', '8 weeks away', 'Tomorrow']);
    expect([hours(35), hours(140), hours(180)]).toEqual(['35 min', '2 h 20 min', '3 h']);
  });
});

describe('a form', () => {
  const q = { choices: [], response: { kind: 'form', slots: [{ id: 'a', label: 'Cash', before: '$' }, { id: 'b', label: 'Side', choices: [{ id: 'A', text: 'Debit' }, { id: 'B', text: 'Credit' }] }] } } as unknown as Question;
  it('marks a row as the server does', () => {
    expect(rowRight({ value: '4200', tolerance: 1 }, '4,199.5')).toBe(true);
    expect(rowRight({ value: '4200' }, '4199')).toBe(false);
    expect(rowRight({ value: '4200' }, '')).toBe(false);
    expect(rowRight({ value: '-120000' }, '($120,000)')).toBe(true);
    expect(rowRight({ value: '120000' }, '(120,000)')).toBe(false);
    expect(rowRight('B', 'B')).toBe(true);
  });
  it('says what is left and what was given', () => {
    expect(missing(q, { a: '5' })).toBe('One row to answer.');
    expect(say(q, { a: '5', b: 'B' })).toBe('Cash: $5, Side: Credit');
  });
});

describe('an exam with no questions of ours', () => {
  it('is not promised free tests or a set', () => {
    expect(official({ status: 'outline', own: null }).get).toBe('See official practice');
    expect(official({ status: 'starter', own: null }).all).toBe('Official practice');
    expect(official({ status: 'ready', own: { made_by: null, at: '', from: '' } }).all).toBe('Official practice');
    expect(official({ status: 'ready', own: null }).all).toBe('Free official tests');
    expect([anyNew({}), anyNew({ a: 0 }), anyNew({ a: 0, b: 2 })]).toEqual([false, false, true]);
  });
});
