/* A file from anywhere. The server guesses what each column is; here they see the guess, fix what is unclear, then save. */
import { useRef, useState } from 'react';
import { Said } from './TotalsSheet';
import { api } from '../../api/client';
import type { ImportAsk, ImportDraft, Mapping } from '../../api/types';
import { useApp } from '../../shell/app-state';
import { Button, Field, Fold, LinkButton, Problem, Sheet, useAct } from '../../ui';
import { count, fullDay, shortDay } from '../../ui/format';
import { ScopeOptions } from './scopes';

type Col = keyof Mapping['columns'];
const MAIN: { id: Col; name: string }[] = [{ id: 'type', name: 'Topic' }, { id: 'correct', name: 'Right or wrong' }, { id: 'at', name: 'Date' }, { id: 'seconds', name: 'Time' }];
const REST: { id: Col; name: string }[] = [
  { id: 'given', name: 'Your answer' }, { id: 'key', name: 'Right answer' }, { id: 'difficulty', name: 'Difficulty' }, { id: 'timed', name: 'Timed' },
  { id: 'set', name: 'Set or test' }, { id: 'section', name: 'Section' }, { id: 'id', name: 'Question number' }, { id: 'url', name: 'Link' }, { id: 'note', name: 'Note' }, { id: 'wrong', name: 'Wrong, if it has its own column' },
];

export function ImportSheet({ first, onClose }: { first: ImportDraft; onClose: () => void }) {
  const { state } = useApp();
  const [d, setD] = useState(first);
  const [map, setMap] = useState(first.mapping);
  const { run, busy, error } = useAct();
  const [checking, setChecking] = useState<unknown>();
  const turn = useRef(0);
  const change = async (m: Mapping) => {
    setMap(m);
    const mine = ++turn.current;
    try { const next = await api.checkImport(d.id, m); if (mine === turn.current) { setD(next); setChecking(undefined); } }
    catch (e) { if (mine === turn.current) setChecking(e); }
  };
  const column = (id: Col, v: string) => { const columns = { ...map.columns }; if (v) columns[id] = v; else delete columns[id];
    if (id !== 'correct' && id !== 'wrong') return void change({ ...map, columns });
    if (id === 'correct') delete columns.wrong;
    void change({ ...map, columns, result: undefined, values: { ...map.values, correct: {} } });       // what was said about one column does not hold for another
  };
  const value = (field: string, from: string, to: string) => void change({ ...map, values: { ...map.values, [field]: { ...map.values[field], [from]: to } } });
  const pick = (c: { id: Col; name: string }) => (
    <Field key={c.id} label={c.name}><select className="input" value={map.columns[c.id] ?? ''} onChange={(e) => column(c.id, e.target.value)}><option value="">Not in this file</option>{d.columns.map((x) => <option key={x}>{x}</option>)}</select></Field>
  );

  if (d.state === 'saved') {
    return (
      <Sheet title={d.replaced ? `${count(d.replaced.changed, 'answer')} brought up to date` : `${count(d.added, 'answer')} added`} onClose={onClose}>
        <Said site={d.source} />
        <p className="muted">{count(d.missed, 'miss', 'misses')} among them.{!!d.replaced?.added && ` ${count(d.replaced.added, 'new answer')} added.`}{!!d.replaced?.kept && ` ${count(d.replaced.kept, 'answer')} this reading could not place stayed as they were.`}{d.replaced && ' Your notes are still there.'}</p>
        <LeftOut d={d} />
        <div className="actions" style={{ marginTop: 20 }}><LinkButton to="/progress" look="primary">See what costs you points</LinkButton>{!d.replaced && <Button look="ghost" disabled={busy} onClick={() => run(async () => { await api.undoImport(d.id); onClose(); })}>Undo</Button>}</div>
        {error !== undefined && <Problem error={error} />}
      </Sheet>
    );
  }
  const left = d.unclear_rows ?? d.unclear.length;
  // Every topic word in the file, the unsure ones first. An older server lists only the words in its sample of bad rows.
  const words = (d.words ?? [...new Map(d.unclear.filter((u) => u.value && (u.field === 'type' || u.field === 'correct')).map((u) => [`${u.field}:${u.value}`, { field: u.field as 'type' | 'correct', value: u.value, to: null, rows: 0 }])).values()])
    .map((w) => ({ sure: w.to !== null, ...w }));
  const open = words.filter((w) => !w.sure || w.to === null), known = words.filter((w) => w.field === 'type' && w.sure && w.to !== null);
  const others = d.unclear.filter((u) => !words.some((w) => w.field === u.field && w.value === u.value));
  const word = (w: (typeof words)[number]) => (
    <li key={`${w.field}:${w.value}`}><span>{w.value}{w.rows > 0 && <small className="num"> {count(w.rows, 'row')}</small>}</span>
      <select className="input" aria-label={`What ${w.value} means`} value={w.sure ? w.to ?? '' : ''} onChange={(e) => value(w.field, w.value, e.target.value)}>
        <option value="" disabled>{w.field === 'type' ? 'Left out. Pick a topic' : 'Left out. Right or wrong?'}</option>
        {w.field === 'type' ? <ScopeOptions exam={state.exam!} /> : <><option value="true">Right</option><option value="false">Wrong</option></>}
      </select></li>
  );
  const asks = d.asks ?? [], held = asks.length > 0;
  const needsDay = !!d.undated && !map.fixed?.at;
  const same = !!d.before && !map.again;                       // adding the same file's rows again would save one answer twice, once each way
  const fixed = (k: 'at' | 'set', v: string) => void change({ ...map, fixed: { ...map.fixed, [k]: v || undefined } });
  const add = (replace?: boolean) => run(async () => setD(await api.saveImport(d.id, map, replace)));
  return (
    <Sheet title={d.name} onClose={onClose} wide>
      {d.before && <p className="note">You brought this file in on {shortDay(d.before.at)}: {count(d.before.added, 'answer')}.{!d.ready && !held && ' There is nothing new in it.'}</p>}
      <p className="tally num" aria-live="polite"><strong>{d.ready}</strong> of {count(d.rows, 'row')} ready <span className="muted small">{[`${count(d.missed, 'miss', 'misses')}`, d.already && `${d.already} already here`, left && `${left} left out`].filter(Boolean).join(', ')}</span></p>
      {asks.map((a) => <Ask key={a.kind} a={a} map={map} change={change} />)}
      {d.result?.asked && map.result && !asks.some((a) => a.kind === 'result') && <div className="ask-done num">{count(d.result.missed, 'miss', 'misses')}, {d.result.right} right. <Button look="ghost" onClick={() => void change({ ...map, result: { column: d.result!.column, flip: !d.result!.flip } })}>Turn it round</Button></div>}
      <LeftOut d={d} />
      {!!d.left_behind && <p className="muted small">Question text was left behind. It belongs to the site.</p>}
      {d.undated && (
        <div className="form-row" style={{ marginTop: 16 }}>
          <Field label="Day you did these"><input className="input" type="date" required max={state.today} value={map.fixed?.at ?? ''} onChange={(e) => fixed('at', e.target.value)} /></Field>
          {!map.columns.set && <Field label="Name of the test or set"><input className="input" defaultValue={map.fixed?.set ?? ''} placeholder="PrepTest 140" onBlur={(e) => e.target.value !== (map.fixed?.set ?? '') && fixed('set', e.target.value.trim())} /></Field>}
        </div>
      )}
      {d.undated && (d.already > 0 || map.again) && !asks.some((a) => a.kind === 'repeat') && <label className="tick"><input type="checkbox" checked={!!map.again} onChange={(e) => void change({ ...map, again: e.target.checked })} />I did these questions a second time</label>}
      {d.table && <Check d={d} map={map} change={change} />}
      {d.dates && !d.undated && <div className="dates num"><span>{fullDay(d.dates.from)} to {fullDay(d.dates.to)}{d.dates.undated > 0 && `, ${count(d.dates.undated, 'row')} with no date`}</span><label className="tick"><input type="checkbox" checked={!!map.day_first} onChange={(e) => void change({ ...map, day_first: e.target.checked, dates_sure: true })} />Dates put the day first</label></div>}
      <div className="form" style={{ marginTop: 18 }}>
        {open.length > 0 && <div><h3 className="quiet-head">What do these mean?</h3><ul className="words-map">{open.map(word)}</ul></div>}
        <div className="form-row">{MAIN.map(pick)}</div>
        {known.length > 0 && <Fold title={`Check the ${count(known.length, 'topic')} we matched`}><ul className="words-map">{known.map(word)}</ul></Fold>}
        {others.length > 0 && <Fold title="Which rows are left out"><ul className="plain num">{others.slice(0, 20).map((u) => <li key={`${u.row}${u.field}`}>Row {u.row}: {u.why}</li>)}{left > 20 && others.length > 20 && <li className="muted">and more like these</li>}</ul></Fold>}
        <Fold title="More columns">
          <div className="form-row">{REST.map(pick)}</div>
          {!d.dates && <label className="tick" style={{ marginTop: 14 }}><input type="checkbox" checked={!!map.day_first} onChange={(e) => void change({ ...map, day_first: e.target.checked, dates_sure: true })} />Dates put the day first</label>}
        </Fold>
        {(error ?? checking) !== undefined && <Problem error={error ?? checking} />}
        <div className="actions">
          {(!same || held) && <Button look="primary" disabled={busy || !d.ready || needsDay || held} onClick={() => add()}>{held ? 'Answer the question first' : needsDay ? 'Pick the day first' : `Add ${count(d.ready, d.before ? 'new answer' : 'answer')}`}</Button>}
          {d.before && <Button look={same && !held && d.ready ? 'primary' : undefined} disabled={busy || asks.some((a) => a.kind !== 'repeat')} onClick={() => add(true)}>Update the first import</Button>}
        </div>
      </div>
    </Sheet>
  );
}

/** One thing the file cannot settle. Nothing is saved until it is answered. */
function Ask({ a, map, change }: { a: ImportAsk; map: Mapping; change: (m: Mapping) => void }) {
  if (a.kind === 'exam') return <p className="note">You brought this in for the {a.exam}. Switch back to that test to add it.</p>;
  if (a.kind === 'dates') return (
    <div className="ask" role="group" aria-label="Which day"><p>Is {a.example} <strong>{fullDay(a.month)}</strong> or <strong>{fullDay(a.day)}</strong>?</p>
      <div className="actions"><Button onClick={() => change({ ...map, day_first: false, dates_sure: true })}>{shortDay(a.month)}</Button><Button onClick={() => change({ ...map, day_first: true, dates_sure: true })}>{shortDay(a.day)}</Button></div></div>
  );
  if (a.kind === 'repeat') return (
    <div className="ask" role="group" aria-label="Same list"><p><strong className="num">{a.rows}</strong> of these {a.of} match the list you brought in on {shortDay(a.at)}. Are they the same answers?</p>
      <div className="actions"><Button onClick={() => change({ ...map, again: false })}>The same, leave them out</Button><Button onClick={() => change({ ...map, again: true })}>No, I did them again</Button></div></div>
  );
  if (a.kind === 'key') return (
    <div className="ask" role="group" aria-label="What a column means"><p>What does <strong>“{a.column}”</strong> tell you?</p>
      {([['key', 'The right answer'], ['mark', 'Whether I was right']] as const).map(([as, name]) => (
        <div key={as}><div className="actions"><Button onClick={() => { const { key: _k, correct: _c, ...rest } = map.columns; void change({ ...map, columns: { ...rest, [as === 'key' ? 'key' : 'correct']: a.column }, correct_is: { column: a.column, as } }); }}>{name}</Button><span className="muted small num">{a[as].missed} missed, {a[as].right} right</span></div>
          <ul className="muted small">{a.rows.map((x, i) => <li key={i}>You put {x.given}, it says {x.correct}: <strong>{x[as] === null ? 'no result' : x[as] ? 'right' : 'a miss'}</strong></li>)}</ul></div>))}</div>
  );
  const how = [...(a.reads?.missed ?? []).map((v) => `\u201c${v}\u201d is a miss`), ...(a.reads?.right ?? []).map((v) => `\u201c${v}\u201d is right`)].join(', ');
  const say = (flip: boolean) => change({ ...map, result: { column: a.column, flip } });
  return (
    <div className="ask" role="group" aria-label="Right or wrong"><p><strong className="num">{a.missed} missed, {a.right} right.</strong> Is that correct?</p>
      <p className="muted small">{a.column ? how ? `Under \u201c${a.column}\u201d, ${how}.` : `From \u201c${a.column}\u201d.` : 'From your answer and the one beside it.'}{a.empty > 0 && ` ${count(a.empty, 'empty cell')} read as ${a.empty === a.right ? 'right' : a.empty === a.missed ? 'missed' : 'the other side'}.`}</p>
      <div className="actions"><Button look="primary" onClick={() => say(false)}>Yes</Button><Button onClick={() => say(true)}>No, the other way round</Button>
        {a.empty > 0 && <Button look="ghost" onClick={() => change({ ...map, values: { ...map.values, correct: { ...map.values.correct, '': 'skip' } } })}>Leave the empty ones out</Button>}</div></div>
  );
}

/** Every row that does not go in, counted by why. */
function LeftOut({ d }: { d: ImportDraft }) {
  const why = d.left_out ?? [], n = why.reduce((a, w) => a + w.rows, 0);
  return n ? <div className="left-out num"><p>{count(n, 'row')} left out</p><ul>{why.map((w) => <li key={w.why}><span>{w.rows}</span> {w.why}</li>)}</ul></div> : null;
}

/** Every row an AI read off a picture, to hold against the picture. Nothing it read counts until they have seen it. */
function Check({ d, map, change }: { d: ImportDraft; map: Mapping; change: (m: Mapping) => void }) {
  const first = [map.columns.id, map.columns.type].filter((c): c is string => !!c && d.columns.includes(c));       // on a phone the rest is a swipe away
  const show = [...first, ...d.columns.filter((c) => c !== map.columns.correct && !first.includes(c))];
  const set = (row: number, v: string) => {
    const fix = { ...map.fix }, skip = (map.skip ?? []).filter((x) => x !== row);
    delete fix[row];
    if (v === 'skip') skip.push(row); else if (v) fix[row] = v as 'true' | 'false';
    change({ ...map, fix, skip });
  };
  const said = (row: number) => map.skip?.includes(row) ? 'skip' : map.fix?.[row] ?? d.reads?.[row - 1] ?? '';
  return (
    <div className="check"><p><strong>{d.read_by} read this from your picture.</strong> Check each row against it.</p>
      <div className="check-in" data-scroll><table><thead><tr><th>Result</th>{show.map((c) => <th key={c}>{c === map.columns.id ? 'No.' : c}</th>)}</tr></thead>
        <tbody>{d.table!.map((r, i) => <tr key={i}><td><select className="input" aria-label={`Row ${i + 1}, result`} value={said(i + 1)} onChange={(e) => set(i + 1, e.target.value)}><option value="" disabled>Not clear</option><option value="true">Right</option><option value="false">Wrong</option><option value="skip">Leave out</option></select></td>{show.map((c) => <td key={c}>{r[c]}</td>)}</tr>)}</tbody></table></div></div>
  );
}
