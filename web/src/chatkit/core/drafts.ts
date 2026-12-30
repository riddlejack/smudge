import type { Attachment } from '../types';

/** What was written and not sent, kept in this browser so a reload does not lose it. One list per name; the last one changed is at its end. */
export interface Kept { text: string; files: Attachment[] }

const MOST = 40;

function all(name: string): Record<string, unknown> {
  try { const v = JSON.parse(localStorage.getItem(name) ?? '{}') as unknown; return v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : {}; } catch { return {}; }
}

export function kept(name: string | undefined, id: string): Kept | undefined {
  const k = name ? (all(name)[id] as Partial<Kept> | null | undefined) : undefined;
  if (!k || typeof k !== 'object') return undefined;
  return { text: typeof k.text === 'string' ? k.text : '', files: Array.isArray(k.files) ? k.files.filter((f) => typeof f?.id === 'string' && typeof f.name === 'string') : [] };
}

export function keep(name: string | undefined, id: string, k: Kept | null): void {
  if (!name) return;
  const { [id]: was, ...rest } = all(name);
  if (!k && was === undefined) return;
  // A preview held in the text itself would fill the browser's store.
  const next = Object.entries(k ? { ...rest, [id]: { text: k.text, files: k.files.map(({ url, ...f }) => (url && !/^(data|blob):/.test(url) ? { ...f, url } : f)) } } : rest).slice(-MOST);
  try { if (next.length) localStorage.setItem(name, JSON.stringify(Object.fromEntries(next))); else localStorage.removeItem(name); } catch { /* private window, or full */ }
}
