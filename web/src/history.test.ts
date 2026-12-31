// @vitest-environment node
import { readFileSync } from 'node:fs';
import { runInThisContext } from 'node:vm';
import { describe, expect, it } from 'vitest';

/* The two readers of a whole history, on pretend sites with made-up answers in the shape the real ones had in December 2026. */
type Row = Record<string, string>;
type Got = { stopped: string; tables: [{ columns: string[]; rows: Row[] }] };
type Io = { fetch: (u: string) => Promise<{ ok: boolean; status: number; json?: () => Promise<unknown> }>; sleep: () => Promise<void> };
const read = (file: string, name: string) => {
  runInThisContext(readFileSync(new URL(`../../connectors/browser/${file}`, import.meta.url), 'utf8'));
  return (globalThis as unknown as Record<string, (io: Io) => Promise<Got>>)[name]!;
};
const site = (at: (path: string, u: URL) => unknown, no: Record<string, number> = {}) => {
  const asked: string[] = [];
  const io: Io = { sleep: async () => {}, fetch: async (u) => {
    const url = new URL(u, 'https://site.test');
    asked.push(url.pathname);
    const said = at(url.pathname, url), bad = no[url.pathname] ?? (said === undefined ? 404 : 0);
    return bad ? { ok: false, status: bad } : { ok: true, status: 200, json: async () => said };
  } };
  return { io, asked };
};

describe('LSAT Demon', () => {
  const run = read('demon.js', 'readDemon');
  const q = (no: number, answer: number, x = {}) => ({ id: no, no, answer, type: 'Flaw', subType: '', testId: 7, sectionId: 3, question: 'SECRET stem by the author', option1: 'SECRET', ...x });
  const pages = (path: string, u: URL): unknown => {
    if (path === '/api/v2/drill/list') return u.searchParams.get('cursor') ? { drills: [{ id: 12 }], count: 2 } : { drills: [{ id: 11 }], nextCursor: 'c2', count: 2 };
    if (path === '/api/practice-test/list') return u.searchParams.get('timedsection') === 'false' ? { practiceTests: [], count: 0 }
      : { practiceTests: [{ id: u.searchParams.get('page') === '1' ? 22 : 21, test: { id: 7, name: '101', testDate: 'x' } }], count: 2 };      // no "next page" is ever said: only the count
    if (path === '/api/drill/11') return { drill: { type: 'LR', submittedTime: '2026-09-01T10:00:00Z', drillQuestions: [{ id: 1, givenAnswer: 2, timeSpent: 80, question: q(4, 2) }, { id: 2, givenAnswer: null, question: q(5, 1) }] } };
    if (path === '/api/drill/12') return { drill: { type: 'RC', startTime: '2026-09-02T10:00:00Z', drillQuestions: [{ id: 3, givenAnswer: 5, timeSpent: 60, question: q(9, 1, { type: 'Agree' }) }] } };
    if (path.startsWith('/api/practice-test/2')) return { practiceTest: { submittedTime: '2026-09-03T10:00:00Z', practiceSections: [{ section: { id: 3, type: 'LR', no: 2, mergedSectionNo: 1 },
      practiceQuestions: [{ id: path.endsWith('21') ? 1 : 9, givenAnswer: 3, timeSpent: 70, question: q(1, 3, { type: 'Parallel', subType: 'Flaw' }) }] }] } };
    return undefined;
  };
  it('reads every session, says topics the way the app does, and leaves the questions behind', async () => {
    const got = await run(site(pages).io), rows = got.tables[0].rows;
    expect(got.stopped).toBe('');
    expect(rows).toHaveLength(4);                                    // a drill's answer and a test's share an id, and both count
    expect(rows.map((r) => r['Question type'])).toEqual(['Parallel Flaw', 'Parallel Flaw', 'Flaw', "Author's Viewpoint"]);
    expect(rows[2]).toMatchObject({ Date: '2026-09-01', Test: 'PrepTest 101, Section 2', Section: 'Logical Reasoning', Question: '4', 'Your answer': 'B', 'Correct answer': 'B', Result: 'Correct', Timed: 'No' });
    expect(JSON.stringify(got)).not.toContain('SECRET');
  });
  it('stops at once when the site says no, and keeps what it has', async () => {
    const s = site(pages, { '/api/drill/11': 401 }), got = await run(s.io);
    expect(got.stopped).toMatch(/sign in again/);
    expect(got.tables[0].rows).toHaveLength(2);
    expect(s.asked.at(-1)).toBe('/api/drill/11');
  });
});

describe('GregMat', () => {
  const run = read('gregmat.js', 'readGregmat');
  const quiz = (title: string, questions: object[], tries: object[]) => ({ title, timing_mode: 'Untimed', super_category: 'Quant', questions, attempts: [{ created_at: '2026-10-01T12:00:00-07:00', attempts: tries }] });
  const pages = (path: string): unknown => {
    if (path === '/ps/quizsupergroup/prepswift-quizzes/') return { quiz_groups: [{ title: 'PrepSwift: Geometry Foundation Exercises', quizzes: [{ slug: 'circles', attempts: [{}] }, { slug: 'never-tried', attempts: [] }] }] };
    if (path.startsWith('/ps/quizsupergroup/')) return { quiz_groups: [] };
    if (path === '/ps/quiz/circles/') return quiz('PrepSwift: Circles', [{ slug: 'c1', order_in_quiz: '0.0', super_category: 'Quant', first_tlc: null, answer: 'A', body: 'SECRET' }, { slug: 'c2', order_in_quiz: '1.0', super_category: 'Vocab', answer: 'x' }],
      [{ question: 'c1', given_answer: 'B', correct: false, seconds: 58 }, { question: 'c2', given_answer: 'x', correct: true, seconds: 3 }]);
    return undefined;
  };
  it('opens only what was tried, and takes the topic from the group when the question has none', async () => {
    const s = site(pages), got = await run(s.io);
    expect(got.tables[0].rows).toEqual([{ Date: '2026-10-01', Test: 'PrepSwift: Circles', Section: 'Quant', Question: '1', 'Question type': 'Geometry', 'Your answer': 'B', 'Correct answer': 'A', Result: 'Incorrect', 'Time (seconds)': '58', Timed: 'No' }]);
    expect(got.stopped).toMatch(/^1 answer was left out/);
    expect(s.asked).not.toContain('/ps/quiz/never-tried/');
    expect(JSON.stringify(got)).not.toContain('SECRET');
  });
});
