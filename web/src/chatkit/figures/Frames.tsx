import { useEffect, useMemo, useRef, useState } from 'react';
import { FigureProblem } from './Problem';
import { cleanSvg } from './sanitize';

const NAMES = ['--paper', '--paper-shade', '--ink', '--ink-secondary', '--ink-muted', '--divider', '--hairline', '--fill-quiet', '--accent', '--accent-wash', '--on-accent', '--second', '--missed', '--cat-1', '--cat-2', '--cat-3', '--cat-4', '--cat-5', '--cat-6', '--cat-7', '--cat-8'];
const tokens = (el: Element) => { const c = getComputedStyle(el); return NAMES.map((n) => `${n}:${c.getPropertyValue(n).trim()}`).join(';'); };

/** Changes when the theme does, so frames that cannot inherit it are drawn again. */
export function useTheme(): string {
  const read = () => `${document.documentElement.dataset.theme ?? ''}${matchMedia('(prefers-color-scheme: dark)').matches}`;
  const [t, set] = useState(read);
  useEffect(() => {
    const go = () => set(read());
    const m = matchMedia('(prefers-color-scheme: dark)');
    m.addEventListener('change', go);
    const o = new MutationObserver(go);
    o.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
    return () => { m.removeEventListener('change', go); o.disconnect(); };
  }, []);
  return t;
}

/** Drawn as an image: no scripts, no loading, no reach into the page. */
export function Svg({ source, title }: { source: string; title?: string }) {
  const theme = useTheme();
  const made = useMemo(() => {
    const svg = cleanSvg(source);
    const own = /currentColor|var\(--/i.test(source);
    const box = svg.getAttribute('viewBox')?.split(/[\s,]+/).map(Number), w = parseFloat(svg.getAttribute('width') ?? '') || box?.[2] || 400, h = parseFloat(svg.getAttribute('height') ?? '') || box?.[3] || 300;
    const pct = /%/.test(`${svg.getAttribute('width')}${svg.getAttribute('height')}`);
    const W = pct && box?.[2] ? box[2] : w, H = pct && box?.[3] ? box[3] : h;
    if (!svg.getAttribute('viewBox')) svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('width', String(W)); svg.setAttribute('height', String(H));
    const s = svg.ownerDocument.createElementNS('http://www.w3.org/2000/svg', 'style');
    s.textContent = `svg{${tokens(document.documentElement)};color:var(--ink);font-family:system-ui,sans-serif}`;
    svg.prepend(s);
    return { url: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(svg))}`, W, H, own };
    // theme is read through computed styles
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source, theme]);
  const [bad, setBad] = useState<string | null>(null);
  if (bad === made.url) return <FigureProblem message="The browser cannot read this picture." source={source} />;
  // Fixed colours were chosen for a light page, so they get one.
  return <img className={made.own ? 'ck-svgimg' : 'ck-svgimg ck-plate'} src={made.url} width={made.W} height={made.H} alt={title ?? 'Diagram'} onError={() => setBad(made.url)} />;
}

const MIN = 40, MAX = 900;
const fit = (h: number) => Math.max(MIN, Math.min(MAX, h));
const POLICY = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; frame-src 'none'; form-action 'none'; base-uri 'none'";
const attr = (s: string) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;');

/** The page as the frame gets it: a sandbox in a sandbox. A page's own policy cannot stop it from going to another address,
 *  because that is asked of the page around it. So the outer one is ours, holds nothing else, and allows no address at all. */
export function framed(source: string, look: string, dark: boolean): string {
  // A page as tall as its window would push its own window taller for ever, so growth by the same step twice is the end of it.
  const inner = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${POLICY}"><meta http-equiv="x-dns-prefetch-control" content="off">
<style>:root{${look};color-scheme:${dark ? 'dark' : 'light'}}html{background:var(--paper)}body{margin:0;padding:4px;color:var(--ink);font:15px/1.5 system-ui,sans-serif}html,body{min-height:0!important;height:auto!important}</style>
<script>for(const k of ['RTCPeerConnection','webkitRTCPeerConnection','WebTransport'])try{delete window[k]}catch{} // no policy covers these
addEventListener('DOMContentLoaded',()=>{let d=0,n=0;const s=()=>{const h=Math.ceil(document.body.getBoundingClientRect().height+8),x=h-innerHeight;if(x>0&&x===d){if(++n>1)return}else n=0;d=x;parent.postMessage({ck:'height',h},'*')};new ResizeObserver(s).observe(document.body);s()})</script>${source}`;
  return `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${POLICY}"><style>html,body{margin:0;height:100%;overflow:hidden}iframe{display:block;width:100%;height:100%;border:0}</style>
<iframe sandbox="allow-scripts" referrerpolicy="no-referrer" title="Figure" srcdoc="${attr(inner)}"></iframe>
<script>const f=document.querySelector('iframe');let n=0;f.onload=()=>{if(++n>1)parent.postMessage({ck:'left'},'*')};addEventListener('message',(e)=>{if(e.source===f.contentWindow&&e.data&&e.data.ck==='height')parent.postMessage({ck:'height',h:+e.data.h},'*')})</script>`;
}

/** A small page of the model's own, with scripts but no network and no way out of its frame. */
export function Html({ source, title, height }: { source: string; title?: string; height?: number }) {
  const theme = useTheme();
  const ref = useRef<HTMLIFrameElement>(null);
  const [h, setH] = useState(fit(height ?? 260));
  const [left, setLeft] = useState(false);
  const [mute, setMute] = useState(false);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const doc = useMemo(() => framed(source, tokens(document.documentElement), getComputedStyle(document.documentElement).colorScheme.includes('dark')), [source, theme]);
  useEffect(() => {
    // An app whose own policy forbids inline scripts passes that on to the frame. Buttons that do nothing should say so.
    const quiet = /<script|\son[a-z]+\s*=/i.test(source) ? setTimeout(() => setMute(true), 2500) : undefined;
    const on = (e: MessageEvent) => {
      if (e.source !== ref.current?.contentWindow) return;
      clearTimeout(quiet); setMute(false);
      if (e.data?.ck === 'left') setLeft(true);
      else if (e.data?.ck === 'height' && !height && Number.isFinite(e.data.h)) setH(fit(e.data.h));
    };
    addEventListener('message', on);
    return () => { clearTimeout(quiet); removeEventListener('message', on); };
  }, [height, source]);
  if (left) return <p className="ck-fignote">This page tried to open another address, so it was closed.</p>;
  return <><iframe ref={ref} className="ck-frame" title={title ?? 'Interactive figure'} sandbox="allow-scripts" referrerPolicy="no-referrer" srcDoc={doc} style={{ height: h }} />{mute ? <p className="ck-fignote">Scripts are off in this app, so buttons and sliders here do nothing.</p> : null}</>;
}
