import { useState } from 'react';
import { useRenderers } from '../renderers';
import type { Figure as Spec, QuestionSpec } from '../types';
import { Inline, Markdown } from '../markdown/Markdown';
import { Icon } from '../ui/Icon';
import { Figure } from './Figure';
import { plainText } from './text';

type Of<K extends Spec['kind']> = Extract<Spec, { kind: K }>;

export function Table({ spec }: { spec: Of<'table'> }) {
  const number = spec.columns.map((_, i) => spec.rows.length > 0 && spec.rows.every((r) => r[i] == null || typeof r[i] === 'number' || /^[-−$]?[\d,.]+%?$/.test(String(r[i]))));
  // One number of decimals per column, so the points line up.
  const places = spec.columns.map((_, i) => (number[i] ? Math.max(0, ...spec.rows.map((r) => (typeof r[i] === 'number' ? (String(+(r[i] as number).toFixed(6)).split('.')[1]?.length ?? 0) : 0))) : 0));
  const cell = (v: string | number, i: number) => (typeof v === 'number' ? v.toLocaleString('en-US', number[i] ? { minimumFractionDigits: places[i]!, maximumFractionDigits: places[i]! } : { maximumFractionDigits: 6 }).replace('-', '−') : String(v));
  return (
    <div className="ck-tablewrap" tabIndex={0} role="group" aria-label={spec.caption ?? 'Table'}>
      <table>
        <thead><tr>{spec.columns.map((c, i) => <th key={i} data-num={number[i] || undefined} data-on={spec.highlight?.column === i || undefined}><Inline text={String(c)} /></th>)}</tr></thead>
        <tbody>{spec.rows.map((r, j) => <tr key={j} data-on={spec.highlight?.row === j || undefined}>{spec.columns.map((_, i) => <td key={i} data-num={number[i] || undefined} data-on={spec.highlight?.column === i || undefined}>{r[i] == null ? '' : <Inline text={cell(r[i]!, i)} />}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

export function Argument({ spec }: { spec: Of<'argument'> }) {
  return (
    <div className="ck-arg">
      <ul>{spec.premises.map((p, i) => <li key={i}><Inline text={p} /></li>)}</ul>
      {spec.gap ? <div className="ck-gap"><span>What it assumes</span><p><Inline text={spec.gap} /></p></div> : null}
      <div className="ck-concl"><span>So</span><p><Inline text={spec.conclusion} /></p></div>
    </div>
  );
}

export function Steps({ spec }: { spec: Of<'steps'> }) {
  return (
    <ol className="ck-steps">{spec.items.map((s, i) => {
      const { title, detail } = typeof s === 'string' ? { title: s, detail: undefined } : s;
      return <li key={i}><p><Inline text={title} /></p>{detail ? <p className="ck-stepdetail"><Inline text={detail} /></p> : null}</li>;
    })}</ol>
  );
}

/** A plain question card. A host with its own player passes `renderers.figures.question`. */
export function Question({ spec }: { spec: Of<'question'> }) {
  const { onQuestion, questionNote } = useRenderers();
  const q: QuestionSpec | undefined = spec.question;
  const [picked, setPicked] = useState<string[]>(q?.picked === undefined ? [] : [q.picked].flat());
  const [done, setDone] = useState(q?.picked !== undefined);
  if (!q) return <p className="ck-fignote">This question lives in the app that made it.</p>;
  const key = q.key === undefined ? null : [q.key].flat();
  const right = key && picked.length === key.length && key.every((k) => picked.includes(k));
  const pick = (id: string) => { if (!done) setPicked((p) => (q.multi ? (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]) : [id])); };
  const check = () => { setDone(true); onQuestion?.(q.id ?? spec.question_id, q.multi ? picked : picked[0]!); };
  return (
    <div className="ck-q">
      {q.passage ? <blockquote><Markdown text={q.passage} /></blockquote> : null}
      <div className="ck-qstem"><Markdown text={q.stem} /></div>
      {q.figure ? <Figure spec={q.figure} /> : null}
      <div className="ck-choices" role={q.multi ? 'group' : 'radiogroup'} aria-label={q.multi ? 'Choices. Pick all that apply' : 'Choices'}>
        {(q.choices ?? []).map((c) => {
          const on = picked.includes(c.id), state = done && key ? (key.includes(c.id) ? 'key' : on ? 'miss' : undefined) : undefined;
          return (
            <button key={c.id} type="button" role={q.multi ? 'checkbox' : 'radio'} aria-checked={on} aria-disabled={done || undefined} data-state={state} data-multi={q.multi || undefined} aria-label={`${c.id}: ${plainText(c.text)}${state === 'key' ? '. Right answer' : state === 'miss' ? '. Your answer, not right' : ''}`} onClick={() => pick(c.id)}>
              <span className="ck-letter">{c.id}</span><span className="ck-choice"><Inline text={c.text} /></span>
              {state ? <Icon name={state === 'key' ? 'check' : 'close'} size={15} /> : null}
            </button>
          );
        })}
      </div>
      {!done ? <button type="button" className="ck-btn ck-primary" disabled={!picked.length} onClick={check}>Check</button> : (
        <div className="ck-qafter" role="status">
          <p className="ck-verdict" data-right={right || undefined}>{right ? 'Right.' : key ? `The answer is ${key.join(' and ')}.` : 'Answer sent.'}</p>
          {q.explanation?.key_step ? <p><b>Key step</b> <Inline text={q.explanation.key_step} /></p> : null}
          {q.explanation?.trap ? <p><b>The trap</b> <Inline text={q.explanation.trap} /></p> : null}
          {q.explanation?.full ? <details><summary>Full explanation</summary><Markdown text={q.explanation.full} /></details> : null}
        </div>
      )}
      {questionNote ? <p className="ck-fignote">{questionNote}</p> : null}
    </div>
  );
}
