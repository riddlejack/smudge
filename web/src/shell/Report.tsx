/* "Something wrong?" It is saved here first. Sending it to the project is a second tap, and they see every word before it goes. */
import { page } from '../here';
import { useState } from 'react';
import { api } from '../api/client';
import type { Feedback } from '../api/types';
import { Button, LinkButton, Problem, Sheet, useAct } from '../ui';
import { useApp, type Report } from './app-state';

export function ReportSheet({ about, onClose }: { about: Report; onClose: () => void }) {
  const { screen } = useApp();
  const question = about.question_id ?? screen.question_id;
  const [text, setText] = useState('');
  const [kind, setKind] = useState<Feedback['kind']>(question ? 'question' : 'app');
  const [saved, setSaved] = useState<Feedback>();
  const { run, busy, error } = useAct();
  const save = () => run(async () => setSaved(await api.addFeedback({ kind, text: text.trim(), question_id: kind === 'question' ? question : undefined, screen: screen.label || undefined })));

  if (saved) {
    return (
      <Sheet title="Saved" onClose={onClose}>
        <p className="muted">{saved.kind === 'question' ? 'You will not be dealt that question again.' : `It is ${page ? 'in this browser' : 'on this computer'}. Nothing was sent.`}</p>
        <div className="actions" style={{ marginTop: 20 }}><Button look="primary" onClick={onClose}>Done</Button><LinkButton to={saved.issue_url}>Post it on GitHub</LinkButton></div>
      </Sheet>
    );
  }
  return (
    <Sheet title="What is wrong?" onClose={onClose}>
      <form onSubmit={(e) => { e.preventDefault(); if (text.trim()) void save(); }}>
        {question && (
          <div className="seg" role="group" aria-label="About" style={{ marginBottom: 14 }}>
            <button type="button" aria-pressed={kind === 'question'} onClick={() => setKind('question')}>This question</button>
            <button type="button" aria-pressed={kind === 'app'} onClick={() => setKind('app')}>The app</button>
          </div>
        )}
        <textarea className="input" autoFocus aria-label="What is wrong" rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder={kind === 'question' ? 'The key should be C, because' : 'What happened, and what you expected'} />
        {error !== undefined && <Problem error={error} />}
        <div className="actions" style={{ marginTop: 14 }}><Button type="submit" look="primary" disabled={busy || !text.trim()}>Save</Button><span className="muted small">Stays {page ? 'in this browser' : 'on this computer'}.</span></div>
      </form>
    </Sheet>
  );
}
