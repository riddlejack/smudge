import { Component, Fragment, memo, useLayoutEffect, useMemo, type ReactNode } from 'react';
import type { Token, Tokens } from 'marked';
import { lazyModule, useLazy } from '../core/lazy';
import { RendererContext, useRenderers, type Renderers } from '../renderers';
import { CopyButton } from '../ui/CopyButton';
import { Figure } from '../figures/Figure';
import type { Figure as FigureSpec } from '../types';
import { parse, parseInline, repair, type MathToken } from './parse';
import { useSmooth } from './smooth';

export const mathModule = lazyModule(() => import('./math'));
export const highlightModule = lazyModule(() => import('./highlight'));

interface MarkdownProps {
  text: string;
  live?: boolean;
  renderers?: Renderers;
  /** Shown until there is a first word to see. */
  wait?: ReactNode;
  /** Every character up to this many is on screen. Called each time the typing catches up. */
  onShown?: (chars: number) => void;
}

export const Markdown = memo(function Markdown(p: MarkdownProps) {
  return <Raw text={p.text}><Typed {...p} /></Raw>;
});

/** Words that break the page's own code are shown as they came. */
class Raw extends Component<{ text: string; children: ReactNode }, { text: string; bad: boolean }> {
  override state = { text: this.props.text, bad: false };
  static getDerivedStateFromError() { return { bad: true }; }
  static getDerivedStateFromProps(p: { text: string }, s: { text: string }) { return p.text === s.text ? null : { text: p.text, bad: false }; }
  override render() { return this.state.bad ? <pre className="ck-raw">{this.props.text}</pre> : this.props.children; }
}

function Typed({ text, live = false, renderers, wait, onShown }: MarkdownProps) {
  const shown = useSmooth(text, live);
  const all = shown.length === text.length;
  useLayoutEffect(() => { if (all) onShown?.(text.length); }, [all, text.length, onShown]);
  const partial = live || shown.length < text.length;
  const tokens = useMemo(() => parse(partial ? repair(shown) : shown), [shown, partial]);
  const seen = tokens.findLastIndex((t) => t.type !== 'space' && t.type !== 'def');
  if (seen < 0 && wait && partial) return <>{wait}</>;
  const defs = Object.keys(tokens.links).length ? JSON.stringify(tokens.links) : ''; // an address at the end changes links above it
  const body = <div className="ck-md">{blocks(tokens, partial, defs)}</div>;
  return renderers ? <RendererContext value={renderers}>{body}</RendererContext> : body;
}

/** Drawn again only when its own source changed, so finished blocks stay still while the next one is typed. */
const Block = memo(function Block({ token, live, defs }: { token: Token; raw: string; live: boolean; defs: string }): ReactNode {
  switch (token.type) {
    case 'heading': {
      const t = token as Tokens.Heading;
      const H = `h${Math.min(6, t.depth + 2)}` as 'h3';
      return <H className={`ck-h ck-h${Math.min(3, t.depth)}`}>{inline(t.tokens)}</H>;
    }
    case 'paragraph': return <p>{inline((token as Tokens.Paragraph).tokens)}</p>;
    case 'text': { const t = token as Tokens.Text; return <>{t.tokens ? inline(t.tokens) : unescape(t.text)}</>; }
    case 'code': { const t = token as Tokens.Code; return <Fence lang={(t.lang ?? '').trim().split(/\s+/)[0] ?? ''} code={t.text} live={live && !/\n[ \t]*(`{3,}|~{3,})\s*$/.test(t.raw)} />; }
    case 'mathBlock': return <Tex tex={(token as unknown as MathToken).tex} display />;
    case 'hr': return <hr />;
    case 'blockquote': return <blockquote>{blocks((token as Tokens.Blockquote).tokens, live, defs)}</blockquote>;
    case 'list': {
      const t = token as Tokens.List;
      const items = t.items.map((it, i) => (
        <li key={i} className={it.task ? 'ck-task' : undefined}>
          {it.task ? <span className="ck-box" data-on={it.checked || undefined} role="img" aria-label={it.checked ? 'Done' : 'Not done'} /> : null}
          {blocks(it.tokens.filter((x) => x.type !== 'checkbox'), live && i === t.items.length - 1, defs)}
        </li>
      ));
      return t.ordered ? <ol start={typeof t.start === 'number' && t.start !== 1 ? t.start : undefined}>{items}</ol> : <ul>{items}</ul>;
    }
    case 'table': {
      const t = token as Tokens.Table;
      const side = (i: number) => (t.align[i] ? { textAlign: t.align[i]! } : undefined);
      return (
        <div className="ck-tablewrap" tabIndex={0} role="group" aria-label="Table">
          <table>
            <thead><tr>{t.header.map((c, i) => <th key={i} style={side(i)}>{inline(c.tokens)}</th>)}</tr></thead>
            <tbody>{t.rows.map((r, j) => <tr key={j}>{r.map((c, i) => <td key={i} style={side(i)}>{inline(c.tokens)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      );
    }
    case 'html': { const t = (token as Tokens.HTML).text.replace(COMMENT, '').replace(WRAP, ' ').trim(); return t ? <p>{inline(parseInline(t))}</p> : null; }
    default: return <p>{token.raw}</p>;
  }
}, (a, b) => a.raw === b.raw && a.live === b.live && a.defs === b.defs);

function blocks(tokens: Token[], live: boolean, defs: string): ReactNode[] {
  const last = tokens.findLastIndex((t) => t.type !== 'space' && t.type !== 'def');
  return tokens.map((t, i) => (t.type === 'space' || t.type === 'def' ? null : <Raw key={i} text={t.raw}><Block token={t} raw={t.raw} live={live && i === last} defs={defs} /></Raw>));
}

const TAG = /^<(\/?)(sub|sup|kbd|b|i|u|mark|s|strong|em)>$/i;
const WRAP = /<\/?(?:p|div|span|details|summary|center)(?:\s+(?:open|[\w:-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+)))*\s*\/?>/gi;
const COMMENT = /<!--[\s\S]*?(?:-->|$)/g;

/** Inline tokens. A few harmless tags are honoured when written bare and closed, and wrappers are dropped. Anything else in angle brackets is what the person should read: a<b, Vec<String>, <branch-name>. */
function inline(tokens: Token[] | undefined): ReactNode {
  if (!tokens) return null;
  const root: ReactNode[] = [];
  const open: { tag: string; kids: ReactNode[] }[] = [];
  const put = (n: ReactNode) => { (open.at(-1)?.kids ?? root).push(n); };
  const shut = () => { const { tag, kids } = open.pop()!; const T = tag as 'b'; put(<T>{keyed(kids)}</T>); };
  tokens.forEach((t, i) => {
    if (t.type !== 'html') { put(span(t)); return; }
    const m = TAG.exec(t.raw), tag = m?.[2]?.toLowerCase();
    if (/^<br\s*\/?>$/i.test(t.raw)) put(<br />);
    else if (tag && !m![1] && tokens.slice(i + 1).some((x) => x.type === 'html' && x.raw.toLowerCase() === `</${tag}>`)) open.push({ tag, kids: [] });
    else if (tag && m![1] && open.at(-1)?.tag === tag) shut();
    else put(t.raw.replace(COMMENT, '').replace(WRAP, ''));
  });
  while (open.length) shut();
  return keyed(root);
}

const keyed = (nodes: ReactNode[]) => nodes.map((n, i) => <Fragment key={i}>{n}</Fragment>);

function span(t: Token): ReactNode {
  switch (t.type) {
    case 'strong': return <strong>{inline((t as Tokens.Strong).tokens)}</strong>;
    case 'em': return <em>{inline((t as Tokens.Em).tokens)}</em>;
    case 'del': return <del>{inline((t as Tokens.Del).tokens)}</del>;
    case 'codespan': return <code>{(t as Tokens.Codespan).text}</code>;
    case 'br': return <br />;
    case 'link': { const l = t as Tokens.Link; return <Link href={l.href}>{inline(l.tokens)}</Link>; }
    case 'image': { const l = t as Tokens.Image; return <Picture src={l.href} alt={l.text} />; }
    case 'math': { const m = t as unknown as MathToken; return <Tex tex={m.tex} display={!!m.display} />; }
    case 'text': case 'escape': { const x = t as Tokens.Text; return x.tokens ? inline(x.tokens) : unescape(x.text); }
    default: return t.raw;
  }
}

const ENT: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: '\u00a0', copy: '©', reg: '®', deg: '°', times: '×', divide: '÷', minus: '−', middot: '·', hellip: '…', ndash: '–', mdash: '—', le: '≤', ge: '≥', ne: '≠', pi: 'π', rarr: '→', larr: '←' };
/** marked leaves entities for HTML to decode. React shows text, so they are decoded here. */
function unescape(s: string): string {
  if (!s.includes('&')) return s;
  return s.replace(/&(?:#(\d+)|#x([\da-f]+)|([a-z]+));/gi, (m, d, x, n) => (n ? (ENT[n] ?? m) : String.fromCodePoint(Math.min(0x10ffff, parseInt(d ?? x, d ? 10 : 16)))));
}

function Link({ href, children }: { href: string; children: ReactNode }) {
  const { link } = useRenderers();
  const own = link?.(href, children);
  if (own !== undefined) return <>{own}</>;
  const web = /^(https?:|mailto:)/i.test(href);
  if (!web && !/^(\/(?!\/)|#)/.test(href)) return <span title={/^[a-z][a-z\d+.-]*:/i.test(href) ? undefined : href}>{children}</span>;
  return <a href={href} {...(web ? { target: '_blank', rel: 'noopener noreferrer' } : {})}>{children}</a>;
}

/** A picture from the web would tell its server who is reading, so it becomes a link. */
function Picture({ src, alt }: { src: string; alt: string }) {
  if (/^(data:image\/|blob:|\/(?!\/))/.test(src)) return <img className="ck-img" src={src} alt={alt} loading="lazy" />;
  return <Link href={src}>{alt || 'Picture'}</Link>;
}

export function Tex({ tex, display = false }: { tex: string; display?: boolean }) {
  const m = useLazy(mathModule);
  if (!m) return display ? <div className="ck-tex-wait ck-math">{tex}</div> : <span className="ck-tex-wait">{tex}</span>;
  const html = { __html: m.typeset(tex, display) };
  return display ? <div className="ck-math" tabIndex={0} role="group" aria-label="Formula" dangerouslySetInnerHTML={html} /> : <span dangerouslySetInnerHTML={html} />;
}

/** One line that may hold TeX or bold, for figure text and choices. */
export function Inline({ text }: { text: string }) {
  const tokens = useMemo(() => parse(text), [text]);
  return <>{tokens.map((t, i) => <Fragment key={i}>{t.type === 'mathBlock' ? <Tex tex={(t as unknown as MathToken).tex} /> : 'tokens' in t && t.tokens ? inline(t.tokens) : t.type === 'space' ? ' ' : unescape((t as Tokens.Text).text ?? t.raw)}</Fragment>)}</>;
}

function Fence({ lang, code, live }: { lang: string; code: string; live: boolean }) {
  const l = lang.toLowerCase();
  if (l === 'mermaid' || l === 'figure' || l === 'svg') {
    if (live) return <div className="ck-fig-wait" role="status">Drawing</div>;
    let spec: FigureSpec;
    try { spec = l === 'mermaid' ? { kind: 'mermaid', source: code } : l === 'svg' ? { kind: 'svg', source: code } : JSON.parse(code) as FigureSpec; } catch {
      return <CodeBlock lang="json" code={code} live={false} />;
    }
    return <Figure spec={spec} />;
  }
  return <CodeBlock lang={l} code={code} live={live} />;
}

const NAMES: Record<string, string> = { js: 'JavaScript', jsx: 'JSX', ts: 'TypeScript', tsx: 'TSX', py: 'Python', python: 'Python', sh: 'Shell', bash: 'Shell', shell: 'Shell', zsh: 'Shell', json: 'JSON', html: 'HTML', css: 'CSS', sql: 'SQL', yml: 'YAML', yaml: 'YAML', md: 'Markdown', rs: 'Rust', rust: 'Rust', go: 'Go', cpp: 'C++', cs: 'C#', javascript: 'JavaScript', typescript: 'TypeScript', swift: 'Swift', java: 'Java', diff: 'Diff', toml: 'TOML', c: 'C' };

export function CodeBlock({ lang, code, live = false }: { lang: string; code: string; live?: boolean }) {
  const h = useLazy(highlightModule, !!lang);
  const html = useMemo(() => h?.colour(code, lang) ?? null, [h, code, lang]);
  return (
    <div className="ck-code">
      <div className="ck-codehead"><span>{NAMES[lang] ?? lang}</span>{live ? null : <CopyButton text={code} label="Copy code" />}</div>
      <pre tabIndex={0}>{html !== null ? <code dangerouslySetInnerHTML={{ __html: html }} /> : <code>{code}</code>}</pre>
    </div>
  );
}
