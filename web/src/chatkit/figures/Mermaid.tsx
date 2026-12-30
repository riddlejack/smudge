import { useEffect, useRef, useState } from 'react';
import { lazyModule, useFailed, useLazy } from '../core/lazy';
import { cleanSvg } from './sanitize';
import { FigureProblem } from './Problem';

/** The first line says where. The rest is for whoever wrote the parser. */
const first = (e: unknown) => `${(e instanceof Error ? e.message : 'It could not be read').split('\n')[0]!.replace(/[:.\s]+$/, '')}.`;

const pele = lazyModule(() => import('pele/lazy'));

export function Mermaid({ source, large }: { source: string; large?: boolean }) {
  const p = useLazy(pele);
  const failed = useFailed(pele);
  const ref = useRef<HTMLDivElement>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [drawn, setDrawn] = useState(false);
  const text = source.trim();

  useEffect(() => {
    if (!p || !ref.current) return;
    let gone = false;
    let mounted: { destroy(): void } | null = null;
    setProblem(null);
    const el = ref.current;
    p.mountAsync(el, text, {
      links: false, images: false, zoom: false, fontSize: large ? 15 : 14, autoDirection: !large,
      sanitize: (svg: string) => {
        const el = document.importNode(cleanSvg(svg), true);
        const said = [...new Set([...el.querySelectorAll('text')].map((t) => t.textContent?.trim()).filter(Boolean))].slice(0, 40).join(', ');
        el.setAttribute('role', 'img');
        el.setAttribute('aria-label', `${/^\s*sequence/.test(text) ? 'Sequence diagram' : 'Diagram'}: ${said}`);
        return el;
      },
      onRender: () => { if (!gone) setDrawn(true); },
      onError: (e: unknown) => { if (!gone) setProblem(first(e)); },
    } as Parameters<typeof p.mountAsync>[2]).then((m) => { if (gone) m.destroy(); else mounted = m; }, (e) => { if (!gone) setProblem(first(e)); });
    return () => { gone = true; mounted?.destroy(); el.replaceChildren(); };
  }, [p, text, large]);

  if (failed) return <FigureProblem message="The diagram drawer did not load. Reload the page." source={source} />;
  return (
    <>
      {problem ? <FigureProblem message={problem} source={source} /> : null}
      <div ref={ref} className="ck-mermaid" hidden={!!problem} data-drawn={drawn || undefined} />
    </>
  );
}
