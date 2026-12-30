/* What the answers say. Every number on Today, Progress and Review that is not from the server is worked out here, from GET /api/answers. */
import type { Everything, Exam, MissRow, Scope } from '../../api/types';

export interface Answer { id: string; question: string; scope: Scope; type: string; section: string; day: string; right: boolean; seconds: number | null; timed: boolean; level: number | null; first: boolean; /** Its day is only when it was brought in, so it is no part of a day, a week or a trend. */ undated: boolean; /** Time over the section's average for one question. Kinds differ, so this alone never makes an answer slow. */ pace: number | null }

export function read(d: Everything, exam: Exam): Answer[] {
  const type = new Map<string, Exam['types'][number]>();
  for (const t of exam.types) { type.set(t.id, t); for (const u of t.subtypes ?? []) type.set(`${t.id}.${u.id}`, t); }
  const per = new Map(exam.sections.map((s) => [s.id, s.seconds_per_question]));
  return d.answers.flatMap(([id, question, scope, day, right, seconds, timed, level, first, undated]) => {
    const t = type.get(scope) ?? exam.types.find((x) => scope.startsWith(`${x.id}.`));
    return t ? [{ id, question, scope, type: t.id, section: t.section, day, right: !!right, seconds, timed: !!timed, level, first: !!first, undated: !!undated, pace: seconds ? seconds / (per.get(t.section) ?? seconds) : null }] : [];
  });
}
/** What to call the test makers' own practice. Only the exams we know by heart are sure to have whole tests for free. */
export const official = (e?: Pick<Exam, 'status' | 'own'> | null) => (e && !e.own && (e.status ?? 'ready') === 'ready' ? { all: 'Free official tests', one: 'A free official test', get: 'Get a free official test' } : { all: 'Official practice', one: 'Official practice', get: 'See official practice' });
/** Their AI may write questions for an exam they added, and for one we have only an outline of. */
export const canWrite = (e: Pick<Exam, 'status' | 'own'>): boolean => !!e.own || e.status === 'outline';
/** Is there a new question of ours to start with? An outline has none. */
export const anyNew = (left: Record<Scope, number>): boolean => Object.values(left).some((n) => n > 0);
export const typeOf = (exam: Exam, scope: Scope) => exam.types.find((t) => scope === t.id || scope.startsWith(`${t.id}.`));

// ---- days
export const plus = (day: string, n: number): string => { const [y, m, d] = day.split('-').map(Number); return new Date(Date.UTC(y!, m! - 1, d! + n)).toISOString().slice(0, 10); };
export const between = (a: string, b: string): number => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);
export const monday = (day: string): string => plus(day, -((new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7));

/** How far off a day is, as people say it: "19 days away", "8 weeks and 3 days away". */
export function until(today: string, day: string): string {
  const n = between(today, day), w = Math.floor(n / 7), d = n % 7, of = (k: number, one: string) => `${k} ${one}${k === 1 ? '' : 's'}`;
  return n < 1 ? 'That is today' : n === 1 ? 'Tomorrow' : n < 28 ? `${n} days away` : `${of(w, 'week')}${d ? ` and ${of(d, 'day')}` : ''} away`;
}
/** A name kept on one line: "NCLEX-RN" does not break at its hyphen. */
export const whole = (name: string): string => name.replaceAll('-', '\u2060-\u2060');
/** 95 -> "1 h 35 min". */
export const hours = (min: number): string => { const h = Math.floor(min / 60), m = Math.round(min % 60); return [h && `${h} h`, (m || !h) && `${m} min`].filter(Boolean).join(' '); };

// ---- shares
export interface Share { right: number; n: number }
export const share = (a: { right: boolean }[]): Share => ({ right: a.reduce((k, x) => k + +x.right, 0), n: a.length });
export const pct = (s: Share): number => (s.n ? Math.round((100 * s.right) / s.n) : 0);
/** 95% Wilson range of a share, 0 to 1. */
export function range({ right: k, n }: Share): [number, number] {
  if (!n) return [0, 1];
  const z = 1.96, p = k / n, d = 1 + (z * z) / n, mid = (p + (z * z) / (2 * n)) / d, half = (z * Math.sqrt((p * (1 - p) + (z * z) / (4 * n)) / n)) / d;
  return [Math.max(0, mid - half), Math.min(1, mid + half)];
}
/** How many standard errors apart two shares are: above 0 when `a` is higher. Under 2 can be luck. */
export function apart(a: Share, b: Share): number {
  if (!a.n || !b.n) return 0;
  const p = (a.right + b.right) / (a.n + b.n), se = Math.sqrt(p * (1 - p) * (1 / a.n + 1 / b.n));
  return se ? (a.right / a.n - b.right / b.n) / se : 0;
}

// ---- over time
export interface Week { start: string; all: Answer[]; firsts: Answer[] }
/** Every week from the first answer to now, quiet ones too, at most `n`. */
export function weeksOf(answers: Answer[], today: string, n = 16): Week[] {
  if (!answers.length) return [];
  const now = monday(today), first = monday(answers[0]!.day), from = [first, plus(now, -7 * (n - 1))].sort()[1]!;
  const out: Week[] = [];
  for (let s = from; s <= now; s = plus(s, 7)) out.push({ start: s, all: [], firsts: [] });
  for (const a of answers) { const w = out[between(from, monday(a.day)) / 7]; if (w) { w.all.push(a); if (a.first) w.firsts.push(a); } }
  return out;
}
export interface Trend { way: 'up' | 'down' | 'flat' | 'thin'; now: Share; before: Share }
/** The last 4 weeks against the 4 before. Up or down only when the gap is more than luck would give. */
export function trend(answers: Answer[], today: string): Trend {
  const f = answers.filter((a) => a.first), a = plus(today, -27), b = plus(today, -55);
  const now = share(f.filter((x) => x.day >= a)), before = share(f.filter((x) => x.day >= b && x.day < a));
  const z = apart(now, before);
  return { now, before, way: now.n < 20 || before.n < 20 ? 'thin' : z > 1.96 ? 'up' : z < -1.96 ? 'down' : 'flat' };
}

// ---- time or knowledge
export interface Spot { type: string; name: string; section: string; pace: number; share: Share; ids: string[]; kind: 'low' | 'long' | 'fine' | 'thin' }
const median = (x: number[]): number => { const s = [...x].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2; };
/** Each topic by its usual time and share right. No test maker says how long a kind of question should take, so none is called slow or rushed. */
export function spots(answers: Answer[], exam: Exam, enough: number): Spot[] {
  const f = answers.filter((a) => a.first && a.pace !== null), all = share(f), avg = all.n ? all.right / all.n : 0;
  return exam.types.flatMap((t) => {
    const mine = f.filter((a) => a.type === t.id);
    if (mine.length < 5) return [];
    const s = share(mine), p = median(mine.map((a) => a.pace!)), low = s.right / s.n < Math.min(avg - .05, .8);
    return [{ type: t.id, name: t.name, section: t.section, pace: p, share: s, ids: mine.map((a) => a.id), kind: s.n < enough ? 'thin' as const : low ? 'low' as const : p > 1.1 ? 'long' as const : 'fine' as const }];
  });
}
export interface Group { key: string; name: string; sub: string; share: Share; ids: string[] }
export type Cut = 'time' | 'clock' | 'level';
/** Share right, cut one way. */
export function cut(answers: Answer[], by: Cut): Group[] {
  const f = answers.filter((a) => a.first);
  const parts: [string, string, string, (a: Answer) => boolean][] =
    by === 'time' ? [['a', 'Under half', 'of the section’s average', (a) => a.pace !== null && a.pace < .5], ['b', 'Up to average', 'half to all of it', (a) => a.pace !== null && a.pace >= .5 && a.pace <= 1], ['c', 'Over', 'up to 1½ times', (a) => a.pace !== null && a.pace > 1 && a.pace <= 1.5], ['d', 'Far over', 'more than 1½ times', (a) => a.pace !== null && a.pace > 1.5]]
      : by === 'clock' ? [['u', 'Untimed', 'practice', (a) => !a.timed], ['t', 'On the clock', 'timed sections', (a) => a.timed]]
        : [['1', 'Easy', 'level 1', (a) => a.level === 1], ['2', 'Medium', 'level 2', (a) => a.level === 2], ['3', 'Hard', 'level 3', (a) => a.level === 3], ['4', 'Hardest', 'level 4', (a) => a.level === 4]];
  return parts.map(([key, name, sub, is]) => { const mine = f.filter(is); return { key, name, sub, share: share(mine), ids: mine.map((a) => a.id) }; });
}

// ---- what the answers say
export interface Finding { id: string; figure: string; title: string; text: string; ids: string[]; to?: string; go?: string }
/** Habits the record supports, strongest first. One that luck could explain is not said. */
export function findings(answers: Answer[], misses: MissRow[], exam: Exam, today: string): Finding[] {
  const out: (Finding & { z: number })[] = [], f = answers.filter((a) => a.first && a.day >= plus(today, -89));
  const both = exam.types.map((t) => t.id).filter((t) => [true, false].every((x) => f.filter((a) => a.type === t && a.timed === x).length >= 4));      // the same topics on both sides, or it would compare topics
  const same = f.filter((a) => both.includes(a.type)), on = share(same.filter((a) => a.timed)), off = share(same.filter((a) => !a.timed));
  if (on.n >= 15 && off.n >= 15 && apart(off, on) > 1.96) out.push({ id: 'clock', z: apart(off, on), figure: `${pct(on)}%`, title: 'You get fewer right on the clock', text: `Same topics: ${pct(on)}% right timed, ${pct(off)}% untimed.`, ids: same.filter((a) => a.timed && !a.right).map((a) => a.id) });
  const usual = new Map(exam.types.flatMap((t) => { const s = f.filter((a) => a.type === t.id && a.seconds); return s.length >= 8 ? [[t.id, median(s.map((a) => a.seconds!))] as const] : []; }));      // against their own usual time for the same kind: a long kind is not a slow answer
  const paced = f.flatMap((a) => a.seconds && usual.has(a.type) ? [{ ...a, own: a.seconds / usual.get(a.type)! }] : []), quick = paced.filter((a) => a.own < .6), steady = paced.filter((a) => a.own >= .6 && a.own <= 1.2), long = paced.filter((a) => a.own > 1.4);
  if (quick.length >= 10 && apart(share(steady), share(quick)) > 1.96) out.push({ id: 'quick', z: apart(share(steady), share(quick)), figure: `${pct(share(quick))}%`, title: 'Your quickest answers are right less often', text: `${pct(share(quick))}% right in under 60% of your usual time for the kind of question, ${pct(share(steady))}% at about your usual time.`, ids: quick.filter((a) => !a.right).map((a) => a.id) });
  if (long.length >= 10 && apart(share(steady), share(long)) > 1.96) out.push({ id: 'long', z: apart(share(steady), share(long)), figure: `${share(long).right} of ${long.length}`, title: 'Long ones go wrong more', text: `Past 1.4 times your usual time for the kind of question you get ${pct(share(long))}% right, against ${pct(share(steady))}% at about your usual time.`, ids: long.filter((a) => !a.right).map((a) => a.id) });
  const told = misses.filter((m) => m.cause && m.cause !== 'unsure'), by = new Map<string, MissRow[]>();
  for (const m of told) by.set(m.cause!, [...(by.get(m.cause!) ?? []), m]);
  const top = [...by].sort((a, b) => b[1].length - a[1].length)[0], cause = top && exam.causes.find((c) => c.id === top[0]);
  if (top && cause && told.length >= 10 && top[1].length >= 5 && top[1].length / told.length >= .25) out.push({ id: 'cause', z: 3, figure: `${top[1].length} of ${told.length}`, title: cause.label, text: `Your most common reason for a miss. ${cause.description}`, ids: top[1].map((m) => m.id), to: `/review?why=${encodeURIComponent(top[0])}`, go: 'Work on it' });
  for (const t of exam.types) {
    const mine = f.filter((a) => a.type === t.id), k = mine.length >> 1, was = share(mine.slice(0, k)), is = share(mine.slice(k));
    if (k >= 8 && apart(is, was) > 1.96) out.push({ id: `up:${t.id}`, z: apart(is, was), figure: `${pct(is)}%`, title: `${t.name} is coming up`, text: `${is.right} of your last ${is.n} right, up from ${was.right} of the ${was.n} before.`, ids: mine.slice(k).map((a) => a.id) });
  }
  const easy = f.filter((a) => a.level === 1), lost = easy.filter((a) => !a.right);
  if (lost.length >= 5 && lost.length / easy.length >= .15) out.push({ id: 'easy', z: 2, figure: `${lost.length} of ${easy.length}`, title: 'Easy ones missed', text: 'The cheapest points on the test. Read these again before anything harder.', ids: lost.map((a) => a.id) });
  return out.sort((a, b) => b.z - a.z);
}
/** The most right first tries in one week, and the longest run of them. */
export function bests(answers: Answer[], today: string): { week: { start: string; right: number } | null; thisWeek: number; run: number } {
  const by = new Map<string, number>();
  let run = 0, most = 0;
  for (const a of answers) if (a.first) { if (a.right) by.set(monday(a.day), (by.get(monday(a.day)) ?? 0) + 1); run = a.right ? run + 1 : 0; most = Math.max(most, run); }
  const now = monday(today), before = [...by].filter(([w]) => w !== now).sort((a, b) => b[1] - a[1])[0];
  return { week: before ? { start: before[0], right: before[1] } : null, thisWeek: by.get(now) ?? 0, run: most };
}

// ---- misses
export type Station = 'redo' | 'prove' | 'resting' | 'clock' | 'closed';
/** Where a miss stands and what moves it on. One from another site cannot be redone here, but a new one like it can close it. */
export const stationOf = (m: MissRow): Station => (m.state === 'closed' ? 'closed' : m.state === 'clock' ? 'clock' : m.state === 'resting' ? 'resting' : m.state === 'prove' || !m.here ? 'prove' : 'redo');
/** How many new questions these misses can be dealt, one each. One with no sub-topic draws on its whole topic, after the others: the server deals the same way. */
export function provable(misses: Pick<MissRow, 'scope'>[], left: Record<Scope, number>, exam: Exam): number {
  const n = new Map<Scope, number>(), used = new Map<Scope, number>();
  for (const m of misses) n.set(m.scope, (n.get(m.scope) ?? 0) + 1);
  let sum = 0;
  for (const [s, k] of [...n].sort((a, b) => b[0].split('.').length - a[0].split('.').length)) {
    const t = typeOf(exam, s)?.id ?? s, got = Math.min(k, Math.max(0, (left[s] ?? 0) - (s === t ? used.get(t) ?? 0 : 0)));
    used.set(t, (used.get(t) ?? 0) + got); sum += got;
  }
  return sum;
}
/** The misses to prove, by what stops each one: nothing, a set it already waits in, or that it was missed today (the same day does not count). */
export function proving<T extends MissRow>(misses: T[], today: string): { ready: T[]; waiting: T[]; today: T[] } {
  const p = misses.filter((m) => stationOf(m) === 'prove'), free = p.filter((m) => !m.set);
  return { waiting: p.filter((m) => m.set), ready: free.filter((m) => m.day < today), today: free.filter((m) => m.day >= today) };
}
/** Wrong answers and closed misses each week. Wrong answers, not misses: a miss keeps only its latest day, so old weeks would shrink. */
export function flow(answers: Answer[], misses: MissRow[], weeks: Week[]): { start: string; missed: Answer[]; closed: MissRow[] }[] {
  return weeks.map(({ start }) => { const inWeek = (d: string | null) => d !== null && d >= start && d < plus(start, 7); return { start, missed: answers.filter((a) => !a.right && inWeek(a.day)), closed: misses.filter((m) => inWeek(m.closed_on)) }; });
}

// ---- the goal
/** The goal is typed freely: "700+" is 700, "700-720" is 700. Section scores ("V165 Q165") are no total. */
export function goalOf(text: string | null | undefined): number | null {
  if (/%|percent|\d(st|nd|rd|th)\b/i.test(text ?? '')) return null;           // a percentile is not a score
  const s = (text ?? '').replace(/(\d),(?=\d{3})/g, '$1'), all = s.match(/\d+(\.\d+)?/g) ?? [];
  return all.length === 1 || (all.length === 2 && /\d\s*(-|–|to)\s*\d/.test(s)) ? Number(all[0]) || null : null;
}
/** New answers a day over the last four weeks, or since the first one. Null in the first week: it says nothing yet. */
export function pace(answers: Answer[], today: string): number | null {
  const f = answers.filter((a) => a.first), from = f.reduce((d, a) => (a.day < d ? a.day : d), today), days = Math.min(28, between(from, today) + 1);
  return days < 7 ? null : f.filter((a) => a.day > plus(today, -days)).length / days;
}

// ---- labels
export interface Box { x: number; y: number; w: number; h: number }
const hit = (a: Box, b: Box, gap = 3) => a.x < b.x + b.w + gap && b.x < a.x + a.w + gap && a.y < b.y + b.h + gap && b.y < a.y + a.h + gap;
/** A place for each label beside its dot that touches no other label, no dot and no edge. Null when there is none: the list under the chart has it. Most important first. */
export function place(dots: { x: number; y: number; r: number; w: number }[], area: Box, taken: Box[] = [], h = 16): (Box | null)[] {
  const solid: Box[] = [...taken, ...dots.map((d) => ({ x: d.x - d.r, y: d.y - d.r, w: 2 * d.r, h: 2 * d.r }))], out: (Box | null)[] = [];
  for (const [i, d] of dots.entries()) {
    const g = d.r + 5, tries = [[d.x + g, d.y - h / 2], [d.x - g - d.w, d.y - h / 2], [d.x - d.w / 2, d.y - g - h], [d.x - d.w / 2, d.y + g], [d.x + d.r, d.y - g - h], [d.x + d.r, d.y + g], [d.x - d.r - d.w, d.y - g - h], [d.x - d.r - d.w, d.y + g]];
    const ok = tries.map(([x, y]) => ({ x: x!, y: y!, w: d.w, h })).find((b) => b.x >= area.x && b.y >= area.y && b.x + b.w <= area.x + area.w && b.y + b.h <= area.y + area.h && !solid.some((s, k) => k !== taken.length + i && hit(b, s)));
    out.push(ok ?? null);
    if (ok) solid.push(ok);
  }
  return out;
}
