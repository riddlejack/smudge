/* A made-up server for building pages: npm run dev with no API set. Data lives in this tab; ?fresh starts over at first run.
   home.ts and practice.ts each answer their own routes. Handlers get path params, the JSON body and the query. */
import { ApiError } from '../client';
import { home } from './home';
import { practice } from './practice';

export type Handler = (p: Record<string, string>, body: any, query: URLSearchParams) => unknown;
export type Handlers = Record<string, Handler>;

const routes = Object.entries({ ...home, ...practice })
  .map(([k, fn]) => {
    const [method, path] = k.split(' ') as [string, string];
    return { method, path, fn, re: new RegExp(`^${path.replace(/:(\w+)/g, '(?<$1>[^/]+)')}$`) };
  })
  .sort((a, b) => a.path.split(':').length - b.path.split(':').length);

export async function send(method: string, url: string, body?: unknown): Promise<unknown> {
  await new Promise((r) => setTimeout(r, 90));
  const [path = '', query] = url.split('?');
  for (const r of routes) {
    const m = r.method === method && r.re.exec(path);
    if (!m) continue;
    const params = Object.fromEntries(Object.entries(m.groups ?? {}).map(([k, v]) => [k, decodeURIComponent(v)]));
    return structuredClone(r.fn(params, structuredClone(body), new URLSearchParams(query)));
  }
  throw new ApiError(501, `No made-up answer for ${method} ${path}.`, 'Add one in web/src/api/mock.', 'todo');
}
