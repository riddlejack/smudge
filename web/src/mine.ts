/** The student's own changes (src/smudge/mine.py). `?plain` in the address opens the app without them. */
import { api } from './api/client';
import { page } from './here';

export const plain = new URLSearchParams(location.search).has('plain');
/** A change that threw, or could not be read. The bar offers to undo it. */
export const broken = new Set<string>();
export function wear() {
  if (page || plain) return;
  document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: '/mine.css' }));
  const say = (id: string) => { broken.add(id); window.dispatchEvent(new Event('mine-broken')); };
  addEventListener('mine-failed', (e) => say((e as CustomEvent<string>).detail));
  addEventListener('error', (e) => { const id = /\/mine\.js\?of=(\w+)/.exec(e.filename ?? '')?.[1]; if (id) say(id); });
  void api.mine().then((m) => { for (const id of m.live) document.head.append(Object.assign(document.createElement('script'), { src: `/mine.js?of=${id}` })); }, () => {});
}
