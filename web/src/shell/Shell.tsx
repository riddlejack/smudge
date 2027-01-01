import { MineBar } from './Mine';
import { page } from '../here';
import './shell.css';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Link, useLocation } from 'wouter';
import { api } from '../api/client';
import brand from '../brand';
import { Dock } from '../chat/Dock';
import { SwitchExam } from '../pages/home/SwitchExam';
import { Button, Sheet, useAct } from '../ui';
import { count } from '../ui/format';
import { useApp } from './app-state';
import { ReportSheet } from './Report';
import { Icon, type IconName } from './icons';

interface NavLink { to: string; name: string; icon: IconName; cards?: boolean; tab?: boolean }
/** `tab`: in the bar at the bottom of a phone. The others are behind its menu. */
const LINKS: NavLink[] = [
  { to: '/', name: 'Today', icon: 'today', tab: true },
  { to: '/practice', name: 'Practice', icon: 'practice', tab: true },
  { to: '/words', name: 'Cards', icon: 'words', cards: true },
  { to: '/review', name: 'Review', icon: 'review', tab: true },
  { to: '/progress', name: 'Progress', icon: 'progress', tab: true },
  { to: '/sources', name: 'Sources', icon: 'sources' },
];
const SETTINGS: NavLink = { to: '/settings', name: 'Settings', icon: 'settings' };

/** Sidebar, page, tutor. On a phone: a line on top, tabs at the bottom. `bare` is first run: the page alone. */
export function Shell({ children, bare }: { children: ReactNode; bare?: boolean }) {
  const [at] = useLocation();
  const { state, screen, askTutor, report, setReport } = useApp();
  const [menu, setMenu] = useState(false), [exams, setExams] = useState(false);
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);
  useEffect(() => {
    setMenu(false);
    if (first.current) { first.current = false; return; }
    main.current?.focus({ preventScroll: true });
    main.current?.scrollTo(0, 0);
  }, [at]);
  const inSet = at.startsWith('/set/') && !at.endsWith('/result');      // from the first frame, before the player has loaded
  const alone = bare || !!screen.bare || inSet;
  const quiet = bare || !!screen.chat_off;
  useEffect(() => {
    if (quiet) return;
    const key = (e: KeyboardEvent) => {
      if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest('input, textarea, select, [contenteditable], dialog')) return;
      e.preventDefault(); askTutor();
    };
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, [quiet, askTutor]);

  const on = (to: string) => (to === '/' ? at === '/' : at === to || at.startsWith(`${to}/`) || (to === '/practice' && (at.startsWith('/set/') || at.startsWith('/study/'))));
  const item = (l: NavLink) => (
    <Link key={l.to} href={l.to} className="nav-item" aria-current={on(l.to) ? 'page' : undefined}><Icon name={l.icon} />{l.name}</Link>
  );
  const links = LINKS.filter((l) => !l.cards || !!state.exam?.cards || state.profile?.exam === 'gre').map((l) => (l.cards && state.profile?.exam === 'gre' ? { ...l, name: 'Words' } : l));
  const exam = state.exam && <><b>{state.exam.name}</b>{at !== '/' && state.days_left !== null && state.days_left >= 0 && <span className="num">{state.days_left === 0 ? 'today' : count(state.days_left, 'day')}</span>}<Icon name="down" /></>;
  useEffect(() => { if (page && !bare && sessionStorage.getItem('tutor-open')) { sessionStorage.removeItem('tutor-open'); askTutor(); } }, [bare]);      // just back from signing in to an AI
  const change = exam && (!page || state.exams.length > 1) && <button type="button" className="side-exam" aria-label={`${state.exam!.name}. Switch exam`} onClick={() => setExams(true)}>{exam}</button>;
  const wrong = <button type="button" className="nav-item" onClick={() => { setMenu(false); setReport({}); }}><Icon name="flag" />Something wrong?</button>;

  return (
    <div className={`shell${alone ? ' bare' : ''}`}>
      <a className="skip" href="#main">Skip to the page</a>
      {!alone && (
        <nav className="side" aria-label="Main">
          <Link href="/" className="side-brand"><img src="/mark.svg" alt="" width="26" height="26" />{brand.name}</Link>
          {<button type="button" className="side-ask" onClick={() => askTutor()}><Icon name="chat" />Ask the tutor<kbd>/</kbd></button>}
          {links.map(item)}
          <div className="side-end">
            {change}
            {wrong}
            {item(SETTINGS)}
          </div>
        </nav>
      )}
      <main id="main" ref={main} tabIndex={-1}>
        {!alone && (
          <header className="topline">
            <Link href="/" className="side-brand"><img src="/mark.svg" alt="" width="24" height="24" />{brand.name}</Link>
            {change}
            <button type="button" className="sheet-x" aria-label="Menu" onClick={() => setMenu(true)}><Icon name="menu" /></button>
          </header>
        )}
        {state.sample && !alone && <SampleLine />}
        {children}
      </main>
      {!bare && <Dock key={String(state.sample)} />}
      {!alone && (
        <nav className="tabs" aria-label="Main">
          {links.filter((l) => l.tab).map(item)}
          {<button type="button" className="nav-item" onClick={() => askTutor()}><Icon name="chat" />Tutor</button>}
        </nav>
      )}
      {menu && <Sheet title={brand.name} onClose={() => setMenu(false)}><div className="menu">{[...links.filter((l) => !l.tab), SETTINGS].map(item)}{wrong}</div></Sheet>}
      {exams && <SwitchExam onClose={() => setExams(false)} />}
      <MineBar />
      {report && <ReportSheet about={report} onClose={() => setReport(undefined)} />}
    </div>
  );
}

/** Never let made-up numbers pass for yours. */
function SampleLine() {
  const { state, setState } = useApp();
  const [, go] = useLocation();
  const { run, busy } = useAct();
  const all = state.exams.filter((e) => !e.own), at = state.profile?.exam;
  return (
    <div className="sample" role="note">
      {all.length > 1 && at
        ? <label>Made-up student: <select value={at} disabled={busy} onChange={(e) => { const id = e.target.value; void run(async () => { const s = await api.sample(true, id); go('/'); setState(s); }); }}>{all.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></label>
        : 'This is a made-up student.'}
      <Button disabled={busy} onClick={() => run(async () => { const s = await api.sample(false); go('/'); setState(s); })}>Use my own</Button>
    </div>
  );
}
