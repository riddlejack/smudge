import { useState, useSyncExternalStore } from 'react';
import type { ChatApi } from './api';
import { ChatStore, type Chat } from './store';

export function useChat(api: ChatApi, opts: { open?: string | null; storageKey?: string } = {}): Chat {
  const [store] = useState(() => new ChatStore(api, opts.open ?? null, opts.storageKey));
  return useSyncExternalStore(store.subscribe, store.get, store.get);
}
