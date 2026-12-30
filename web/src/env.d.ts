declare const __MOCK__: boolean;

/** connectors/browser/reader.js, shared with the browser extension. */
declare var readResults: (root: Element) => { tables: { columns: string[]; rows: Record<string, string>[] }[]; left: number };
declare module '*/connectors/browser/reader.js';
