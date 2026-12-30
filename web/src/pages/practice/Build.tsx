/* A set of your own: any topics, any level, new ones or misses, on the clock or not. The number on the button is what it deals. */
import './practice.css';
import { useState } from 'react';
import { Link, useSearch } from 'wouter';
import { api } from '../../api/client';
import type { BuildSet, Practice, Topic } from '../../api/types';
import { useApp, useScreen } from '../../shell/app-state';
import { Button, Fold, Loaded, Page, Problem, Segmented, useLoad } from '../../ui';
import { count } from '../../ui/format';
import { StartNote, useStart } from './start';

export function Build() {
  const data = useLoad(api.practice);
  return <Loaded of={data}>{(d) => <Ready d={d} />}</Loaded>;
}
const LEVELS = [{ id: 1, name: 'Easy' }, { id: 2, name: 'Medium' }, { id: 3, name: 'Hard' }, { id: 4, name: 'Hardest' }];
function Ready({ d }: { d: Practice }) {
  const from = new URLSearchParams(useSearch()).get('scope'), s = useStart(), { exam } = useApp().state;
  const expand = (x: string | null) => (!x ? [] : d.sections.find((q) => q.id === x)?.topics.map((t) => t.scope) ?? [x]);
  const [on, setOn] = useState<Set<string>>(() => new Set(expand(from))), [levels, setLevels] = useState<number[]>([]);
  const [intent, setIntent] = useState<BuildSet['intent']>('new'), [timed, setTimed] = useState<'no' | 'yes'>('no'), [n, setN] = useState('10');
  const want = { scopes: [...on].sort(), levels: [...levels].sort(), intent, timed: timed === 'yes' };
  const key = JSON.stringify([want, n]), got = useLoad(() => api.buildCount({ ...want, n: Number(n) }).then((x) => ({ ...x, key })), key), old = got.data?.key !== key, have = got.data?.n ?? 0, deal = got.data?.deal ?? 0;
  useScreen({ line: `Building a set: ${on.size || 'all'} topics, ${have} questions fit`, label: 'Build a set' });
  /* a topic stands for all its kinds, so picking one kind takes the topic off and the other way round */
  const flip = (t: Topic, kid?: Topic) => {
    const v = new Set(on);
    if (!kid) { const was = v.has(t.scope); t.children.forEach((c) => v.delete(c.scope)); was ? v.delete(t.scope) : v.add(t.scope); }
    else if (v.has(t.scope)) { v.delete(t.scope); t.children.forEach((c) => c !== kid && v.add(c.scope)); }
    else { v.has(kid.scope) ? v.delete(kid.scope) : v.add(kid.scope); if (t.children.every((c) => v.has(c.scope))) { t.children.forEach((c) => v.delete(c.scope)); v.add(t.scope); } }
    setOn(v);
  };
  const num = (t: Topic) => (got.data ? got.data.by[t.scope] ?? 0 : '');       // what fits the level and the kind picked above
  const secs = timed === 'yes' && exam ? exam.sections.filter((x) => !on.size || [...on].some((o) => d.sections.find((q) => q.id === x.id)?.topics.some((t) => o === t.scope || o.startsWith(`${t.scope}.`)))) : [];
  const per = secs.length ? secs.reduce((a, x) => a + x.seconds_per_question, 0) / secs.length : 0;
  return (
    <Page title="Build a set" above={<nav className="crumbs" aria-label="Where this is"><Link href="/practice">Practice</Link></nav>}>
      <div className="tk">
        <div className="bd">
          <div className="bd-line"><span>Which</span><Segmented label="Which questions" value={intent} options={[{ id: 'new', name: 'New' }, { id: 'redo', name: 'Misses to redo' }, { id: 'again', name: 'Done before' }]} onChange={setIntent} /></div>
          <div className="bd-line"><span>Level</span><div className="seg" role="group" aria-label="Level"><button type="button" aria-pressed={!levels.length} onClick={() => setLevels([])}>Any</button>{LEVELS.map((l) => <button key={l.id} type="button" aria-pressed={levels.includes(l.id)} onClick={() => setLevels(levels.includes(l.id) ? levels.filter((x) => x !== l.id) : [...levels, l.id])}>{l.name}</button>)}</div></div>
          <div className="bd-line"><span>How many</span><Segmented label="How many" value={n} options={['5', '10', '20', '40'].map((x) => ({ id: x, name: x }))} onChange={setN} /></div>
          <div className="bd-line"><span>Clock</span><Segmented label="Clock" value={timed} options={[{ id: 'no', name: 'No clock' }, { id: 'yes', name: 'At the pace of the test' }]} onChange={setTimed} /></div>
        </div>
      </div>
      <div className="bd-go"><Button look="primary" disabled={s.busy || old || !deal} onClick={() => s.build({ ...want, n: Number(n) })}>{deal ? `Start ${deal}` : got.data ? 'Nothing fits' : 'Counting'}</Button><span className="muted small num">{on.size ? `${count(have, 'question')} fit` : `${count(have, 'question')} fit, from every topic`}{per && deal ? `. About ${Math.max(1, Math.round((per * deal) / 60))} min` : ''}</span>{on.size > 0 && <Button look="ghost" onClick={() => setOn(new Set())}>Clear topics</Button>}</div>
      {got.error !== undefined && <Problem error={got.error} retry={got.reload} />}
      <StartNote s={s} />
      {d.sections.map((sec) => <section key={sec.id}><div className="pr-sec"><h2>{sec.name}</h2></div><ul className="rows bd-list">{sec.topics.map((t) => {
        const some = t.children.some((c) => on.has(c.scope));
        return <li key={t.scope}><label className="bd-pick"><input type="checkbox" checked={on.has(t.scope)} ref={(e) => { if (e) e.indeterminate = some && !on.has(t.scope); }} onChange={() => flip(t)} /><span>{t.name}</span><small className="num">{num(t)}</small></label>
          {t.children.length > 0 && <Fold title={some ? `${t.children.filter((c) => on.has(c.scope)).length} of ${t.children.length} kinds` : 'Pick kinds'} open={some}>{t.children.map((c) => <label key={c.scope} className="bd-pick bd-kid"><input type="checkbox" checked={on.has(t.scope) || on.has(c.scope)} onChange={() => flip(t, c)} /><span>{c.name}</span><small className="num">{num(c)}</small></label>)}</Fold>}</li>;
      })}</ul></section>)}
    </Page>
  );
}
