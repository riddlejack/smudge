/* One stroke weight, one 16px grid. */
const paths = {
  plus: 'M8 3.2v9.6M3.2 8h9.6',
  close: 'M4 4l8 8M12 4l-8 8',
  up: 'M8 13V3.4M3.9 7.4L8 3.3l4.1 4.1',
  down: 'M4 6.2l4 4 4-4',
  right: 'M6.2 4l4 4-4 4',
  back: 'M9.8 4l-4 4 4 4',
  copy: 'M6 5.6h6.4a.8.8 0 01.8.8v6.4a.8.8 0 01-.8.8H6a.8.8 0 01-.8-.8V6.4a.8.8 0 01.8-.8zM10.6 5.4V3.6a.8.8 0 00-.8-.8H3.6a.8.8 0 00-.8.8v6.2a.8.8 0 00.8.8h1.6',
  check: 'M3.4 8.4l3 3 6.2-6.6',
  retry: 'M12.9 8a4.9 4.9 0 11-1.5-3.5M12.9 2.6v2.6h-2.6',
  edit: 'M9.7 4.1l2.2 2.2M3.2 12.8l.6-2.7 6.7-6.8a1.1 1.1 0 011.6 0l.6.6a1.1 1.1 0 010 1.6L6 12.2z',
  side: 'M13.2 4.4v5.2a1.2 1.2 0 01-1.2 1.2H7.6l-2.9 2.4v-2.4H4a1.2 1.2 0 01-1.2-1.2V4.4A1.2 1.2 0 014 3.2h8a1.2 1.2 0 011.2 1.2z',
  list: 'M3 4.4h10M3 8h10M3 11.6h6',
  eye: 'M1.8 8S4 3.9 8 3.9 14.2 8 14.2 8 12 12.1 8 12.1 1.8 8 1.8 8zM8 9.8a1.8 1.8 0 100-3.6 1.8 1.8 0 000 3.6z',
  clip: 'M12.7 7.6l-4.9 4.9a3 3 0 01-4.3-4.3l5.3-5.2a2 2 0 012.9 2.8l-5.2 5.2a1 1 0 01-1.5-1.4l4.6-4.6',
  expand: 'M9.6 3h3.4v3.4M13 3L9.2 6.8M6.4 13H3V9.6M3 13l3.8-3.8',
  save: 'M8 3v7M5 7.3l3 3 3-3M3.2 12.9h9.6',
  out: 'M6.4 3.6H4a.9.9 0 00-.9.9V12a.9.9 0 00.9.9h7.5a.9.9 0 00.9-.9V9.6M9.4 3.1h3.5v3.5M12.7 3.3L7.6 8.4',
  file: 'M9 2.7H4.8a.9.9 0 00-.9.9v8.8a.9.9 0 00.9.9h6.4a.9.9 0 00.9-.9V5.8zM8.9 2.8v3.1h3.1',
  warn: 'M8 5.4v3.4M8 10.9v.1M8 2.4a5.6 5.6 0 100 11.2A5.6 5.6 0 008 2.4z',
  more: 'M4 8h.01M8 8h.01M12 8h.01',
  archive: 'M2.8 3.6h10.4v2.6H2.8zM3.7 6.2v5.4a.8.8 0 00.8.8h7a.8.8 0 00.8-.8V6.2M6.6 8.6h2.8',
} as const;

export type IconName = keyof typeof paths;

export function Icon({ name, size = 16 }: { name: IconName; size?: number }) {
  return (
    <svg className="ck-icon" width={size} height={size} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth={name === 'more' ? 2 : 1.4} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}
