/* Every way a set begins: new questions, a redo, a timed section, freshly made ones. One tap makes one request, and a retry repeats it. */
import { page } from '../../here';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useLocation } from 'wouter';
import { api, finish, once } from '../../api/client';
import type { BuildSet, Job, NextStep, PracticeSet, Scope, StartSection, StartSet } from '../../api/types';
import { useApp } from '../../shell/app-state';
import { Button, LinkButton, Problem, Sheet, useAct } from '../../ui';
import { official } from '../home/facts';

/** The tutor asks instead of telling. Before an answer it hints; after a miss it finds out what they were thinking. */
export const TALK = 'Walk me through this question by asking, one short question at a time. First ask what I think it is testing. Wait for my answer each time, and do not give the answer away.';
export const TALK_MISS = 'I missed this one. Help me see why by asking, one short question at a time. First ask what made me pick my answer, and wait. Do not explain it until I have tried. At the end, have me say in my own words what to do next time, then give me one like it.';

type Ask = Omit<StartSet, 'request'>;
export function useStart() {
  const [, go] = useLocation();
  const { askTutor, state } = useApp();
  const { run, busy, error } = useAct();
  const [key, setKey] = useState('');
  const [note, setNote] = useState<string | null>(null);
  const [empty, setEmpty] = useState<PracticeSet | null>(null);
  const tap = useRef({ key: '', request: '' });
  const request = (k: string) => { if (tap.current.key !== k) tap.current = { key: k, request: once() }; return tap.current.request; };
  const act = (k: string, work: (request: string) => Promise<unknown>) => run(async () => {
    setKey(k); setNote(null); setEmpty(null);
    await work(request(k));
    tap.current.key = '';
  });
  const open = (s: PracticeSet) => { if (s.cards.length) go(`/set/${s.id}`); else setEmpty(s); };
  const wait = <R,>(j: Job) => finish<R>(j.job, (s) => setNote(s.note ?? 'Making them now'));
  const set = (b: Ask, talk?: string) => act(JSON.stringify(b), async (r) => { const s = await api.startSet({ ...b, request: r }); open(s); if (talk && s.cards.length) askTutor(talk, s.id); });
  const section = (b: Omit<StartSection, 'request'>) => act(JSON.stringify(b), async (r) => open(await api.newSection({ ...b, request: r })));
  const make = (scope: Scope, n: number) => act(`make:${scope}`, async (r) => {
    const { made } = await wait<{ made: number }>(await api.make({ scope, n, request: r }));
    open(await api.startSet({ intent: 'new', scope, n: made || n, request: once() }));
  });
  const lesson = (scope: Scope) => act(`lesson:${scope}`, async (r) => open(await api.lesson({ scope, request: r })));
  const build = (b: BuildSet) => act(`build:${JSON.stringify(b)}`, async (r) => open(await api.build({ ...b, request: r })));
  /** The tutor walks through a new one, or one already done when none are new. It waits for a try before it helps, and help is counted as help. */
  const talk = (scope: Scope) => act(`talk:${scope}`, async (r) => {
    let got = await api.startSet({ intent: 'new', scope, n: 1, request: r });
    if (!got.cards.length) got = await api.startSet({ intent: 'again', scope, n: 1, request: once() });
    open(got);
    if (got.cards.length) askTutor(TALK, got.id);
  });
  const like = (question: string) => act(`like:${question}`, async (r) => {
    const got = await api.like(question, r);
    if ('set' in got) open(got.set); else go(`/set/${(await wait<{ set_id: string }>(got)).set_id}`);
  });
  /** The tutor writes some. They are unchecked and stay out of the record, and the card says so. */
  const write = (scope: Scope) => askTutor(`Write me 5 new ${state.exam?.types.find((t) => t.id === scope || t.subtypes?.some((x) => x.id === scope))?.name ?? ''} questions, one card at a time.`.replace('  ', ' '));
  const step = (s: NextStep) => (s.do === 'make' ? make(s.scope, s.n ?? 5) : s.do === 'open_test' ? go('/practice#tests') : s.do === 'source' ? go('/sources') : s.do === 'tutor' ? write(s.scope) : set({ intent: s.do, scope: s.scope, n: Math.min(s.n ?? 10, 10) }));
  return { set, talk, section, lesson, build, make, like, step, write, busy, key, note: busy ? note : null, error, empty, close: () => setEmpty(null) };
}
export type Start = ReturnType<typeof useStart>;

/** What to say under the buttons: a job's progress, a failure, or that nothing was left. Goes once on a page. */
export function StartNote({ s }: { s: Start }) {
  const { exam } = useApp().state;
  const said = useRef<HTMLDivElement>(null), shown = s.error !== undefined && !s.busy;
  useEffect(() => { if (shown) said.current?.scrollIntoView({ block: 'center' }); }, [shown, s.error]);      // the button may be far down the page
  return (
    <>
      {s.note && <p className="muted small" role="status">{s.note}</p>}
      {shown && <div ref={said}><Problem error={s.error} /></div>}
      {s.empty && (
        <Sheet title={s.empty.intent === 'test' ? 'Not enough new questions for a section' : `No new questions left in ${s.empty.title}`} onClose={s.close}>
          <p className="muted">{s.empty.intent === 'test' ? `It takes ${s.empty.short} you have not seen.` : 'You have seen them all. Nothing is repeated unless you ask for it.'}</p>
          <Steps steps={s.empty.next} s={s} first>{!elsewhere(s.empty.next) && <LinkButton to="/sources" look={s.empty.next.length ? 'quiet' : 'primary'}>{official(exam).all}</LinkButton>}</Steps>
        </Sheet>
      )}
    </>
  );
}
/** Is a way to official questions already among them? */
export const elsewhere = (steps: NextStep[]): boolean => steps.some((x) => x.do === 'open_test' || x.do === 'source');
export function Steps({ steps, s, first, children }: { steps: NextStep[]; s: Start; first?: boolean; children?: ReactNode }) {
  return <div className="actions">{steps.filter((x) => !page || x.do !== 'tutor').map((x, i) => <Button key={`${x.do}${x.scope}`} look={first && !i ? 'primary' : 'quiet'} disabled={s.busy} onClick={() => s.step(x)}>{x.label}</Button>)}{children}</div>;
}
