/* The controls for answering, one per response kind. They hold nothing: the player owns the answer, the strikes and the lock. */
import type { ReactNode } from 'react';
import type { Choice, Given, Question, Reveal } from '../../api/types';
import { FormAnswer } from '../../ui/FormAnswer';
import { Rich } from '../../ui/Rich';
import { asList, asPicks, asText, drop, inKey, pick, slotsOf, strikeId, targets } from './given';

export interface AnswerProps {
  q: Question;
  given: Given | null;
  struck: string[];
  /** Checked: nothing can change any more. */
  locked: boolean;
  reveal: Reveal | null;
  /** Blind review: what they chose on the clock. */
  was?: Given | null;
  onGiven: (g: Given | null, note?: string) => void;
  onStruck: (s: string[], g: Given | null) => void;
}

const has = (g: Given | null | undefined, id: string, slot?: string) => (!g ? false : slot ? asPicks(g)[slot] === id : Array.isArray(g) ? g.includes(id) : g === id);

export function Answer(p: AnswerProps) {
  const { q, given, locked, reveal } = p;
  const r = q.response;
  if (r.kind === 'text') return <textarea className="input pl-write" rows={7} aria-label="Your answer" value={asText(given)} readOnly={locked} onChange={(e) => p.onGiven(e.target.value || null)} />;
  if (r.kind === 'number') return <NumberBox {...p} form={r.form} before={r.before} after={r.after} />;
  if (r.kind === 'form') return <FormAnswer q={q} given={given} locked={locked} answer={reveal?.key ?? null} was={p.was} onGiven={p.onGiven} />;
  if (r.kind === 'grid') return <Grid {...p} />;
  if (r.kind === 'blanks') {
    const t = targets(q);
    return (
      <div className="blanks">
        {r.slots.map((s, i) => (
          <div key={s.id} className="blank" role="radiogroup" aria-label={`Blank ${ROMAN[i]}`}>
            {r.slots.length > 1 && <p className="blank-name">Blank ({ROMAN[i]})</p>}
            {(s.choices ?? []).map((c) => <Row key={c.id} {...p} c={c} slot={s.id} letter={t.find((x) => x.slot === s.id && x.id === c.id)!.letter} />)}
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="choices" role={r.kind === 'one' ? 'radiogroup' : 'group'} aria-label="Choices" data-many={r.kind === 'many' || undefined} data-short={r.kind === 'one' && r.in_passage ? '' : undefined}>
      {q.choices.map((c) => <Row key={c.id} {...p} c={c} letter={c.id} tag={!reveal && has(p.was, c.id) ? 'On the clock' : undefined} />)}
      {locked && reveal && r.kind === 'many' && <p className="sr">{asList(given).length} picked</p>}
    </div>
  );
}
export const ROMAN = ['i', 'ii', 'iii', 'iv', 'v'];

function Row({ q, given, struck, locked, reveal, onGiven, onStruck, c, slot, letter, tag, was }: AnswerProps & { c: Choice; slot?: string; letter: string; tag?: string }) {
  const id = strikeId(c.id, slot), out = struck.includes(id), on = has(given, c.id, slot);
  const key = !!reveal && inKey(reveal.key, c.id, slot), wrong = !!reveal && on && !key;
  const many = q.response.kind === 'many';
  tag ??= key ? 'Answer' : wrong ? 'Yours' : !reveal && slot && has(was, c.id, slot) ? 'On the clock' : undefined;
  const choose = () => {
    const next = pick(q, given, c.id, slot);
    if (out) onStruck(struck.filter((x) => x !== id), next.given);
    else onGiven(next.given, next.note);
  };
  return (
    <div className="ch" data-on={on || undefined} data-out={out || undefined} data-key={key || undefined} data-wrong={wrong || undefined}>
      <button type="button" className="ch-pick" role={many ? 'checkbox' : 'radio'} aria-checked={on} disabled={locked} onClick={choose}>
        <span className="ch-l" aria-hidden="true">{letter}</span>
        <span className="ch-t"><Rich text={c.text} inline /></span>
        {tag && <span className="ch-tag">{tag}</span>}
      </button>
      <button type="button" className="ch-x" hidden={locked} aria-pressed={out} aria-label={out ? `Put ${letter} back` : `Strike out ${letter}`} title={`${out ? 'Put back' : 'Strike out'} (Shift ${letter})`}
        onClick={() => (out ? onStruck(struck.filter((x) => x !== id), given) : onStruck([...struck, id], drop(q, given, c.id, slot)))}><s>{letter}</s></button>
    </div>
  );
}

function NumberBox({ given, locked, reveal, was, onGiven, form, before, after }: AnswerProps & { form?: 'decimal' | 'fraction'; before?: string; after?: string }) {
  const text = asText(given), [top = '', bottom = ''] = text.split('/');
  const box = (label: string, value: string, set: (v: string) => void) => (
    <input className="input num" aria-label={label} value={value} readOnly={locked} autoComplete="off" autoCapitalize="off" spellCheck={false} enterKeyHint="done" onChange={(e) => set(e.target.value)} />
  );
  return (
    <div className="number" data-locked={locked || undefined}>
      {before && <span>{before}</span>}
      {form === 'fraction'
        ? <span className="frac">{box('Top of the fraction', top, (v) => onGiven(v || bottom ? `${v}/${bottom}` : null))}<i />{box('Bottom of the fraction', bottom, (v) => onGiven(top || v ? `${top}/${v}` : null))}</span>
        : box('Your answer', text, (v) => onGiven(v || null))}
      {after && <span>{after}</span>}
      {!reveal && was && <span className="muted small">On the clock: {asText(was)}</span>}
    </div>
  );
}

function Grid({ q, given, locked, reveal, onGiven, was }: AnswerProps) {
  const rows = slotsOf(q), g = asPicks(given);
  return (
    <div className="grid-scroll"><table className="grid" data-wide={q.choices.length > 3 || undefined}>
      <thead><tr><td />{q.choices.map((c) => <th key={c.id} scope="col"><Rich text={c.text} inline /></th>)}</tr></thead>
      <tbody>{rows.map((s) => (
        <tr key={s.id} role="radiogroup" aria-label={s.label ?? s.id}>
          <th scope="row"><Rich text={s.label ?? s.id} inline /></th>
          {q.choices.map((c) => {
            const on = g[s.id] === c.id, key = !!reveal && inKey(reveal.key, c.id, s.id);
            return (
              <td key={c.id}>
                <button type="button" role="radio" aria-checked={on} aria-label={`${s.label ?? s.id}: ${c.text}${key ? ', the answer' : ''}`} disabled={locked}
                  data-key={key || undefined} data-wrong={(!!reveal && on && !key) || undefined} data-was={(!reveal && has(was, c.id, s.id)) || undefined} onClick={() => onGiven({ ...g, [s.id]: c.id })}><i /></button>
              </td>
            );
          })}
        </tr>
      ))}</tbody>
    </table></div>
  );
}

/** What stands in the sentence for each blank: its number, then the word they picked. */
export function blankSlots(q: Question, given: Given | null): Record<string, ReactNode> {
  const g = asPicks(given), many = slotsOf(q).length > 1;
  return Object.fromEntries(slotsOf(q).map((s, i) => {
    const c = s.choices?.find((x) => x.id === g[s.id]);
    return [s.id, <span key={s.id} className="gap" data-full={c ? '' : undefined}>{c ? <Rich text={c.text} inline /> : many ? `(${ROMAN[i]})` : <span className="sr">blank</span>}</span>];
  }));
}
