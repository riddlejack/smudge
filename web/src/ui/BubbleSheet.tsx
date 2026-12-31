/* The answer sheet: a row of letters for each question, filled in with what the student picked. A cross is a wrong pick and a double ring is the right answer, so nothing rests on colour alone. */
import type { ReactNode } from 'react';
import { Icon } from '../shell/icons';

export interface SheetRow {
  key: string;
  /** What stands at the start of the row: its number, or its topic. */
  name: string;
  /** How the question begins, so it can be recognised. Shown where there is no room for names beside the letters. */
  begins?: ReactNode;
  letters: string[];
  given: string[];
  /** Empty while it must stay hidden. */
  answer: string[];
  /** Takes more than one letter. */
  many?: boolean;
  now?: boolean;
  /** Marked wrong. Read off the letters when there are some. */
  wrong?: boolean;
  /** Right once the clock was off. */
  late?: boolean;
  flagged?: boolean;
  /** For questions with no letters, and for a screen reader. */
  said: string;
  /** Starts a part of the sheet. */
  part?: ReactNode;
}
const missed = (r: SheetRow) => r.wrong ?? (r.answer.length > 0 && r.given.length > 0 && (r.given.length !== r.answer.length || r.given.some((l) => !r.answer.includes(l))));
export function BubbleSheet({ title, side, rows, cols = 1, named = false, onRow, onPick, legend = true }: { title: string; side?: ReactNode; rows: SheetRow[]; cols?: 1 | 2 | 3; named?: boolean; onRow: (i: number) => void; onPick?: (i: number, letter: string) => void; legend?: boolean }) {
  const marked = rows.some((r) => r.answer.length), misses = rows.some((r) => r.letters.length > 0 && missed(r));
  return (
    <div>
      <div className={`bs num${named ? ' by-name' : ''}`} data-cols={cols} role="group" aria-label={title}>
        <p className="bs-head">{title}{side && <span>{side}</span>}</p>
        <div className="bs-in">{rows.map((r, i) => {
          const wrong = missed(r), known = r.answer.length > 0, open = !!onPick && !known;
          return [r.part && <p key={`${r.key}p`} className="bs-sec">{r.part}</p>, (
            <div key={r.key} className="bs-row" data-now={r.now || undefined}>
              <button type="button" className="bs-no" aria-current={r.now ? 'true' : undefined} aria-label={`${named ? r.name : `Question ${r.name}`}, ${r.said}`} title={named ? r.name : undefined} onClick={() => onRow(i)}>{r.begins && <span className="bs-begins">{r.begins}</span>}<span className="bs-name">{r.name}</span></button>
              {r.letters.length ? <div className="bs-let" role={open ? (r.many ? 'group' : 'radiogroup') : undefined} aria-label={open ? `Question ${r.name}` : undefined} aria-hidden={open ? undefined : true}>{r.letters.map((l) => {
                const on = r.given.includes(l), right = r.answer.includes(l), marks = { 'data-f': (on && (!known || right)) || undefined, 'data-w': (on && known && !right) || undefined, 'data-k': (!on && right) || undefined };
                return open ? <button key={l} type="button" role={r.many ? 'checkbox' : 'radio'} aria-checked={on} aria-label={l} className="bb" {...marks} onClick={() => onPick(i, l)}>{l}</button> : <i key={l} className="bb" style={{ fontStyle: 'normal' }} {...marks}>{l}</i>;
              })}</div> : <span className="bs-other">{r.said}</span>}
              <span className="bs-end" aria-hidden="true">{r.flagged ? <Icon name="flag" /> : wrong ? (r.late ? '◔' : '✕') : ''}</span>
            </div>)];
        })}</div>
      </div>
      {legend && marked && <p className="bs-key"><span><i className="bb" data-f="" />your answer</span>{misses && <><span><i className="bb" data-w="" />your answer, wrong</span><span><i className="bb" data-k="" />the right answer</span></>}{rows.some((r) => r.late) && <span><b className="bs-end">◔</b>right without the clock</span>}</p>}
    </div>
  );
}
/** One bubble an answer, oldest first. */
export const Strip = ({ answers }: { answers: { id: string; right: boolean }[] }) => <span className="strip-b" aria-hidden="true">{answers.map((a) => <i key={a.id} className={`bub ${a.right ? 'r' : 'w'}`} />)}</span>;

/* A figure drawn in bubbles, five across and seven down for each digit, doubled. */
const DOT: Record<string, string> = { 0: '01110100011001110101110011000101110', 1: '00100011000010000100001000010001110', 2: '01110100010000100010001000100011111', 3: '11111000100010000010000011000101110', 4: '00010001100101010010111110001000010', 5: '11111100001111000001000011000101110', 6: '00110010001000011110100011000101110', 7: '11111000010001000100010000100001000', 8: '01110100011000101110100011000101110', 9: '01110100011000101111000010001001100' };
export function BubbleFigure({ text, label }: { text: string; label: string }) {
  const on = new Set<string>(), dot = (x: number, y: number) => { for (const a of [0, 1]) for (const b of [0, 1]) on.add(`${x + a},${y + b}`); };
  let x = 2;
  for (const c of text) {
    if (c === '.') { dot(x, 13); x += 4; continue; }
    const d = DOT[c]; if (!d) continue;
    for (let i = 0; i < 35; i++) if (d[i] === '1') dot(x + 2 * (i % 5), 1 + 2 * Math.floor(i / 5));
    x += 12;
  }
  const w = Math.max(35, Math.ceil((x + 1) / 5) * 5), h = 16;
  return <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={label}>{Array.from({ length: w * h }, (_, i) => {
    const cx = i % w, cy = Math.floor(i / w), f = on.has(`${cx},${cy}`);
    return f ? <circle key={i} className="f" cx={cx + .5} cy={cy + .5} r=".42" style={{ '--n': cx + ((cy * 7) % 5) } as React.CSSProperties} /> : <g key={i}><circle cx={cx + .5} cy={cy + .5} r=".4" /><text x={cx + .5} y={cy + .66}>{'ABCDE'[cx % 5]}</text></g>;
  })}</svg>;
}
