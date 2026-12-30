/* The browser version: the record is in this browser and nowhere else, so a copy is one button away and the risk is said plainly. */
import { useRef, useState } from 'react';
import { page } from '../../here';
import { Button, Problem, useAct } from '../../ui';

export function Kept() {
  const act = useAct(), file = useRef<HTMLInputElement>(null);
  if (!page) return null;
  const at = page.copied();
  return (
    <div className="kept">
      <p>Your record is saved in this browser only. Clearing the browser’s data erases it, and Safari can erase it after 7 days without a visit. A private window forgets it when you close it. Save a copy now and then.</p>
      <div className="actions">
        <Button look="primary" disabled={act.busy} onClick={() => act.run(page!.save)}>Save a copy</Button>
        <Button disabled={act.busy} onClick={() => file.current?.click()}>Load a copy</Button>
        <input ref={file} type="file" accept=".zip,.db" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f && confirm('This replaces the record in this browser with the copy. Go on?')) void act.run(() => page!.load(f)); }} />
        <span className="muted small">{at ? `Last copy: ${new Date(at).toLocaleDateString()}` : 'No copy yet'}</span>
      </div>
      {act.error !== undefined && <Problem error={act.error} />}
    </div>
  );
}

/** On Today, once there is something to lose and no copy from the last 7 days. */
export function KeepLine({ answers }: { answers: number }) {
  const act = useAct(), at = page?.copied(), [saved, setSaved] = useState(false);
  if (!page || answers < 10 || (!saved && at && Date.now() - Date.parse(at) < 7 * 864e5)) return null;
  return (
    <div className="kept-line" role="note">
      <p>{act.error !== undefined ? 'The copy could not be made. Try again.' : saved ? 'Keep that file somewhere safe. Settings can load it back.' : <>Your record is in this browser only. {at ? `Your last copy is from ${new Date(at).toLocaleDateString()}.` : 'Save a copy so you can’t lose it.'}</>}</p>
      {!saved && <Button disabled={act.busy} onClick={() => act.run(async () => { await page!.save(); setSaved(true); })}>Save a copy</Button>}
    </div>
  );
}
