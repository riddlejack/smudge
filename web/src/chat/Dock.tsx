/* The tutor on the right of every page: chatkit's dock, told what is on screen, and our own question card. */
import '../chatkit/chatkit.css';
import './dock.css';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'wouter';
import { api } from '../api/client';
import { ChatDock, Figure, useChat, type Renderers } from '../chatkit';
import { useApp } from '../shell/app-state';
import { chatApi } from './api';
import { ChatQuestion } from './ChatQuestion';
import { Setup } from './Setup';

const LAST = 'tutor:last';
/** The set, or the question on its own, that the last question was asked from. */
const ABOUT = 'tutor.about';
const narrow = () => matchMedia('(max-width: 900px)').matches;

/** A card with no id is the kit's to draw. Without this it would ask us again, for ever. */
const NOTE = 'Written by the tutor, not checked. It does not count in your record.';
const PLAIN: Renderers = { figures: {}, questionNote: NOTE };
/** Links inside the app stay in this tab; the page changes and the chat stays. */
const renderers: Renderers = {
  figures: { question: ({ spec, title }) => (spec.question_id ? <ChatQuestion id={spec.question_id} /> : <Figure spec={spec} title={title} renderers={PLAIN} />) },
  link: (href, children) => (/^\/(?!\/|api\/)/.test(href) ? <Link href={href}>{children}</Link> : undefined),
};

export function Dock() {
  const { state, setState, ask, screen } = useApp();
  const kit = useChat(chatApi);
  // The model picked here is also the one that makes new questions, so the server is told.
  const chat = useMemo(() => ({ ...kit, setModel: (c: Parameters<typeof kit.setModel>[0]) => {
    kit.setModel(c);
    void api.settings({ provider: c.provider, model: c.model, effort: c.effort ?? null }).then(setState, () => {});
  } }), [kit, setState]);
  // A quiz card the tutor wrote is checked by the server, which then sends the card again with its key.
  const drawn = useMemo<Renderers>(() => ({ ...renderers, questionNote: NOTE, onQuestion: (id, choice) => { if (id) void kit.answer(id, choice); } }), [kit]);
  const [open, setOpen] = useState(() => state.settings.chat_open && !narrow());
  const show = useCallback((on: boolean) => {
    setOpen(on);
    if (!narrow()) void api.settings({ chat_open: on }).catch(() => {});      // only remembers it; the dock works without
  }, []);

  useEffect(() => { addEventListener('tutor:providers', kit.refresh); return () => removeEventListener('tutor:providers', kit.refresh); }, [kit.refresh]);      // a key was added in Settings

  // With the question's id on the end the tutor can read it at once, whichever question the chat began with.
  const line = screen.line && screen.question_id ? `${screen.line} (question ${screen.question_id})` : screen.line;

  // A dock left open yesterday must not take the keyboard when the page loads. The first key or tap ends this.
  useEffect(() => {
    const page = () => { if (document.activeElement?.closest('.ck-dock')) document.getElementById('main')?.focus({ preventScroll: true }); };
    const end = () => { removeEventListener('focusin', page); removeEventListener('keydown', end, true); removeEventListener('pointerdown', end, true); removeEventListener('click', end, true); };
    addEventListener('focusin', page); addEventListener('keydown', end, true); addEventListener('pointerdown', end, true); addEventListener('click', end, true);
    page();
    return end;
  }, []);

  // Come back to the chat they left, if it is still there.
  const back = useRef(false);
  useEffect(() => {
    if (chat.active) localStorage.setItem(LAST, chat.active);
    if (!chat.ready || back.current) return;
    back.current = true;
    const last = localStorage.getItem(LAST);
    if (!chat.active && !ask.n && last && chat.threads.some((t) => t.id === last && !t.archived)) chat.open(last);
  }, [chat, ask.n]);

  // A page or the sidebar asked. Open at once, put the cursor in, and send its words, if any, as soon as the tutor can take them.
  const opened = useRef(0), told = useRef(0);
  useEffect(() => {
    if (ask.n === opened.current || screen.chat_off) return;
    opened.current = ask.n;
    if (!open) show(true);
    // One chat for one set. Asked from another, start clean instead of under an old question.
    const about = screen.question_id && (screen.set_id ?? screen.question_id);
    if (about && localStorage.getItem(ABOUT) !== about) { localStorage.setItem(ABOUT, about); if (chat.active && !chat.running) chat.open(null); }
    if (!ask.text) { told.current = ask.n; requestAnimationFrame(() => document.querySelector<HTMLElement>('.ck-dock textarea')?.focus()); }
  }, [ask, open, screen.chat_off, screen.question_id, screen.set_id, chat, show]);
  useEffect(() => {
    if (ask.n === told.current || !chat.ready || !ask.text || screen.chat_off || (ask.set && (screen.set_id !== ask.set || !screen.question_id))) return;
    told.current = ask.n;
    chat.send(ask.text, [], line ? { screen: line } : {});
  }, [ask, chat, line, screen.chat_off, screen.set_id, screen.question_id]);

  const { provider, model, effort } = state.settings;
  const newThread = useMemo(() => ({
    ...(screen.question_id && { about: { question_id: screen.question_id, set_id: screen.set_id } }),
    ...(provider && { provider, model: model ?? '', ...(effort && { effort }) }),
  }), [screen.question_id, screen.set_id, provider, model, effort]);
  const empty = useMemo(() => screen.question_id && screen.checked === 'wrong' ? { title: 'What went wrong?', prompts: ['Why is my answer wrong?', 'Walk me through it', 'Give me one like this'] }
    : screen.question_id && screen.checked ? { title: 'Anything unclear?', prompts: ['Why are the others wrong?', 'What is this testing?', 'Give me one like this'] }
    : screen.question_id ? { title: 'Stuck on this one?', prompts: ['Give me a hint', 'What is this testing?', 'Give me one like this'] }
    : { title: 'What are you working on?', prompts: ['Give me a new question', 'What should I work on?', 'Quiz me on my last misses'] }, [screen.question_id, screen.checked]);

  // Timed work: gone from the page, but kept alive so a reply under way is not lost.
  if (screen.bare && screen.chat_off) return null;
  return (
    <ChatDock chat={chat} open={open} onOpenChange={show} screen={line || undefined} screenLabel={screen.label || undefined}
      disabled={screen.chat_off} newThread={newThread} empty={empty} setup={<Setup chat={chat} />} renderers={drawn} storageKey="tutor" />
  );
}
