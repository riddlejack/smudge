/* The same steps as first run, for someone already studying. Saving switches to the new exam. */
import { useState } from 'react';
import { useLocation, useSearch } from 'wouter';
import { api } from '../../api/client';
import type { ExamRow } from '../../api/types';
import { useApp, useScreen } from '../../shell/app-state';
import { Page, Problem, useAct } from '../../ui';
import { AddExam, WriteFirst } from './AddExam';

export function AddExamPage() {
  const { setState } = useApp();
  const [, go] = useLocation();
  const name = new URLSearchParams(useSearch()).get('name') ?? '';
  const [made, setMade] = useState<ExamRow>();
  const { run, error } = useAct();
  useScreen({ line: 'Adding their own exam', label: 'Add an exam' });
  const leave = () => run(async () => { setState(await api.settings({ exam: made!.id })); go('/'); });
  return (
    <Page title={made ? `A first set for ${made.name}` : 'Add your own exam'}>
      <div className="ae-page">
        {error !== undefined && <Problem error={error} />}
        {made ? <WriteFirst exam={made} onDone={leave} onSkip={leave} /> : <AddExam name={name} onDone={setMade} />}
      </div>
    </Page>
  );
}
