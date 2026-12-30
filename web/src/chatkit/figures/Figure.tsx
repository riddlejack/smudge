import { Component, memo, useMemo, useRef, useState, type ReactNode } from 'react';
import { lazyModule, useFailed, useLazy } from '../core/lazy';
import { RendererContext, useRenderers, type Renderers } from '../renderers';
import type { Figure as Spec } from '../types';
import { Icon } from '../ui/Icon';
import { Sheet } from '../ui/Sheet';
import { FigureProblem } from './Problem';

const drawers = lazyModule(async () => { const [d, c] = await Promise.all([import('./draw'), import('./check')]); return { Draw: d.Draw, problem: c.problem, tidy: c.tidy }; });

const WIDE = new Set(['mermaid', 'geometry', 'plot', 'chart', 'numberline', 'venn', 'svg', 'html', 'table']);

export const Figure = memo(function Figure({ spec, title, renderers, onAnswer }: { spec: Spec; title?: string; renderers?: Renderers; onAnswer?: (questionId: string, choice: string | string[]) => void }) {
  const above = useRenderers();
  const r = useMemo<Renderers>(() => ({ ...above, ...renderers, ...(onAnswer ? { onQuestion: (id, c) => onAnswer(id ?? '', c) } : {}) }), [above, renderers, onAnswer]);
  return <RendererContext value={r}><Safe key={safeKey(spec)}><Body spec={spec} title={title} /></Safe></RendererContext>;
}, (a, b) => a.title === b.title && a.renderers === b.renderers && a.onAnswer === b.onAnswer && (a.spec === b.spec || safeKey(a.spec) === safeKey(b.spec)));

const safeKey = (s: unknown) => { try { return JSON.stringify(s) ?? ''; } catch { return ''; } };

function Body({ spec: raw, title }: { spec: Spec; title?: string | undefined }) {
  const { figures } = useRenderers();
  const kind = (raw as Spec | null)?.kind ?? '';
  const own = Object.hasOwn(figures ?? {}, kind) ? figures![kind] : undefined;
  const d = useLazy(drawers, !own);
  const failed = useFailed(drawers);
  const [open, setOpen] = useState(false);
  const big = useRef<HTMLDivElement>(null);
  if (own) return <figure className="ck-figure" data-kind={kind}>{own({ spec: raw, ...(title ? { title } : {}) })}</figure>;
  if (failed) return <FigureProblem message="The drawing code did not load. Reload the page." />;
  if (!d) return <div className="ck-fig-wait" role="status">Drawing</div>;
  const spec = d.tidy(raw) as Spec;
  const wrong = d.problem(spec);
  if (wrong) return <FigureProblem message={wrong} source={JSON.stringify(spec, null, 2) ?? ''} />;
  if (kind.startsWith('x-')) return <FigureProblem message={`This app does not draw "${kind}".`} source={JSON.stringify(spec, null, 2)} />;
  const caption = 'caption' in spec && typeof spec.caption === 'string' ? spec.caption : undefined;
  const name = title ?? caption ?? 'Figure';
  const save = () => { const svg = big.current?.querySelector('svg'); if (svg) void import('./save').then((s) => s.savePng(svg, name)).catch(() => {}); };
  return (
    <figure className="ck-figure" data-kind={kind}>
      {title ? <div className="ck-figtitle">{title}</div> : null}
      {WIDE.has(kind) ? <button type="button" className="ck-iconbtn ck-expand" aria-label={`Open ${name} larger`} title="Open larger" onClick={() => setOpen(true)}><Icon name="expand" /></button> : null}
      <d.Draw spec={spec} {...(title ? { title } : {})} />
      {caption && caption !== title ? <figcaption>{caption}</figcaption> : null}
      {open ? (
        <Sheet title={name} wide onClose={() => setOpen(false)} actions={['html', 'table', 'svg'].includes(kind) || (kind === 'chart' && 'type' in spec && spec.type === 'bar') ? null : <button type="button" className="ck-btn" onClick={save}><Icon name="save" />Save as PNG</button>}>
          <div className="ck-large" ref={big}><Safe><d.Draw spec={spec} large {...(title ? { title } : {})} /></Safe></div>
        </Sheet>
      ) : null}
    </figure>
  );
}

/** A drawer that throws takes down only its own figure. */
class Safe extends Component<{ children: ReactNode }, { message: string | null }> {
  override state = { message: null as string | null };
  static getDerivedStateFromError(e: unknown) { return { message: e instanceof Error && e.name !== 'TypeError' ? e.message : 'The figure is not in a shape the page can read.' }; }
  override render() { return this.state.message !== null ? <FigureProblem message={this.state.message} /> : this.props.children; }
}
