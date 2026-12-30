/* The made-up server must cover the contract, so a page built on it will meet no surprise. */
import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { home } from './home';
import { send } from './index';
import { practice } from './practice';

test('every route in docs/API.md has a made-up answer', () => {
  const docs = [...readFileSync('../docs/API.md', 'utf8').matchAll(/`(GET|POST|PATCH|DELETE) (\/api\/[^`? ]+)/g)].map((m) => `${m[1]} ${m[2]}`);
  const skip = /\/api\/(ext|chat|health|export|connect\/:client|sources\/:id\/files)/;      // chatkit's own, or not called by the client
  expect(docs.length).toBeGreaterThan(50);
  expect(docs.filter((r) => !skip.test(r) && !(r in home) && !(r in practice))).toEqual([]);
});

test('a set hides the key until the answer is in', async () => {
  const s: any = await send('POST', '/api/sets', { intent: 'new', scope: 'quant.algebra', n: 3, request: 'r1' });
  expect(s.cards).toHaveLength(3);
  expect(JSON.stringify(s)).not.toContain('key_step');
  const c: any = await send('POST', '/api/sets/r1/answer', { pos: 0, given: 'B', seconds: 20, request: 'a' });
  expect(c).toMatchObject({ correct: true, left: 2 });
  expect(((await send('POST', '/api/sets', { intent: 'new', scope: 'quant.algebra', n: 3, request: 'r1' })) as any).cards[0].given).toBe('B');
});
