/* After an answer is checked: what it turned on, the trap, the whole reasoning, and where the key came from. */
import { page } from '../../here';
import { useEffect, useRef, useState } from 'react';
import { api } from '../../api/client';
import type { Card, Question, Reveal } from '../../api/types';
import { useApp } from '../../shell/app-state';
import { Button, Problem, useAct } from '../../ui';
import { shortDay } from '../../ui/format';
import { Rich } from '../../ui/Rich';
import { say } from './given';
import { StartNote, useStart } from './start';

/** "Right.", "Missed. The answer is C." */
export function verdict(q: Question, c: Pick<Card, 'correct' | 'reveal' | 'given' | 'parts'>): string {
  if (!c.reveal) return '';
  if (q.response.kind === 'text') return 'Not graded. Compare it with the one below.';
  const k = c.reveal.key, key = say(q, k), many = (Array.isArray(k) && k.length > 1) || (q.response.kind === 'blanks' && q.response.slots.length > 1);
  if (c.correct) return 'Right.';
  if (q.response.kind === 'form' && c.given !== null && c.parts) { const r = Object.values(c.parts); return `${r.filter(Boolean).length} of ${r.length} rows right. The rest are marked.`; }
  if (q.response.kind === 'grid' || q.response.kind === 'form') return c.given === null ? 'The answer is marked.' : 'Missed. The answer is marked.';
  return `${c.given === null ? '' : 'Missed. '}The answer${many ? 's are' : ' is'} ${key}.`;
}

/** `mine`: the choice they picked and missed with. Why that one is wrong comes before the rest. */
export function Explain({ q, reveal, mine, missId, cause, onAsk, onTalk }: { q: Question; reveal: Reveal; mine?: unknown; missId?: string | null; cause?: string | null; onAsk?: () => void; onTalk?: () => void }) {
  const e = reveal.explanation, start = useStart();
  const why = typeof mine === 'string' && mine !== reveal.key ? e.per_choice?.[mine] : undefined;
  const others = Object.entries(e.per_choice ?? {}).filter(([k]) => !why || k !== mine);
  return (
    <div className="explain">
      {onTalk && missId && <div className="actions ex-talk"><Button onClick={onTalk}>Talk it through</Button><span className="muted small">See if you can find it yourself before you read why.</span></div>}
      <dl>
        {e.key_step && <div><dt>Key step</dt><dd><Rich text={e.key_step} /></dd></div>}
        {why && <div><dt>Why not {String(mine)}</dt><dd><Rich text={why} /></dd></div>}
        {e.trap && e.trap !== why && <div><dt>The trap</dt><dd><Rich text={e.trap} /></dd></div>}
        {e.full && <div><dt>In full</dt><dd><Rich text={e.full} /></dd></div>}
        {others.length > 0 && <div><dt>{why ? 'Other choices' : 'Choices'}</dt><dd className="others">{others.map(([k, v]) => <div key={k}><b>{k}</b><Rich text={v} /></div>)}</dd></div>}
        {!!e.refs?.length && <div><dt>Look it up</dt><dd>{e.refs.map((r) => <div key={r.url + r.name}><a href={r.url} target="_blank" rel="noreferrer">{r.name}</a> <span className="muted small">read {shortDay(r.read)}</span></div>)}</dd></div>}
      </dl>
      {missId && <Why id={missId} section={q.section} cause={cause} />}
      <div className="actions">
        {!page && onAsk && <Button onClick={onAsk}>Ask about this</Button>}
        <Button disabled={start.busy} onClick={() => start.like(q.id)}>One like this</Button>
      </div>
      <StartNote s={start} />
      <p className="muted small">{q.source.rule_year && `${q.source.rule_year} rules. `}{q.source.origin === 'generated' ? (q.source.name.startsWith('Made by your AI') ? `${q.source.name}. ` : 'Made on this computer. ') : q.source.origin === 'official' ? `${q.source.name}${q.source.ref ? `, ${q.source.ref}` : ''}. ` : ''}{reveal.key_origin.detail && `Key: ${reveal.key_origin.detail}`}</p>
    </div>
  );
}

/** Why it was missed, in the exam's own list of causes. Saved as soon as it is picked. */
export function Why({ id, section, cause, onSaved }: { id: string; section: string; cause?: string | null; onSaved?: () => void }) {
  const { state } = useApp();
  const [now, setNow] = useState(cause ?? '');
  const touched = useRef(cause !== undefined);
  useEffect(() => { if (!touched.current) api.miss(id).then(({ miss }) => { if (!touched.current) setNow(miss.cause ?? ''); }, () => {}); }, [id]);      // coming back to it: what they said before
  const { run, error } = useAct();
  const list = state.exam?.causes.filter((c) => !c.sections.length || c.sections.includes(section)) ?? [];
  const save = (v: string) => { touched.current = true; const was = now; setNow(v); void run(async () => { try { await api.saveMiss(id, { cause: v || null }); onSaved?.(); } catch (e) { setNow(was); throw e; } }); };
  const about = list.find((c) => c.id === now)?.description;
  return (
    <div className="why">
      <label className="field"><span>Why did you miss it?</span>
        <select className="input" value={now} onChange={(e) => save(e.target.value)}>
          <option value="">Not looked at yet</option>
          {list.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          <option value="unsure">Cannot tell</option>
        </select>
      </label>
      {about && <p className="muted small">{about}</p>}
      {error !== undefined && <Problem error={error} />}
    </div>
  );
}
