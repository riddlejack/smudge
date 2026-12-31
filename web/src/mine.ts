/** The student's own changes (src/smudge/mine.py). `?plain` in the address opens the app without them. */
import { page } from './here';

export const plain = new URLSearchParams(location.search).has('plain');
export function wear() {
  if (page || plain) return;
  const css = Object.assign(document.createElement('link'), { rel: 'stylesheet', href: '/mine.css' });
  const js = Object.assign(document.createElement('script'), { src: '/mine.js', defer: true });
  document.head.append(css, js);
}
