/* A topic picker built from the exam: section, then type, then kind. */
import type { Exam, Scope } from '../../api/types';

export const scopeName = (exam: Exam | null, scope: Scope): string => {
  const t = exam?.types.find((x) => scope === x.id || scope.startsWith(`${x.id}.`));
  return t?.subtypes?.find((s) => scope === s.id || scope === `${t.id}.${s.id}`)?.name ?? t?.name ?? exam?.sections.find((s) => s.id === scope)?.name ?? scope;
};
/** Types only: a prep site rarely says more, and a wrong guess would be worse than none. */
export function ScopeOptions({ exam }: { exam: Exam }) {
  return <>{exam.sections.map((s) => <optgroup key={s.id} label={s.name}>{exam.types.filter((t) => t.section === s.id).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</optgroup>)}</>;
}
