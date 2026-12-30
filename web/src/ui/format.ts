/* Dates and times as people say them. Days are YYYY-MM-DD and stay on that day whatever the time zone. */
const local = (d: string): Date => {
  const [y, m, n] = d.slice(0, 10).split('-').map(Number);
  return d.length === 10 ? new Date(y!, m! - 1, n!) : new Date(d);
};
const as = (o: Intl.DateTimeFormatOptions) => (d: string) => new Intl.DateTimeFormat('en-US', o).format(local(d));
/** Tuesday, December 22 */
export const longDay = as({ weekday: 'long', month: 'long', day: 'numeric' });
/** Dec 22 */
export const shortDay = as({ month: 'short', day: 'numeric' });
/** Dec 22, 2026 */
export const fullDay = as({ month: 'short', day: 'numeric', year: 'numeric' });
/** Tue */
export const weekday = as({ weekday: 'short' });

/** 104 -> 1:44 */
export const clock = (s: number): string => `${Math.floor(s / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`;
/** 1 day, 2 days */
export const count = (n: number, one: string, many = `${one}s`): string => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`;
/** An estimate, no finer than it deserves: 2.4, 14 */
export const tenth = (n: number): string => String(n >= 10 ? Math.round(n) : Math.round(n * 10) / 10);
