/* Loaded on the first formula. */
import katex from 'katex';
import '../fonts/katex/katex.css';

const seen = new Map<string, string>();

export function typeset(tex: string, display: boolean): string {
  const key = (display ? 'd' : 'i') + tex;
  let html = seen.get(key);
  if (html === undefined) {
    try { html = katex.renderToString(tex, { displayMode: display, throwOnError: false, errorColor: 'var(--missed)', trust: false, strict: 'ignore', maxSize: 20, maxExpand: 1000 }); } catch { html = `<code>${tex.replace(/[&<>]/g, (c) => `&#${c.charCodeAt(0)};`)}</code>`; } // nested too deep to set
    if (seen.size > 2000) seen.clear();
    seen.set(key, html);
  }
  return html;
}
