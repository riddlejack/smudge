/** A value that survives a reload of this tab. Call save() after changing it. */
import { ApiError } from '../client';

const fresh = new URLSearchParams(location.search).has('fresh');
export function keep<T extends object>(name: string, start: () => T): { v: T; save: () => void } {
  const key = `mock:${name}`;
  const old = fresh ? null : sessionStorage.getItem(key);
  const box = { v: old ? (JSON.parse(old) as T) : start(), save: () => sessionStorage.setItem(key, JSON.stringify(box.v)) };
  return box;
}
export const isFresh = fresh;
export const gone = (what: string): never => { throw new ApiError(404, `${what} is not here any more.`); };
export const day = (offset: number): string => new Date(Date.now() + offset * 864e5).toISOString().slice(0, 10);
export const ago = (days: number): string => new Date(Date.now() - days * 864e5).toISOString();
export const job = (kind: string, result: unknown) => ({ id: `mock-${kind}`, kind, state: 'done', done: 1, total: 1, note: null, result, error: null });
