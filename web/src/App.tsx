import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { Redirect, Route, Switch, useLocation } from 'wouter';
import { api } from './api/client';
import type { State } from './api/types';
import { About } from './pages/home/About';
import { AddExamPage } from './pages/home/AddExamPage';
import { FirstRun } from './pages/home/FirstRun';
import { Today } from './pages/home/Today';
import { AppState } from './shell/app-state';
import { Shell } from './shell/Shell';
import { LinkButton, Loaded, Page, useLoad } from './ui';
import { Boundary } from './ui/Boundary';

// Today opens at once; the rest loads when first visited.
const Progress = lazy(() => import('./pages/home/Progress').then((m) => ({ default: m.Progress })));
const Sources = lazy(() => import('./pages/home/Sources').then((m) => ({ default: m.Sources })));
const Settings = lazy(() => import('./pages/home/Settings').then((m) => ({ default: m.Settings })));
const Practice = lazy(() => import('./pages/practice/Practice').then((m) => ({ default: m.Practice })));
const Topic = lazy(() => import('./pages/practice/Topic').then((m) => ({ default: m.TopicPage })));
const Group = lazy(() => import('./pages/practice/Topic').then((m) => ({ default: m.GroupPage })));
const Build = lazy(() => import('./pages/practice/Build').then((m) => ({ default: m.Build })));
const StudyCards = lazy(() => import('./pages/practice/StudyCards').then((m) => ({ default: m.StudyCards })));
const Spot = lazy(() => import('./pages/practice/Spot').then((m) => ({ default: m.Spot })));
const Player = lazy(() => import('./pages/practice/Player').then((m) => ({ default: m.Player })));
const Result = lazy(() => import('./pages/practice/Result').then((m) => ({ default: m.Result })));
const Review = lazy(() => import('./pages/practice/Review').then((m) => ({ default: m.Review })));
const Question = lazy(() => import('./pages/practice/Review').then((m) => ({ default: m.Question })));
const Words = lazy(() => import('./pages/practice/Words').then((m) => ({ default: m.Words })));

/** A link with `?look=sie` opens on that exam's made-up student. Their own record stays as it is. */
async function start(): Promise<State> {
  const q = new URLSearchParams(location.search), exam = q.get('look');
  if (!exam) return api.state();
  q.delete('look');
  history.replaceState(null, '', location.pathname + (q.size ? `?${q}` : ''));
  return api.sample(true, exam).catch(() => api.state());
}

export function App() {
  const first = useLoad(start);
  return <Loaded of={first}>{(s) => <Ready first={s} />}</Loaded>;
}

function Ready({ first }: { first: State }) {
  const [state, setState] = useState(first);
  const [at] = useLocation();
  const { theme } = state.settings;
  useEffect(() => {
    if (theme === 'system') { delete document.documentElement.dataset.theme; localStorage.setItem('theme', 'system'); }
    else { document.documentElement.dataset.theme = theme; localStorage.setItem('theme', theme); }      // theme.js reads it before first paint
  }, [theme]);
  // Setup has just ended, or the made-up student has just left: say where they are now.
  const set = !!state.profile, was = useRef(set);
  useEffect(() => { if (was.current !== set) document.getElementById('main')?.focus({ preventScroll: true }); was.current = set; }, [set]);
  if (!state.profile) return <AppState state={state} setState={setState}><Shell bare><FirstRun /></Shell></AppState>;
  return (
    <AppState state={state} setState={setState}>
      <Shell>
        <Boundary at={at}><Suspense fallback={<div className="wait" role="status">Loading</div>}>
          <Switch>
            <Route path="/"><Today /></Route>
            <Route path="/practice"><Practice /></Route>
            <Route path="/practice/build"><Build /></Route>
            <Route path="/practice/in/:of/:name">{(p) => <Group key={`${p.of}/${p.name}`} of={p.of} name={p.name} />}</Route>
            <Route path="/practice/:topic">{(p) => <Topic key={p.topic} scope={p.topic} />}</Route>
            <Route path="/practice/:topic/:sub">{(p) => <Topic key={`${p.topic}.${p.sub}`} scope={`${p.topic}.${p.sub}`} />}</Route>
            <Route path="/study/cards"><StudyCards /></Route>
            <Route path="/study/spot/:scope">{(p) => <Spot key={p.scope} scope={p.scope} />}</Route>
            <Route path="/set/:id">{(p) => <Player key={p.id} id={p.id} />}</Route>
            <Route path="/set/:id/result">{(p) => <Result key={p.id} id={p.id} />}</Route>
            <Route path="/review"><Review /></Route>
            <Route path="/review/:id">{(p) => <Review id={p.id} />}</Route>
            <Route path="/question/:id">{(p) => <Question key={p.id} id={p.id} />}</Route>
            <Route path="/words"><Words /></Route>
            <Route path="/progress"><Progress /></Route>
            <Route path="/sources"><Sources /></Route>
            <Route path="/settings"><Settings /></Route>
            <Route path="/about"><About /></Route>
            <Route path="/exams/add"><AddExamPage /></Route>
            <Route path="/welcome"><Redirect to="/" /></Route>
            <Route><Page title="Nothing here" lede="That page has moved or never was."><LinkButton to="/">Go to Today</LinkButton></Page></Route>
          </Switch>
        </Suspense></Boundary>
      </Shell>
    </AppState>
  );
}
