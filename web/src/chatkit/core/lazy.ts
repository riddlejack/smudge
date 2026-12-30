import { useEffect, useSyncExternalStore } from 'react';

/** A module loaded once and then used synchronously, so text already on screen never flickers. */
export interface Lazy<T> { get(): T | null; load(): Promise<T>; subscribe(f: () => void): () => void; failed(): boolean }

export function lazyModule<T>(load: () => Promise<T>): Lazy<T> {
  let value: T | null = null, wait: Promise<T> | null = null, failed = false;
  const listeners = new Set<() => void>();
  const tell = () => listeners.forEach((f) => f());
  return {
    get: () => value,
    failed: () => failed,
    load() {
      if (!wait) {
        failed = false;
        wait = load();
        wait.then((v) => { value = v; tell(); }, () => { wait = null; failed = true; tell(); });
      }
      return wait;
    },
    subscribe(f) { listeners.add(f); return () => { listeners.delete(f); }; },
  };
}

export function useLazy<T>(m: Lazy<T>, want = true): T | null {
  const value = useSyncExternalStore(m.subscribe, m.get, m.get);
  useEffect(() => { if (want && !value) m.load().catch(() => {}); }, [m, want, value]);
  return value;
}

export function useFailed<T>(m: Lazy<T>): boolean {
  return useSyncExternalStore(m.subscribe, m.failed, m.failed);
}
