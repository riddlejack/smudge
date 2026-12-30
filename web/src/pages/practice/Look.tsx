/* A question already met, to look back at. A miss that is ready to redo keeps its answer hidden. */
import { api } from '../../api/client';
import { Button, Loaded, useLoad } from '../../ui';
import { clock, shortDay } from '../../ui/format';
import { FigureView, Rich } from '../../ui/Rich';
import { Answer, blankSlots } from './Answer';
import { Explain } from './Explain';
import { Marked, PassageView } from './Text';

export function QuestionLook({ id, onRedo }: { id: string; onRedo: () => void }) {
  const data = useLoad(() => api.question(id), id);
  return <Loaded of={data}>{({ question: q, reveal, history, hidden, notes }) => {
    const last = history[history.length - 1], given = last?.given ?? null;
    return (
      <div className="look">
        {q.passage && <details className="fold"><summary>Passage</summary><PassageView p={q.passage} marks={() => []} focus={q.focus} /></details>}
        <Marked name="stem" text={q.stem} marks={[]} slots={q.response.kind === 'blanks' ? blankSlots(q, given) : undefined} />
        {q.figure && <FigureView spec={q.figure} />}
        <Answer q={q} given={given} struck={[]} locked reveal={reveal} onGiven={() => {}} onStruck={() => {}} />
        {history.length > 0 && <p className="muted small num">{history.map((h) => `${shortDay(h.at)}: ${h.correct === null ? 'not graded' : h.correct ? 'right' : 'missed'}${h.seconds ? ` in ${clock(h.seconds)}` : ''}`).join('. ')}</p>}
        {hidden ? <p className="note">The answer is hidden, so a redo still means something.</p> : reveal && <Explain q={q} reveal={reveal} missId={null} />}
        {notes.map((n) => <p key={n.id} className="note"><Rich text={n.text} /></p>)}
        <div className="actions"><Button look="primary" onClick={onRedo}>{hidden ? 'Redo it' : 'Do it again'}</Button></div>
      </div>
    );
  }}</Loaded>;
}
