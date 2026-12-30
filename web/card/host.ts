/* The app that shows this card (Claude, ChatGPT) talks to it with JSON-RPC over postMessage: the MCP Apps protocol, 2026-01-26. */
export interface Result { content?: { type: string; text?: string }[]; structuredContent?: any; isError?: boolean }
export interface Context { theme?: 'light' | 'dark'; styles?: { variables?: Record<string, string> }; displayMode?: string }

let n = 0;
const waiting = new Map<number, { ok: (v: any) => void; no: (e: Error) => void }>();
const post = (m: object) => window.parent.postMessage({ jsonrpc: '2.0', ...m }, '*');
const ask = <T,>(method: string, params: object): Promise<T> => new Promise((ok, no) => { waiting.set(++n, { ok, no }); post({ id: n, method, params }); });
const tell = (method: string, params: object = {}) => post({ method, params });

export async function connect(on: { result(r: Result): void; context(c: Context): void }): Promise<void> {
  window.addEventListener('message', (e: MessageEvent) => {
    const m = e.data;
    if (e.source !== window.parent || m?.jsonrpc !== '2.0') return;
    if (m.method === undefined) {
      const w = waiting.get(m.id);
      waiting.delete(m.id);
      if (m.error) w?.no(new Error(m.error.message ?? 'That did not work.')); else w?.ok(m.result);
    } else if (m.id !== undefined) post({ id: m.id, result: {} });                 // ping, or the frame is about to close
    else if (m.method === 'ui/notifications/tool-result') on.result(m.params);
    else if (m.method === 'ui/notifications/host-context-changed') on.context(m.params);
  });
  const r = await ask<{ hostContext?: Context }>('ui/initialize', { protocolVersion: '2026-01-26', appInfo: { name: 'card', version: '1' }, appCapabilities: { availableDisplayModes: ['inline', 'fullscreen'] } });
  on.context(r.hostContext ?? {});
  tell('ui/notifications/initialized');
  let last = 0;
  new ResizeObserver(() => {
    const height = Math.ceil(document.documentElement.getBoundingClientRect().height);
    if (height !== last) tell('ui/notifications/size-changed', { width: window.innerWidth, height: last = height });
  }).observe(document.documentElement);
}

export async function call(name: string, args: object): Promise<any> {
  const r = await ask<Result>('tools/call', { name, arguments: args });
  if (r.isError) throw new Error(r.content?.[0]?.text ?? 'That did not work.');
  return r.structuredContent;
}

/** Tells the model what happened, quietly. An app that cannot do it still has the answer saved. */
export const inform = (text: string) => ask('ui/update-model-context', { content: [{ type: 'text', text }] }).catch(() => {});
/** Says something as the student. The app may ask them first. */
export const say = (text: string) => ask('ui/message', { role: 'user', content: [{ type: 'text', text }] });
