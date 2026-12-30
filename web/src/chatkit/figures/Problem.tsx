export function FigureProblem({ message, source }: { message: string; source?: string }) {
  return (
    <div className="ck-problem">
      <p>This figure could not be drawn. {message}</p>
      {source ? <details><summary>Show its source</summary><pre>{source}</pre></details> : null}
    </div>
  );
}
