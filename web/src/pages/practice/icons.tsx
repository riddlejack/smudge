/* The player's own 18px line icons. The rest are in shell/icons. */
const PATHS = {
  calculator: 'M4.5 2.8h9v12.4h-9zM7 5.6h4M7 9.2h.01M9 9.2h.01M11 9.2h.01M7 12.2h.01M9 12.2h.01M11 12.2h.01',
  left: 'M10.5 4.5L6 9l4.5 4.5',
  right: 'M7.5 4.5L12 9l-4.5 4.5',
  more: 'M4.5 9h.01M9 9h.01M13.5 9h.01',
  text: 'M2.5 13.5L6 4.5l3.5 9M3.7 10.6h4.6M11 13.5l2.2-5.6 2.2 5.6M11.8 11.6h2.8',
  grid: 'M3.5 3.5h4v4h-4zM10.5 3.5h4v4h-4zM3.5 10.5h4v4h-4zM10.5 10.5h4v4h-4z',
} as const;
export function Mark({ name }: { name: keyof typeof PATHS }) {
  return <svg className="icon" width="18" height="18" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth={name === 'more' ? 2.4 : 1.5} strokeLinecap="round" strokeLinejoin="round"><path d={PATHS[name]} /></svg>;
}
