/** The host's own words about what to do next: `claude` in back-ticks becomes code. */
export const Hint = ({ children }: { children: string }) => <>{children.split('`').map((x, i) => (i % 2 ? <code key={i}>{x}</code> : x))}</>;
