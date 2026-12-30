import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';
import brand from '../src/smudge/brand.json' with { type: 'json' };

// API=http://127.0.0.1:8791 npm run dev   uses that server. Without it the page runs on made-up data.
const api = process.env.API;

export default defineConfig({
  plugins: [react(), { name: 'brand', transformIndexHtml: (html) => html.replaceAll('%BRAND%', brand.name) }],
  define: { __MOCK__: JSON.stringify(process.env.MOCK === '1' || (process.env.NODE_ENV !== 'production' && !api && !process.env.VITEST)) },
  build: { outDir: '../src/smudge/web', emptyOutDir: true, target: 'es2022', assetsInlineLimit: 0, chunkSizeWarningLimit: 900 },
  server: {
    fs: { allow: ['..'] },
    proxy: api
      ? { '/api': { target: api, changeOrigin: true, configure: (p) => p.on('proxyReq', (r) => { if (r.getHeader('origin')) r.setHeader('origin', new URL(api).origin); }) } }
      : undefined,
  },
  test: { environment: 'happy-dom' },
});
