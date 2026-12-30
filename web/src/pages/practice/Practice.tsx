/* What to practice: each topic, how many new questions are left, their record, one button. */
import { page } from '../../here';
import './practice.css';
import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'wouter';
import { api, once } from '../../api/client';
import type { OpenSet, Practice as Data, WholeTest } from '../../api/types';
import { useApp, useScreen } from '../../shell/app-state';
import { Icon } from '../../shell/icons';
import { Button, LinkButton, Loaded, Page, Problem, Row, Segmented, useAct, useLoad } from '../../ui';
import { count, shortDay } from '../../ui/format';
import { smallSet } from '../home/ExamPicker';
import { official } from '../home/facts';
import { folds, pageOf, scoreOf, SIZES, TopicRows, useSize } from './parts';
import { StartNote, useStart, type Start } from './start';

export function Practice() {
  const { state } = useApp();
  useScreen({ line: 'Practice: topics and new questions left', label: 'Practice' });
  const data = useLoad(api.practice, state.profile?.exam), tests = useLoad(api.tests, state.profile?.exam);
  return <Loaded of={data}>{(d) => <Ready d={d} tests={tests.data?.tests} testsError={tests.error} reload={() => { data.reload(); tests.reload(); }} />}</Loaded>;
}

function Ready({ d, tests, testsError, reload }: { d: Data; tests?: WholeTest[]; testsError: unknown; reload: () => void }) {
  const s = useStart(), { exam } = useApp().state, essay = exam?.essay, small = exam && smallSet(exam);
  /* an outline has nothing to time or build from. A starting set, or one of their own, may or may not fill a full test: the offer says */
  const any = d.sections.some((x) => x.topics.some((t) => t.new || t.open || t.redo || t.again)), few = !!exam && (exam.status === 'outline' || exam.status === 'starter' || !!exam.own);
  const fit = d.sections.flatMap((x) => x.topics).filter((t) => t.new), rate = (t: (typeof fit)[number]) => t.right / t.answered;
  const chat = d.costs?.[0] ?? fit.filter((t) => t.answered).sort((a, b) => rate(a) - rate(b))[0] ?? fit[0];
  const [, go] = useLocation();
  const [size, setSize] = useSize(), n = Number(size);
  const [opened, setOpened] = useState<Set<string>>(() => { try { return new Set(JSON.parse(sessionStorage.getItem('practice.open') ?? '[]') as string[]); } catch { return new Set(); } });
  const keep = (v: Set<string>) => { setOpened(v); try { sessionStorage.setItem('practice.open', JSON.stringify([...v])); } catch { /* until the reload */ } };
  useEffect(() => { if (tests && location.hash === '#tests') document.getElementById('tests')?.scrollIntoView(); }, [tests]);
  const words = useLoad(() => api.words({ limit: 1 }), exam?.id), w = words.data?.counts, vocab = w ? w.due + w.new + w.learning + w.known : 0;
  const next = d.open[0], rest = d.open.slice(1);
  const fresh = d.sections.flatMap((x) => x.topics).reduce((k, t) => k + t.new, 0);
  return (
    <Page title="Practice">
      <div className="pr-head">
        {next ? <div className="actions"><Button look="primary" onClick={() => go(`/set/${next.id}`)}>Continue {next.title}</Button><span className="muted small num">{leftOf(next)}</span></div> : fresh ? <Button look="primary" disabled={s.busy} onClick={() => s.set({ intent: 'new', n: Math.min(n, fresh) })}>Start a mixed {Math.min(n, fresh)}</Button> : <div className="actions"><LinkButton to="/sources" look="primary">{any ? 'Get free questions' : 'See official practice'}</LinkButton>{any && <span className="muted small">No new ones on this computer.</span>}</div>}
        {any && <div className="actions"><span className="muted small">Questions in a set</span><Segmented label="Questions in a set" value={size} options={SIZES} onChange={setSize} /></div>}
      </div>
      {small && <p className="muted">{small}</p>}
      <StartNote s={s} />
      {rest.length > 0 && <ul className="rows">{rest.map((o) => <Row key={o.id} title={o.title} meta={leftOf(o)}><Button onClick={() => go(`/set/${o.id}`)}>Continue</Button></Row>)}</ul>}
      {!!d.costs?.length && <p className="pr-costs num">At your rate so far, a test would cost you most here: {d.costs.map((c, i) => <span key={c.scope}>{i > 0 && ', '}<Link href={pageOf(c.scope)}>{c.name}</Link> {c.misses < 1.5 ? 1 : Math.round(c.misses)}</span>)}</p>}
      <div className="ways pr-ways">
        {d.under && <button type="button" className="way" disabled={s.busy} onClick={() => s.set({ intent: 'new', scope: d.under!.scope, n: d.under!.n })}><Icon name="back" /><b>Go back to {d.under.name}</b><small className="num">{d.under.over_name} builds on it, and you missed {d.under.missed} of your last {d.under.tried} there. {count(d.under.n, 'question')}</small></button>}
        {d.learn && <button type="button" className="way" disabled={s.busy} onClick={() => s.lesson(d.learn!.scope)}><Icon name="sources" /><b>Learn {d.learn.name}</b><small className="num">Guided lesson. You missed {d.learn.missed} of {d.learn.tried} {d.learn.where === d.learn.name ? 'here' : `in ${d.learn.where}`} lately</small></button>}
        {!page && chat && <button type="button" className="way" disabled={s.busy} onClick={() => s.talk(chat.scope)}><Icon name="chat" /><b>Talk it through</b><small>One question on {chat.name}. The tutor asks, you explain</small></button>}
        {any && <Link className="way" href="/practice/build"><Icon name="settings" /><b>Build your own set</b><small>Any topics, level or misses, timed or not</small></Link>}
        {!!d.sims?.left && d.sims.next && <button type="button" className="way" disabled={s.busy} onClick={() => s.set({ intent: 'pick', ids: [d.sims!.next!], n: 1 })}><Icon name="file" /><b>One simulation</b><small className="num">{d.sims.left} new, easiest first. Each row counts</small></button>}
        {d.cards.total > 0 && <Link className="way" href="/study/cards"><Icon name="file" /><b>Cards</b><small className="num">{d.cards.due ? `${d.cards.due} due, ` : ''}{d.cards.new} new. Rules, patterns and traps</small></Link>}
        {vocab > 0 && w && <Link className="way" href="/words"><Icon name="words" /><b>{exam?.id === 'gre' ? 'Vocabulary' : 'Your cards'}</b><small className="num">{w.due ? `${w.due} due, ` : ''}{w.new.toLocaleString('en-US')} new{exam?.id === 'gre' && ' words'}</small></Link>}
        {(exam?.status !== 'outline' || !!tests?.length) && <a className="way" href="#tests" onClick={(e) => { e.preventDefault(); document.getElementById('tests')?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }}><Icon name="progress" /><b>Full tests</b><small>Every section, on the clock</small></a>}
      </div>
      {d.sections.map((sec) => {
        const all = folds(sec.topics, d.groups), every = all.length > 0 && all.every((x) => opened.has(x));
        return (
          <section key={sec.id} aria-labelledby={`s-${sec.id}`}>
            <div className="pr-sec"><h2 id={`s-${sec.id}`}><Link href={pageOf(sec.id)}>{sec.name}</Link></h2><div className="actions">
              {all.length > 0 && <Button look="ghost" onClick={() => { const v = new Set(opened); for (const x of all) every ? v.delete(x) : v.add(x); keep(v); }}>{every ? 'Close all' : 'Open all'}</Button>}
              <LinkButton look="ghost" to={pageOf(sec.id)}>See all</LinkButton>
              {d.unplaced?.includes(sec.id) && <Button look="ghost" disabled={s.busy} onClick={() => s.set({ intent: 'level', scope: sec.id, n: 5 })}>Check your level, 5 questions</Button>}
              {sec.topics.some((t) => t.new || t.open) && <Button disabled={s.busy} onClick={() => s.section({ section: sec.id })}>Timed section</Button>}
            </div></div>
            <TopicRows groups={d.groups} of={sec.id} topics={sec.topics} label={sec.name} opened={opened} onOpen={(x) => { const v = new Set(opened); v.has(x) ? v.delete(x) : v.add(x); keep(v); }} />
          </section>
        );
      })}
      {essay && <section aria-labelledby="s-essay"><div className="pr-sec"><h2 id="s-essay">{essay.name}</h2></div><ul className="rows"><Row title="One essay" meta={`${essay.minutes} min on the test. Not practiced here. Topics and scored samples are free from the publisher`}><LinkButton to={essay.url}>Open</LinkButton></Row></ul></section>}
      <section id="tests" aria-labelledby="s-tests">
        <div className="pr-sec"><h2 id="s-tests">Full tests</h2><LinkButton look="ghost" to="/sources">{official(exam).all}</LinkButton></div>
        {testsError !== undefined && <Problem error={testsError} />}
        <ul className="rows">{tests?.map((t) => <TestRow key={t.id} t={t} s={s} only={tests.length === 1} onGone={reload} />)}{exam?.status !== 'outline' && <OwnTest key={`${exam?.id}${tests?.length}`} few={few && !tests?.length} onMade={reload} />}</ul>
        {exam?.status === 'outline' && !tests?.length && <p className="muted">There are not enough questions here for a full one.</p>}
      </section>
    </Page>
  );
}
const leftOf = (o: OpenSet) => `${o.left} of ${o.total} left${o.timed ? ', timed' : ''}`;

/** A whole test from questions never met. They leave the topics above until it is taken. */
function OwnTest({ few, onMade }: { few: boolean; onMade: () => void }) {
  const offer = useLoad(api.testOffer), { run, busy, error } = useAct(), id = useRef(once());
  const o = offer.data;
  if (!o) return null;
  const gap = o.short[0];
  if (gap && few) return <li className="muted">There are not enough questions here for a full one.</li>;
  return (
    <Row title="Build a full test" meta={gap ? `Needs ${gap.need} new ${gap.name} questions with every passage whole, and ${gap.left} are left. An official test is the way now` : `${count(o.sections, 'section')}, ${o.questions} questions, ${Math.floor(o.minutes / 60)} h ${o.minutes % 60} min${o.breaks?.length ? `, with a break after section ${o.breaks.map((b) => `${b.after} (${b.minutes} min)`).join(' and ')}` : ''}. ${o.says ? `${o.says} ` : ''}All new. No score, because these are not official`}>
      {gap ? <LinkButton to="/sources">Get one</LinkButton> : <Button disabled={busy} onClick={() => run(async () => { await api.buildTest(id.current); onMade(); })}>Build it</Button>}
      {error !== undefined && <Problem error={error} />}
    </Row>
  );
}

/** One published test: its score when it is all done, and a button for each section. */
function TestRow({ t, s, only, onGone }: { t: WholeTest; s: Start; only: boolean; onGone: () => void }) {
  const [open, setOpen] = useState(only);
  const done = t.sections.filter((x) => x.right !== null).length, now = t.sections.find((x) => x.open), next = t.sections.find((x) => !x.taken_at), [, go] = useLocation(), score = t.score;
  const take = (x: WholeTest['sections'][number]) => s.section({ section: x.section, test_id: t.id, test_section: x.id });
  return (
    <li>
      <div className="pr-row">
        <button type="button" className="pr-name" aria-expanded={open} onClick={() => setOpen(!open)}>{t.name}<Icon name="down" /></button>
        <div className="pr-record num"><span>{score?.total ? scoreOf(score) : now ? `${now.name} under way` : done ? `${done} of ${t.sections.length} sections done` : t.ours ? 'Not official, so no score' : 'Not taken yet'}</span></div>
        <span className="pr-new num">{count(t.sections.length, 'section')}</span>
        {now ? <Button look="primary" onClick={() => go(`/set/${now.open}`)}>Continue</Button> : next ? <Button disabled={s.busy} aria-label={`Take ${next.name}, ${t.name}`} onClick={() => take(next)}>{done ? 'Next' : 'Take it'}</Button> : <Button onClick={() => setOpen(!open)}>{open ? 'Close' : 'Open'}</Button>}
      </div>
      {open && <div className="pr-open"><ul>{t.sections.map((x) => (
        <li key={x.id} className="pr-sub"><div className="pr-row">
          <span className="pr-name">{x.name}</span>
          <div className="pr-record num"><span>{x.open ? 'Under way' : x.taken_at && x.right === null ? 'Not finished' : x.taken_at ? `${x.unscored ? 'Unscored. ' : ''}${x.sims ? `${x.sims.right} of ${x.sims.of} rows` : `${x.right} of ${x.questions}`} right, ${shortDay(x.taken_at)}${x.again ? `. Retake: ${x.again.right} right, ${shortDay(x.again.at)}` : ''}` : count(x.questions, 'question')}</span></div>
          <span className="pr-new num">{x.minutes} min</span>
          {x.open ? <Button onClick={() => go(`/set/${x.open}`)}>Continue</Button> : <Button disabled={s.busy} onClick={() => take(x)}>{x.taken_at ? 'Again' : 'Take it'}</Button>}
        </div></li>
      ))}</ul>{t.ours && !done && !now && <Button look="ghost" onClick={() => { void api.dropTest(t.id).then(onGone, onGone); }}>Put these questions back</Button>}</div>}
    </li>
  );
}
