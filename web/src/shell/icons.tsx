/* 18px line icons, one weight. */
const PATHS = {
  today: 'M3.5 5h11M3.5 9h11M3.5 13h6',
  practice: 'M12.2 3.3l2.5 2.5L6 14.5l-3.2.7.7-3.2zM10.4 5.1l2.5 2.5',
  words: 'M3 14.5L6.8 4h.9l3.8 10.5M4.4 11h5.7M13 9.2c1.6-1 2.8 0 2.8 1.3v4M15.8 11.6c-3.4 0-3.6 2.9-1.6 2.9 1 0 1.6-.8 1.6-1.6',
  review: 'M4 6.5A5.8 5.8 0 1 1 3.3 10M4 3.2v3.5h3.5',
  progress: 'M4 14.5v-4M9 14.5v-11M14 14.5v-7',
  sources: 'M3.5 4.5h4a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 0-1.5-1.5h-4zM14.5 4.5h-4A1.5 1.5 0 0 0 9 6v9a1.5 1.5 0 0 1 1.5-1.5h4z',
  settings: 'M3 5.5h6M12.5 5.5H15M3 12.5h2.5M9 12.5h6M10.7 3.8v3.4M7.2 10.8v3.4',
  chat: 'M3.5 4.5h11v7.5H8l-3 2.7V12H3.5z',
  back: 'M10.5 4.5L6 9l4.5 4.5',
  close: 'M5 5l8 8M13 5l-8 8',
  menu: 'M3 5.5h12M3 9h12M3 12.5h12',
  check: 'M4 9.5l3.2 3.2L14 5.8',
  down: 'M5 7.2l4 4 4-4',
  out: 'M7.5 4.5h-3v9h9v-3M10 4h4v4M13.8 4.2L8.5 9.5',
  flag: 'M4.5 15.5v-12h8.5l-2 3.2 2 3.3H4.5',
  file: 'M5 2.8h5l3.5 3.5v9H5zM9.8 3v3.6h3.5',
} as const;
export type IconName = keyof typeof PATHS;
export function Icon({ name }: { name: IconName }) {
  return <svg className="icon" width="18" height="18" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d={PATHS[name]} /></svg>;
}
