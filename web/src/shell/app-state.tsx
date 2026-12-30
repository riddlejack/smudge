/* What every page can ask for: who is studying what, what is on screen, and the way into the tutor. */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { State } from '../api/types';

export interface Screen {
  /** One plain line the tutor is told: "Question 14 of 20, GRE Algebra, not answered yet". */
  line: string;
  /** Short form shown to the person: "Question 14". */
  label: string;
  question_id?: string;
  /** Set once its answer is showing. The tutor then offers to explain, not to hint. */
  checked?: 'right' | 'wrong';
  set_id?: string;
  pos?: number;
  /** Why the tutor is off here: "Off during a timed section". */
  chat_off?: string;
  /** Hide the sidebar and the tab bar: a timed section. */
  bare?: boolean;
}
/** A page asked for the tutor. `n` goes up each time, so the same words twice still count. `set`: hold the words until this set is on screen, so the tutor sees its question. */
export interface Ask { n: number; text?: string; set?: string }

interface AppValue {
  state: State;
  setState: (s: State) => void;
  screen: Screen;
  setScreen: (s: Screen) => void;
  ask: Ask;
  askTutor: (text?: string, set?: string) => void;
  /** The "Something wrong?" sheet. Undefined when closed. */
  report: Report | undefined;
  setReport: (r: Report | undefined) => void;
}
export interface Report { question_id?: string }
const Ctx = createContext<AppValue | null>(null);
const NOWHERE: Screen = { line: '', label: '' };

export function AppState({ state, setState, children }: { state: State; setState: (s: State) => void; children: ReactNode }) {
  const [screen, setScreen] = useState(NOWHERE);
  const [ask, setAsk] = useState<Ask>({ n: 0 });
  const askTutor = useCallback((text?: string, set?: string) => setAsk((a) => ({ n: a.n + 1, text, set })), []);
  const [report, setReport] = useState<Report>();
  const value = useMemo(() => ({ state, setState, screen, setScreen, ask, askTutor, report, setReport }), [state, setState, screen, ask, askTutor, report]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
export function useApp(): AppValue {
  const v = useContext(Ctx);
  if (!v) throw new Error('useApp outside AppState');
  return v;
}
/** Say what is on screen. Call it once in each page; leaving the page clears it. */
export function useScreen(s: Screen): void {
  const { setScreen } = useApp();
  const key = JSON.stringify(s);
  const last = useRef(s);
  last.current = s;
  useEffect(() => { setScreen(last.current); return () => setScreen(NOWHERE); }, [key, setScreen]);
}
/** const ask = useAsk(); ask() opens the tutor, ask('Why is B wrong?') also sends that. */
export const useAsk = () => useApp().askTutor;
/** const report = useReport(); report({ question_id }) opens "Something wrong with this question?". */
export const useReport = () => useApp().setReport;
