/** Where the app runs. `page`: inside a web page with nothing installed (tools/browser), so no tutor, no fetching of official tests, no other apps, and the record lives in this browser only. */
declare global { interface Window { __page?: { save: () => Promise<void>; load: (f: File) => Promise<void>; copied: () => string | null } } }
export const page = window.__page ?? null;
