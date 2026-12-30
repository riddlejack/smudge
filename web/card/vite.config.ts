/* The question and figure card that Claude and ChatGPT draw in a chat (MCP Apps). One HTML file with everything inside, because the frame
   it runs in has no network. Built into src/smudge/connect/card.html, which is committed. From web/: npx vite build -c card/vite.config.ts */
import { existsSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const kit = process.env.CHATKIT ?? resolve(import.meta.dirname, '../src/chatkit');
if (!existsSync(kit)) throw new Error('web/src/chatkit is missing. Get it back with git, or set CHATKIT to another copy.');
const out = process.env.CARD_OUT ?? resolve(import.meta.dirname, '../../src/smudge/connect/card.html');
const tmp = resolve(import.meta.dirname, '../node_modules/.card');

export default defineConfig({
  root: import.meta.dirname,
  plugins: [react(), {
    name: 'one-file',
    enforce: 'pre',
    // Some apps drop anything over 1 MB, so: the app's own font, no code colours, no flowchart engine (connect says so and offers steps
    // instead), and only the formula fonts that test questions use.
    transform(code, id) {
      if (id.endsWith('/tokens.css')) return code.replace(/@font-face \{[^}]*\}/, '');
      if (id.endsWith('/katex.css')) return code.replace(/@font-face\s*\{[^}]*\}/g, (f) => /KaTeX_(Main-(Regular|Bold)|Math-Italic|AMS-Regular|Size[1-4]-Regular)\./.test(f) ? f : '');
      return undefined;
    },
    load(id) { return id.endsWith('/markdown/highlight.ts') ? 'export const colour = () => null;' : id === '\0none' ? 'export default null;' : undefined; },
    resolveId(id) { return id.startsWith('pele') ? '\0none' : undefined; },
    closeBundle() {
      const js = readdirSync(tmp).find((f) => f.endsWith('.js'))!, css = readdirSync(tmp).find((f) => f.endsWith('.css'))!;
      const read = (f: string) => readFileSync(resolve(tmp, f), 'utf8');
      const html = readFileSync(resolve(import.meta.dirname, 'index.html'), 'utf8')
        .replace('<!--css-->', () => `<style>${read(css).replaceAll('</style', '<\\/style')}</style>`)
        .replace('<!--js-->', () => `<script>${read(js).replaceAll('</script', '<\\/script')}</script>`);
      writeFileSync(`${out}.part`, html);
      renameSync(`${out}.part`, out);
      rmSync(tmp, { recursive: true });
      console.log(`${out}: ${Math.round(html.length / 1024)} kB`);
    },
  }],
  resolve: { alias: { '@kit': kit }, dedupe: ['react', 'react-dom', 'katex', 'marked', 'highlight.js', 'pele'] },
  define: { 'process.env.NODE_ENV': '"production"' },
  build: {
    outDir: tmp, emptyOutDir: true, target: 'es2022', assetsInlineLimit: 1e9, cssCodeSplit: false, chunkSizeWarningLimit: 9000,
    lib: { entry: resolve(import.meta.dirname, 'card.tsx'), formats: ['iife'], name: 'Card', fileName: () => 'card.js' },
  },
});
