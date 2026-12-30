import { useEffect, useRef, useState } from 'react';

const still = () => typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
const hidden = () => typeof document !== 'undefined' && document.hidden;

/** Text arrives in lumps. This lets it out at a steady pace that never falls more than about a third of a second behind, also after the last lump. Text that was already long when it was opened shows at once. */
export function useSmooth(text: string, live: boolean): string {
  const [shown, setShown] = useState(() => (live && text.length <= 240 ? 0 : text.length));
  const target = useRef(text.length), rate = useRef(260), at = useRef(shown), typed = useRef(live);
  target.current = text.length;
  rate.current = live ? 260 : 120;
  if (live) typed.current = true;
  const plain = !typed.current || still() || hidden();
  const frame = useRef(0);

  useEffect(() => {
    if (plain) { cancelAnimationFrame(frame.current); frame.current = 0; at.current = target.current; setShown(target.current); return; }
    // One loop at a time. It ends when it has caught up, so every new piece of text has to look whether it still runs: a piece that lands in the frame the loop ends in would otherwise never be shown.
    if (frame.current || at.current >= text.length) return;
    let last = performance.now();
    const step = (now: number) => {
      const dt = Math.max(0, Math.min(now - last, 100));
      last = now;
      at.current = Math.min(target.current, at.current + Math.max(dt * 0.06, ((target.current - at.current) * dt) / rate.current));
      setShown(Math.floor(at.current));
      frame.current = at.current < target.current ? requestAnimationFrame(step) : 0;
    };
    frame.current = requestAnimationFrame(step);
  }, [plain, text.length]);
  useEffect(() => () => { cancelAnimationFrame(frame.current); frame.current = 0; }, []);

  if (plain) return text;
  let end = Math.min(shown, text.length);
  const code = text.charCodeAt(end - 1);
  if (code >= 0xd800 && code <= 0xdbff) end--; // never half a character
  return text.slice(0, end);
}
