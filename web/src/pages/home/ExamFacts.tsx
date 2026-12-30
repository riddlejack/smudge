/* What this exam is, as its own file says: which year, how it is asked, what is not here, and where to look it up. Any page may show it. */
import './exams.css';
import type { Exam } from '../../api/types';
import { longDay } from '../../ui/format';

const HERE = { yes: 'Here', partly: 'Partly here', no: 'Not here' } as const;

export function ExamFacts({ exam }: { exam: Exam }) {
  const e = exam.edition;
  return (
    <div className="ef">
      {exam.own && <p className="note">You added this exam{exam.own.made_by ? `, and ${exam.own.made_by} read its outline` : ''}. {exam.own.written_by ? 'Its questions were made by your AI. ' : ''}We have not checked it.</p>}
            <dl>
        {e && <div><dt>Version</dt><dd>{e.year}. Read {exam.body ? <>from <a href={exam.body.url} target="_blank" rel="noreferrer">{exam.body.name}</a> </> : ''}on {longDay(e.checked)}.{e.next && ` ${e.next}`}</dd></div>}
        {!!exam.question_formats?.length && <div><dt>How it asks</dt><dd><ul>{exam.question_formats.map((f) => <li key={f.name}><b>{f.name}</b>{f.share && <span className="num"> {f.share}</span>}.{exam.status !== 'outline' && ` ${HERE[f.here]}.${f.note ? ` ${f.note}` : ''}`}</li>)}</ul></dd></div>}
        {!!exam.missing?.length && <div><dt>Not here yet</dt><dd><ul>{exam.missing.map((m) => <li key={m}>{m}</li>)}</ul></dd></div>}
        {!!exam.links?.length && <div><dt>Official practice</dt><dd><ul>{exam.links.map((l) => <li key={l.url + l.name}><a href={l.url} target="_blank" rel="noreferrer">{l.name}</a>. {l.what}{!l.free && ' Paid.'}</li>)}</ul></dd></div>}
      </dl>
    </div>
  );
}
