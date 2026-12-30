/* Right and total by topic, copied off a progress page by eye. For sites that allow nothing else, and for books and classes. Next time they
   type the new totals, and only what is new is added. */
import { useState } from 'react';
import { api } from '../../api/client';
import type { TopicTotal } from '../../api/types';
import { useApp } from '../../shell/app-state';
import { Button, Field, LinkButton, Problem, Sheet, useAct } from '../../ui';
import { count } from '../../ui/format';
import { ScopeOptions, scopeName } from './scopes';

type Cell = { right: string; n: string };
type Rows = Record<string, Cell>;

/** What was typed, as the server wants it, and what is not finished. */
export function typed(rows: Rows): { ready: { scope: string; right: number; n: number }[]; bad: string[] } {
  const ready = [], bad = [];
  for (const [scope, c] of Object.entries(rows)) {
    if (!c.right.trim() && !c.n.trim()) continue;
    const right = Number(c.right), n = Number(c.n);
    if (c.right.trim() && c.n.trim() && Number.isInteger(right) && Number.isInteger(n) && right >= 0 && right <= n) { if (n) ready.push({ scope, right, n }); } else bad.push(scope);
  }
  return { ready, bad };
}

export function Said({ site }: { site?: string }) { return site ? <p>From {site}.</p> : null; }

export function TotalsSheet({ site: known, first, running, onClose }: { site?: string; first?: TopicTotal[]; running: boolean; onClose: () => void }) {
  const { state } = useApp();
  const exam = state.exam!;
  const start: Rows = {};
  for (const t of first ?? []) if (t.scope && exam.types.some((x) => x.id === t.scope) && !start[t.scope]) start[t.scope] = { right: String(t.right), n: String(t.n) };
  const [rows, setRows] = useState<Rows>(start);
  const [left, setLeft] = useState((first ?? []).filter((t) => !t.scope || start[t.scope]?.n !== String(t.n) || start[t.scope]?.right !== String(t.right)));
  const [site, setSite] = useState(known ?? '');
  const [soFar, setSoFar] = useState(running);
  const [timed, setTimed] = useState(false);
  const [at, setAt] = useState(state.today);
  const [minutes, setMinutes] = useState('');
  const [done, setDone] = useState<Awaited<ReturnType<typeof api.logTotals>>>();
  const { run, busy, error } = useAct();
  const { ready, bad } = typed(rows);
  const n = ready.reduce((a, r) => a + r.n, 0);
  const put = (scope: string, k: keyof Cell, v: string) => setRows({ ...rows, [scope]: { right: '', n: '', ...rows[scope], [k]: v.replace(/\D/g, '') } });
  const match = (t: TopicTotal, scope: string) => {      // two of their topics can be one of ours
    const had = rows[scope];
    setRows({ ...rows, [scope]: { right: String(Number(had?.right || 0) + t.right), n: String(Number(had?.n || 0) + t.n) } });
    setLeft(left.filter((x) => x !== t));
  };

  if (done) {
    return (
      <Sheet title={done.added ? `${count(done.added, 'answer')} added` : 'Nothing new to add'} onClose={onClose}>
        <p className="muted">{done.added ? (done.missed ? `${count(done.missed, 'miss', 'misses')} among them.` : 'No misses.') : 'These totals are here already.'}</p>
        {done.lower.length > 0 && <div className="note" style={{ marginTop: 14 }}><p>Not added, because more is here already:</p><ul className="plain num">{done.lower.map((l) => <li key={l.scope}>{l.name}: {l.have_right} right of {l.have}</li>)}</ul></div>}
        <div className="actions" style={{ marginTop: 20 }}>
          <LinkButton to="/progress" look="primary">See your progress</LinkButton>
          {done.import_id && <Button look="ghost" disabled={busy} onClick={() => run(async () => { await api.undoImport(done.import_id!); onClose(); })}>Undo</Button>}
        </div>
        {error !== undefined && <Problem error={error} />}
      </Sheet>
    );
  }
  return (
    <Sheet title={known ? `Type totals from ${known}` : 'Type totals'} onClose={onClose} wide>
      <form className="form" onSubmit={(e) => { e.preventDefault(); void run(async () => setDone(await api.logTotals({ site: site.trim(), rows: ready, at, so_far: soFar, timed, minutes: !soFar && Number(minutes) > 0 ? Number(minutes) : undefined }))); }}>
        {!known && <Field label="Where"><input className="input" required value={site} onChange={(e) => setSite(e.target.value)} placeholder="A site, a book, a class" maxLength={60} /></Field>}
        <label className="tick"><input type="checkbox" checked={soFar} onChange={(e) => setSoFar(e.target.checked)} /><span>These are totals since I started there<small className="muted under">Next time, type the new totals. Only the difference is added.</small></span></label>
        {left.length > 0 && <div><h3 className="quiet-head">Which topic are these?</h3><ul className="words-map">{left.map((t) => <li key={t.topic}><span>{t.topic} <small className="num">{t.right} of {t.n}</small></span><select className="input" aria-label={`Topic for ${t.topic}`} value="" onChange={(e) => match(t, e.target.value)}><option value="" disabled>Left out. Pick a topic</option><ScopeOptions exam={exam} /></select></li>)}</ul></div>}
        <div className="totals">{exam.sections.map((s) => (
          <fieldset key={s.id}><legend>{s.name}</legend><div className="totals-head" aria-hidden="true"><span /><span>Right</span><span>Total</span></div>
            {exam.types.filter((t) => t.section === s.id).map((t) => (
              <div key={t.id} className={bad.includes(t.id) && rows[t.id]?.right && rows[t.id]?.n ? 'totals-row bad' : 'totals-row'}><span>{t.name}</span>
                {(['right', 'n'] as const).map((k) => <input key={k} className="input num" inputMode="numeric" aria-label={`${t.name}, ${k === 'n' ? 'total' : 'right'}`} value={rows[t.id]?.[k] ?? ''} onChange={(e) => put(t.id, k, e.target.value)} />)}
              </div>
            ))}</fieldset>
        ))}</div>
        <div className="form-row">
          <Field label={soFar ? 'Totals as of' : 'Day'}><input className="input" type="date" required max={state.today} value={at} onChange={(e) => setAt(e.target.value)} /></Field>
          {!soFar && <Field label="Minutes in all, if you know"><input className="input num" inputMode="decimal" value={minutes} onChange={(e) => setMinutes(e.target.value)} /></Field>}
          <label className="tick"><input type="checkbox" checked={timed} onChange={(e) => setTimed(e.target.checked)} />On the clock</label>
        </div>
        {error !== undefined && <Problem error={error} />}
        <div className="actions"><Button type="submit" look="primary" disabled={busy || !ready.length || bad.length > 0}>{n && !soFar ? `Add ${count(n, 'answer')}` : 'Add'}</Button>{bad.length > 0 && <span className="muted small" role="status">Finish {scopeName(exam, bad[0]!)}: right, then total.</span>}</div>
      </form>
    </Sheet>
  );
}
